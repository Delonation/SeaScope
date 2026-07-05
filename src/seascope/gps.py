"""GPS providers.

The whole point of the project is knowing *where* an animal was seen, so every
sighting needs a latitude and longitude. Field hardware varies, so this module
offers a few interchangeable sources behind one small interface:

  serial  read NMEA sentences straight from a USB GPS dongle
  gpsd    talk to a running gpsd daemon
  fixed   always return a coordinate from the config (stationary buoy, or demo)
  none    return nothing (detection still works, sightings just lack a location)

A real GPS is read on a background thread and the latest fix is cached, so the
detection loop never blocks waiting for a satellite.
"""

from __future__ import annotations

import logging
import threading
import time
from dataclasses import dataclass

from .config import GPSConfig

logger = logging.getLogger(__name__)


@dataclass
class GPSFix:
    lat: float
    lon: float
    altitude: float | None = None
    satellites: int | None = None
    # Seconds since the epoch when this fix was produced.
    timestamp: float | None = None

    def as_dict(self) -> dict:
        return {
            "lat": self.lat,
            "lon": self.lon,
            "altitude": self.altitude,
            "satellites": self.satellites,
        }


class GPSProvider:
    """Base class. Call start() before use and stop() when finished."""

    def start(self) -> None:  # pragma: no cover - trivial
        pass

    def stop(self) -> None:  # pragma: no cover - trivial
        pass

    def get_fix(self) -> GPSFix | None:
        raise NotImplementedError


class FixedGPS(GPSProvider):
    """Always returns the same coordinate.

    Useful for a device that never moves (a buoy or a fixed camera) and for
    demos where you just want every sighting to land on the same point.
    """

    def __init__(self, lat: float, lon: float):
        self._fix = GPSFix(lat=lat, lon=lon, timestamp=None)

    def get_fix(self) -> GPSFix | None:
        # Stamp the fix with the current time on each read so downstream records
        # reflect when the sighting happened, not when the class was built.
        return GPSFix(lat=self._fix.lat, lon=self._fix.lon, timestamp=time.time())


class NullGPS(GPSProvider):
    """Returns no location. Sightings are still recorded, just without coords."""

    def get_fix(self) -> GPSFix | None:
        return None


class _BackgroundReader(GPSProvider):
    """Shared machinery for providers that poll hardware on a thread."""

    def __init__(self, fallback: GPSFix | None = None):
        self._lock = threading.Lock()
        self._latest: GPSFix | None = fallback
        self._thread: threading.Thread | None = None
        self._stop = threading.Event()

    def start(self) -> None:
        if self._thread is not None:
            return
        self._stop.clear()
        self._thread = threading.Thread(target=self._run, name="gps-reader", daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()
        if self._thread is not None:
            self._thread.join(timeout=2.0)
            self._thread = None

    def get_fix(self) -> GPSFix | None:
        with self._lock:
            return self._latest

    def _update(self, fix: GPSFix) -> None:
        with self._lock:
            self._latest = fix

    def _run(self) -> None:  # pragma: no cover - hardware loop
        raise NotImplementedError


class SerialNMEAGPS(_BackgroundReader):
    """Reads NMEA sentences from a serial GPS module.

    Most cheap USB GPS units speak NMEA at 9600 baud. We care about GGA (which
    carries altitude and satellite count) and RMC (a reliable lat/lon source).
    """

    def __init__(self, port: str, baud: int, fallback: GPSFix | None = None):
        super().__init__(fallback=fallback)
        self.port = port
        self.baud = baud

    def _run(self) -> None:  # pragma: no cover - hardware loop
        try:
            import pynmea2
            import serial
        except ImportError:
            logger.error(
                "pyserial and pynmea2 are required for the serial GPS provider. "
                "Install them or switch gps.provider to 'fixed'."
            )
            return

        while not self._stop.is_set():
            try:
                with serial.Serial(self.port, self.baud, timeout=1.0) as ser:
                    logger.info("Reading GPS from %s at %d baud", self.port, self.baud)
                    while not self._stop.is_set():
                        raw = ser.readline().decode("ascii", errors="replace").strip()
                        if not raw.startswith("$"):
                            continue
                        try:
                            msg = pynmea2.parse(raw)
                        except pynmea2.ParseError:
                            continue
                        lat = getattr(msg, "latitude", None)
                        lon = getattr(msg, "longitude", None)
                        if lat in (None, 0.0) or lon in (None, 0.0):
                            continue
                        self._update(
                            GPSFix(
                                lat=float(lat),
                                lon=float(lon),
                                altitude=_maybe_float(getattr(msg, "altitude", None)),
                                satellites=_maybe_int(getattr(msg, "num_sats", None)),
                                timestamp=time.time(),
                            )
                        )
            except Exception as exc:
                logger.warning("GPS serial error (%s). Retrying in 5s.", exc)
                self._stop.wait(5.0)


class GPSDProvider(_BackgroundReader):
    """Reads fixes from a running gpsd daemon via the gpsd-py3 client."""

    def __init__(self, host: str, port: int, fallback: GPSFix | None = None):
        super().__init__(fallback=fallback)
        self.host = host
        self.port = port

    def _run(self) -> None:  # pragma: no cover - hardware loop
        try:
            import gpsd
        except ImportError:
            logger.error(
                "The gpsd-py3 package is required for the gpsd provider. "
                "Install it or switch gps.provider to 'fixed'."
            )
            return

        while not self._stop.is_set():
            try:
                gpsd.connect(host=self.host, port=self.port)
                while not self._stop.is_set():
                    packet = gpsd.get_current()
                    if packet.mode >= 2:  # 2D or 3D fix
                        alt = packet.altitude() if packet.mode >= 3 else None
                        self._update(
                            GPSFix(
                                lat=packet.lat,
                                lon=packet.lon,
                                altitude=alt,
                                satellites=packet.sats,
                                timestamp=time.time(),
                            )
                        )
                    self._stop.wait(1.0)
            except Exception as exc:
                logger.warning("gpsd error (%s). Retrying in 5s.", exc)
                self._stop.wait(5.0)


def _maybe_float(value) -> float | None:
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _maybe_int(value) -> int | None:
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def create_gps(config: GPSConfig) -> GPSProvider:
    """Factory that builds the right provider from config.

    Real-hardware providers also carry the fixed coordinate as a fallback, so a
    sighting still gets an approximate location before the first satellite fix
    arrives.
    """
    fallback = GPSFix(lat=config.fixed_lat, lon=config.fixed_lon)
    provider = config.provider.lower()

    if provider == "serial":
        return SerialNMEAGPS(config.serial_port, config.baud_rate, fallback=fallback)
    if provider == "gpsd":
        return GPSDProvider(config.gpsd_host, config.gpsd_port, fallback=fallback)
    if provider == "fixed":
        return FixedGPS(config.fixed_lat, config.fixed_lon)
    if provider == "none":
        return NullGPS()

    raise ValueError(
        f"Unknown GPS provider '{config.provider}'. "
        "Use one of: serial, gpsd, fixed, none."
    )
