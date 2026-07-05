"""Alerting for new sightings.

Raw detections fire on every frame. A turtle that stays in view for one minute
at 30 fps would produce roughly 1800 detections, and you do not want 1800
alerts. The dispatcher collapses those into meaningful events using a per-species
cooldown: once a species alerts, it stays quiet for `cooldown_seconds` before it
can alert again. The pipeline uses the same rule to decide when to actually
write a sighting, so the log stays clean too.
"""

from __future__ import annotations

import logging

from .config import AlertConfig
from .storage import DetectionRecord

logger = logging.getLogger(__name__)


class AlertDispatcher:
    def __init__(self, config: AlertConfig):
        self.config = config
        # species -> timestamp of the last alert we let through.
        self._last_alert: dict[str, float] = {}

    def should_fire(self, species: str, now: float) -> bool:
        """True if enough time has passed since this species last alerted."""
        last = self._last_alert.get(species)
        if last is None or (now - last) >= self.config.cooldown_seconds:
            self._last_alert[species] = now
            return True
        return False

    def fire(self, record: DetectionRecord) -> None:
        """Send the alert through every channel that is enabled."""
        if self.config.console:
            self._console(record)
        if self.config.webhook_url:
            self._webhook(record)

    def _console(self, record: DetectionRecord) -> None:
        loc = (
            f"{record.lat:.5f}, {record.lon:.5f}"
            if record.lat is not None and record.lon is not None
            else "location unknown"
        )
        logger.info(
            "SIGHTING  %s  (%.0f%%)  at %s",
            record.species,
            record.confidence * 100,
            loc,
        )

    def _webhook(self, record: DetectionRecord) -> None:
        try:
            import requests

            requests.post(self.config.webhook_url, json=record.to_payload(), timeout=5)
        except Exception as exc:
            # A webhook is a nice-to-have. If the network is down we simply log
            # and move on; the sighting is already safe in the database.
            logger.warning("Webhook failed (%s). Sighting is still stored locally.", exc)
