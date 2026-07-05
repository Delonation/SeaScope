"""Small helpers shared across the package: logging, drawing, and FPS tracking."""

from __future__ import annotations

import logging
import time
from collections import deque

import cv2
import numpy as np

from .detector import Detection


def setup_logging(level: int = logging.INFO) -> None:
    logging.basicConfig(
        level=level,
        format="%(asctime)s  %(levelname)-7s  %(name)s  %(message)s",
        datefmt="%H:%M:%S",
    )


# Bright, readable colours in BGR (OpenCV's channel order).
_BOX_COLOR = (0, 200, 90)
_TEXT_COLOR = (255, 255, 255)


def draw_detections(frame: np.ndarray, detections: list[Detection]) -> np.ndarray:
    """Draw labelled boxes on a copy-free view of the frame and return it."""
    for det in detections:
        cv2.rectangle(frame, (det.x1, det.y1), (det.x2, det.y2), _BOX_COLOR, 2)
        label = f"{det.label} {det.confidence:.2f}"
        (tw, th), _ = cv2.getTextSize(label, cv2.FONT_HERSHEY_SIMPLEX, 0.6, 2)
        cv2.rectangle(
            frame, (det.x1, det.y1 - th - 8), (det.x1 + tw + 4, det.y1), _BOX_COLOR, -1
        )
        cv2.putText(
            frame,
            label,
            (det.x1 + 2, det.y1 - 5),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.6,
            _TEXT_COLOR,
            2,
        )
    return frame


def draw_hud(frame: np.ndarray, fps: float, count: int, gps_text: str) -> np.ndarray:
    """Draw a small heads-up display in the top-left corner."""
    lines = [f"FPS: {fps:4.1f}", f"Sightings: {count}", f"GPS: {gps_text}"]
    y = 24
    for line in lines:
        cv2.putText(
            frame, line, (10, y), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 0, 0), 4
        )
        cv2.putText(
            frame, line, (10, y), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 1
        )
        y += 26
    return frame


class FPSCounter:
    """Rolling average frames-per-second over the last N frame times."""

    def __init__(self, window: int = 30):
        self._times: deque[float] = deque(maxlen=window)
        self._last = time.time()

    def tick(self) -> float:
        now = time.time()
        self._times.append(now - self._last)
        self._last = now
        if not self._times:
            return 0.0
        avg = sum(self._times) / len(self._times)
        return 1.0 / avg if avg > 0 else 0.0
