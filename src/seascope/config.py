"""Configuration loading for SeaScope.

Everything the pipeline needs to run lives in one YAML file. This module reads
that file, fills in sensible defaults for anything you leave out, and lets a few
values be overridden with environment variables so you can change behaviour on
a Jetson without editing files over SSH.

The config is split into small dataclasses so the rest of the code can ask for
`config.detector.confidence` instead of digging through nested dictionaries.
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field, asdict
from pathlib import Path
from typing import Any

import yaml


@dataclass
class DetectorConfig:
    # Path to the YOLO weights. The Open Images ("oiv7") models know the
    # "Turtle" and "Sea turtle" classes out of the box.
    weights: str = "models/yolov8s-oiv7.pt"
    # Only keep detections whose label contains one of these words (case
    # insensitive). This is how we filter thousands of Open Images classes
    # down to the handful of species we care about.
    target_species: list[str] = field(default_factory=lambda: ["turtle"])
    # Minimum confidence before we trust a detection.
    confidence: float = 0.35
    # IoU threshold for non-max suppression.
    iou: float = 0.45
    # Longest image side fed to the model. Smaller is faster on the Nano.
    image_size: int = 640
    # "cpu", "cuda", "0", etc. "auto" picks CUDA when it is available.
    device: str = "auto"
    # Run detection on every Nth frame. On a Nano, 2 or 3 keeps things smooth
    # without missing slow moving animals.
    frame_stride: int = 1


@dataclass
class GPSConfig:
    # One of: "serial", "gpsd", "fixed", "none".
    provider: str = "fixed"
    # Serial settings, used when provider == "serial". A USB GPS dongle on the
    # Nano usually shows up as /dev/ttyUSB0 or /dev/ttyACM0.
    serial_port: str = "/dev/ttyUSB0"
    baud_rate: int = 9600
    # gpsd settings, used when provider == "gpsd".
    gpsd_host: str = "127.0.0.1"
    gpsd_port: int = 2947
    # Fallback coordinate, used when provider == "fixed" or when a real GPS has
    # not produced a fix yet. Defaults to a point off the coast for demos.
    fixed_lat: float = 25.0343
    fixed_lon: float = -77.3963


@dataclass
class StorageConfig:
    # SQLite file that holds every sighting. This is the offline source of truth.
    database: str = "data/output/sightings.db"
    # Where annotated snapshots of each sighting are written.
    snapshot_dir: str = "data/output/snapshots"
    # Save a cropped/annotated image for each new sighting.
    save_snapshots: bool = True


@dataclass
class AlertConfig:
    # Print a line to the console for every new sighting.
    console: bool = True
    # Do not raise the same species alert more often than this many seconds.
    # This stops a turtle that sits in frame for a minute from firing 1500 times.
    cooldown_seconds: float = 30.0
    # Optional webhook that receives a JSON payload per new sighting.
    webhook_url: str = ""


@dataclass
class SyncConfig:
    # When true, the pipeline periodically tries to upload unsynced sightings.
    enabled: bool = False
    # HTTP endpoint that accepts a POST with a JSON array of sightings.
    endpoint: str = ""
    # Optional bearer token sent in the Authorization header.
    api_token: str = ""
    # Seconds between upload attempts.
    interval_seconds: float = 60.0
    # How many sightings to send per request.
    batch_size: int = 50


@dataclass
class PipelineConfig:
    # Video source: a file path, a camera index like "0", or a stream URL.
    source: str = "data/samples/st2.mp4"
    # Show a live preview window. Turn this off for headless field devices.
    display: bool = True
    # Loop the source forever. Handy for demos with a short clip.
    loop: bool = False


@dataclass
class AppConfig:
    detector: DetectorConfig = field(default_factory=DetectorConfig)
    gps: GPSConfig = field(default_factory=GPSConfig)
    storage: StorageConfig = field(default_factory=StorageConfig)
    alerts: AlertConfig = field(default_factory=AlertConfig)
    sync: SyncConfig = field(default_factory=SyncConfig)
    pipeline: PipelineConfig = field(default_factory=PipelineConfig)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


_SECTION_TYPES = {
    "detector": DetectorConfig,
    "gps": GPSConfig,
    "storage": StorageConfig,
    "alerts": AlertConfig,
    "sync": SyncConfig,
    "pipeline": PipelineConfig,
}


def _build_section(section_cls, raw: dict[str, Any] | None):
    """Create a section dataclass, ignoring unknown keys instead of crashing."""
    raw = raw or {}
    known = {f.name for f in section_cls.__dataclass_fields__.values()}
    unknown = set(raw) - known
    if unknown:
        raise ValueError(
            f"Unknown key(s) {sorted(unknown)} in the '{section_cls.__name__}' "
            "section of the config file."
        )
    return section_cls(**{k: v for k, v in raw.items() if k in known})


def _apply_env_overrides(config: AppConfig) -> None:
    """Let a few environment variables win over the file.

    This is deliberately small. It covers the values you most often want to
    change on a deployed device without editing YAML over SSH.
    """
    env = os.environ
    if "SEASCOPE_SOURCE" in env:
        config.pipeline.source = env["SEASCOPE_SOURCE"]
    if "SEASCOPE_DEVICE" in env:
        config.detector.device = env["SEASCOPE_DEVICE"]
    if "SEASCOPE_GPS_PROVIDER" in env:
        config.gps.provider = env["SEASCOPE_GPS_PROVIDER"]
    if "SEASCOPE_SERIAL_PORT" in env:
        config.gps.serial_port = env["SEASCOPE_SERIAL_PORT"]
    if "SEASCOPE_SYNC_ENDPOINT" in env:
        config.sync.endpoint = env["SEASCOPE_SYNC_ENDPOINT"]
        config.sync.enabled = True
    if "SEASCOPE_DISPLAY" in env:
        config.pipeline.display = env["SEASCOPE_DISPLAY"].lower() in ("1", "true", "yes")


def load_config(path: str | os.PathLike | None = None) -> AppConfig:
    """Load an AppConfig from a YAML file.

    If `path` is None or the file does not exist, you get a fully populated
    config built from the defaults above. That means the project runs out of
    the box with `seascope run` and no config file at all.
    """
    config = AppConfig()

    if path is not None:
        p = Path(path)
        if p.exists():
            with p.open("r", encoding="utf-8") as fh:
                raw = yaml.safe_load(fh) or {}
            for name, section_cls in _SECTION_TYPES.items():
                setattr(config, name, _build_section(section_cls, raw.get(name)))

    _apply_env_overrides(config)
    return config
