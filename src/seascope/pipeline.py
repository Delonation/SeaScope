"""The detection pipeline: the loop that ties everything together.

For each frame from the source it:

  1. runs the detector and keeps only target species,
  2. asks the GPS provider for the current latitude and longitude,
  3. decides, using the alert cooldown, whether this is a *new* sighting or just
     the same animal still in view,
  4. for a new sighting: saves an annotated snapshot, writes a row to the
     database, and fires an alert,
  5. optionally shows a live preview,
  6. lets the background syncer push the backlog to a server when online.

Steps 2 to 5 are exactly the "detect species, tag it with where it was, save it
so we know where they exist" goal, running fully offline.
"""

from __future__ import annotations

import logging
import time
from pathlib import Path

import cv2

from .alerts import AlertDispatcher
from .config import AppConfig
from .detector import Detector
from .gps import GPSProvider, create_gps
from .storage import DetectionRecord, DetectionStore
from .sync import Syncer
from .utils import FPSCounter, draw_detections, draw_hud

logger = logging.getLogger(__name__)


def _open_source(source: str) -> cv2.VideoCapture:
    """Open a file path, a camera index like '0', or a stream URL."""
    if source.isdigit():
        cap = cv2.VideoCapture(int(source))
    else:
        cap = cv2.VideoCapture(source)
    if not cap.isOpened():
        raise RuntimeError(f"Could not open video source: {source!r}")
    return cap


class DetectionPipeline:
    def __init__(
        self,
        config: AppConfig,
        detector: Detector | None = None,
        gps: GPSProvider | None = None,
        store: DetectionStore | None = None,
    ):
        self.config = config
        # These are injectable so tests can pass fakes, but in normal use the
        # pipeline builds them from config.
        self.detector = detector or Detector(config.detector)
        self.gps = gps or create_gps(config.gps)
        self.store = store or DetectionStore(config.storage.database)
        self.alerts = AlertDispatcher(config.alerts)
        self.syncer = Syncer(config.sync, self.store)
        self._snapshot_dir = Path(config.storage.snapshot_dir)

    def run(self) -> None:
        cfg = self.config
        self.gps.start()
        self.syncer.start()

        cap = _open_source(cfg.pipeline.source)
        fps = FPSCounter()
        frame_index = 0
        sighting_count = 0
        logger.info("SeaScope running. Source: %s", cfg.pipeline.source)

        try:
            while True:
                ret, frame = cap.read()
                if not ret:
                    if cfg.pipeline.loop:
                        cap.set(cv2.CAP_PROP_POS_FRAMES, 0)
                        continue
                    break

                frame_index += 1
                detections = []
                # Frame striding: skip the model on some frames to save compute
                # on the Nano, but keep drawing so the preview stays smooth.
                if frame_index % max(1, cfg.detector.frame_stride) == 0:
                    detections = self.detector.detect(frame)

                fix = self.gps.get_fix()
                now = time.time()

                for det in detections:
                    # The cooldown is what turns a stream of per-frame boxes into
                    # discrete sighting events, one animal at a time.
                    if not self.alerts.should_fire(det.label, now):
                        continue
                    record = self._make_record(det, fix, now)
                    if cfg.storage.save_snapshots:
                        record.snapshot_path = self._save_snapshot(frame, det, record)
                    self.store.record(record)
                    self.alerts.fire(record)
                    sighting_count += 1

                current_fps = fps.tick()
                if cfg.pipeline.display:
                    view = draw_detections(frame, detections)
                    gps_text = (
                        f"{fix.lat:.4f},{fix.lon:.4f}" if fix else "no fix"
                    )
                    draw_hud(view, current_fps, sighting_count, gps_text)
                    cv2.imshow("SeaScope", view)
                    if cv2.waitKey(1) & 0xFF == ord("q"):
                        logger.info("Quit requested.")
                        break
        finally:
            cap.release()
            if cfg.pipeline.display:
                cv2.destroyAllWindows()
            self.gps.stop()
            self.syncer.stop()
            logger.info(
                "Stopped. %d sighting(s) recorded this run. %s",
                sighting_count,
                self.store.stats(),
            )
            self.store.close()

    def _make_record(self, det, fix, now: float) -> DetectionRecord:
        return DetectionRecord(
            species=det.label,
            confidence=det.confidence,
            lat=fix.lat if fix else None,
            lon=fix.lon if fix else None,
            altitude=fix.altitude if fix else None,
            timestamp=now,
            source=self.config.pipeline.source,
        )

    def _save_snapshot(self, frame, det, record: DetectionRecord) -> str:
        self._snapshot_dir.mkdir(parents=True, exist_ok=True)
        stamp = time.strftime("%Y%m%d-%H%M%S", time.gmtime(record.timestamp))
        safe_species = record.species.replace(" ", "_").lower()
        filename = f"{safe_species}_{stamp}_{det.center[0]}x{det.center[1]}.jpg"
        path = self._snapshot_dir / filename
        annotated = draw_detections(frame.copy(), [det])
        cv2.imwrite(str(path), annotated)
        return str(path)
