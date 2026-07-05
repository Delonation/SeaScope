"""Uploading the local log to a server when a network is available.

The device is offline first. Detection and storage never depend on a network.
This layer is the bridge: on a timer, it grabs the sightings that have not been
uploaded yet, POSTs them to a server, and marks them synced only after the
server confirms. If the upload fails (no signal, server down), the records stay
flagged unsynced and get retried on the next pass. Nothing is ever lost.

The Syncer can run inline (call `sync_once`) or on its own background thread
(call `start` / `stop`) so the detection loop is never blocked by the radio.
"""

from __future__ import annotations

import logging
import threading

from .config import SyncConfig
from .storage import DetectionStore

logger = logging.getLogger(__name__)


class Syncer:
    def __init__(self, config: SyncConfig, store: DetectionStore):
        self.config = config
        self.store = store
        self._thread: threading.Thread | None = None
        self._stop = threading.Event()

    def sync_once(self) -> int:
        """Try to upload one batch. Returns how many records were confirmed."""
        if not self.config.endpoint:
            logger.debug("No sync endpoint configured, skipping upload.")
            return 0

        try:
            import requests
        except ImportError:
            logger.error("The requests package is required for syncing.")
            return 0

        pending = self.store.unsynced(limit=self.config.batch_size)
        if not pending:
            return 0

        headers = {"Content-Type": "application/json"}
        if self.config.api_token:
            headers["Authorization"] = f"Bearer {self.config.api_token}"

        payload = [rec.to_payload() for rec in pending]
        try:
            resp = requests.post(
                self.config.endpoint, json=payload, headers=headers, timeout=10
            )
            resp.raise_for_status()
        except Exception as exc:
            # Expected whenever the device is out of range. Keep the records
            # queued and try again later.
            logger.info("Sync deferred (%s). %d sighting(s) still queued.", exc, len(pending))
            return 0

        ids = [rec.id for rec in pending if rec.id is not None]
        self.store.mark_synced(ids)
        logger.info("Synced %d sighting(s) to %s", len(ids), self.config.endpoint)
        return len(ids)

    def start(self) -> None:
        """Run sync_once on a loop in the background."""
        if not self.config.enabled or self._thread is not None:
            return
        self._stop.clear()
        self._thread = threading.Thread(target=self._run, name="syncer", daemon=True)
        self._thread.start()
        logger.info("Background sync started (every %.0fs).", self.config.interval_seconds)

    def stop(self) -> None:
        self._stop.set()
        if self._thread is not None:
            self._thread.join(timeout=2.0)
            self._thread = None

    def _run(self) -> None:
        while not self._stop.is_set():
            try:
                self.sync_once()
            except Exception as exc:  # never let the sync thread die
                logger.warning("Unexpected sync error: %s", exc)
            self._stop.wait(self.config.interval_seconds)
