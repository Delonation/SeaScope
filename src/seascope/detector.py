"""Species detector built on top of Ultralytics YOLO.

The original scripts loaded a YOLO model, ran it on a frame, and drew a box for
anything whose class name contained "turtle". That idea is sound, so it lives on
here, just wrapped in a small class that is easy to test, reuse, and point at
different species without touching the pipeline.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass

import numpy as np

from .config import DetectorConfig

logger = logging.getLogger(__name__)


@dataclass
class Detection:
    """One thing the model found in one frame."""

    label: str
    confidence: float
    # Bounding box in pixel coordinates: top-left and bottom-right.
    x1: int
    y1: int
    x2: int
    y2: int

    @property
    def center(self) -> tuple[int, int]:
        return (self.x1 + self.x2) // 2, (self.y1 + self.y2) // 2

    @property
    def area(self) -> int:
        return max(0, self.x2 - self.x1) * max(0, self.y2 - self.y1)


def _resolve_device(requested: str) -> str:
    """Turn the config's device string into something YOLO understands.

    "auto" becomes "cuda" when a GPU is present (the normal case on a Jetson)
    and "cpu" otherwise, so the same config works on a laptop and in the field.
    """
    if requested and requested.lower() != "auto":
        return requested
    try:
        import torch

        if torch.cuda.is_available():
            return "cuda"
    except Exception:  # torch missing or broken, fall back to CPU
        pass
    return "cpu"


class Detector:
    """Wraps a YOLO model and filters its output down to target species."""

    def __init__(self, config: DetectorConfig):
        # Import here so that simply importing the package does not drag in the
        # heavy ultralytics/torch stack (useful for tests and tooling).
        from ultralytics import YOLO

        self.config = config
        self.device = _resolve_device(config.device)
        logger.info("Loading detector weights from %s on %s", config.weights, self.device)

        self.model = YOLO(config.weights)
        self.class_names: dict[int, str] = dict(self.model.names)

        # Precompute which class IDs count as a target species. This is the same
        # substring match the original turtle_detector.py used, generalised to a
        # list of words so you can watch for several species at once.
        wanted = [w.lower() for w in config.target_species]
        self.target_ids = {
            cls_id
            for cls_id, name in self.class_names.items()
            if any(word in name.lower() for word in wanted)
        }
        if not self.target_ids:
            logger.warning(
                "None of the target species %s match a class in these weights. "
                "The model knows classes like: %s ...",
                config.target_species,
                list(self.class_names.values())[:8],
            )
        else:
            logger.info(
                "Watching for class IDs %s (%s)",
                sorted(self.target_ids),
                [self.class_names[i] for i in sorted(self.target_ids)],
            )

    def detect(self, frame: np.ndarray) -> list[Detection]:
        """Run the model on one BGR frame and return only target-species boxes."""
        results = self.model(
            frame,
            conf=self.config.confidence,
            iou=self.config.iou,
            imgsz=self.config.image_size,
            device=self.device,
            verbose=False,
        )[0]

        detections: list[Detection] = []
        for x1, y1, x2, y2, conf, cls in results.boxes.data.tolist():
            cls_id = int(cls)
            if cls_id not in self.target_ids:
                continue
            detections.append(
                Detection(
                    label=self.class_names.get(cls_id, str(cls_id)),
                    confidence=float(conf),
                    x1=int(x1),
                    y1=int(y1),
                    x2=int(x2),
                    y2=int(y2),
                )
            )
        return detections
