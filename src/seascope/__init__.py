"""SeaScope: edge marine wildlife detection and geo-logging.

SeaScope runs a YOLO object detector on a live camera or a recorded video,
keeps only the marine species you care about (sea turtles by default),
stamps every sighting with a GPS latitude and longitude, and stores it
locally so nothing is lost when the device is offline. When a network is
available it pushes the backlog to a server and can export the whole log as
GeoJSON so you can see on a map exactly where each animal was found.

The package is designed to sit on an NVIDIA Jetson Nano in the field, but it
runs fine on a laptop for development and demos.

Author: Hammad Abid Hussain (https://github.com/Delonation)
"""

from .config import AppConfig, load_config
from .detector import Detection, Detector
from .gps import GPSFix, create_gps
from .storage import DetectionStore, DetectionRecord
from .pipeline import DetectionPipeline

__all__ = [
    "AppConfig",
    "load_config",
    "Detection",
    "Detector",
    "GPSFix",
    "create_gps",
    "DetectionStore",
    "DetectionRecord",
    "DetectionPipeline",
]

__version__ = "1.0.0"
__author__ = "Hammad Abid Hussain"
