"""Turn a video into still frames.

This is the tidied-up descendant of the old script.py. Pulling frames out of a
clip is how you build a dataset to fine-tune the detector on your own species,
so it earns a proper place in the package with a return value, a frame limit,
and progress logging instead of a bare script.
"""

from __future__ import annotations

import logging
from pathlib import Path

import cv2

logger = logging.getLogger(__name__)


def extract_frames(
    video_path: str,
    output_dir: str,
    every: int = 10,
    limit: int = 0,
) -> int:
    """Save one frame out of every `every` frames from `video_path`.

    Args:
        video_path: input video file.
        output_dir: directory to write JPEGs into (created if needed).
        every: keep one frame out of this many. 10 means roughly 3 fps from a
            30 fps clip.
        limit: stop after this many saved frames. 0 means no limit.

    Returns:
        The number of frames actually written.
    """
    out = Path(output_dir)
    out.mkdir(parents=True, exist_ok=True)

    cap = cv2.VideoCapture(video_path)
    if not cap.isOpened():
        raise RuntimeError(f"Could not open video: {video_path!r}")

    read = 0
    saved = 0
    try:
        while True:
            ret, frame = cap.read()
            if not ret:
                break
            if read % max(1, every) == 0:
                path = out / f"frame_{read:05d}.jpg"
                cv2.imwrite(str(path), frame)
                saved += 1
                if saved % 50 == 0:
                    logger.info("Saved %d frames so far...", saved)
                if limit and saved >= limit:
                    break
            read += 1
    finally:
        cap.release()

    logger.info("Done. Saved %d frame(s) from %d read.", saved, read)
    return saved
