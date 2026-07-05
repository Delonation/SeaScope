"""Tests for the alert cooldown that collapses per-frame detections into events."""

from seascope.alerts import AlertDispatcher
from seascope.config import AlertConfig


def test_first_detection_fires():
    d = AlertDispatcher(AlertConfig(cooldown_seconds=30))
    assert d.should_fire("Sea turtle", now=100.0) is True


def test_same_species_within_cooldown_is_suppressed():
    d = AlertDispatcher(AlertConfig(cooldown_seconds=30))
    assert d.should_fire("Sea turtle", now=100.0) is True
    assert d.should_fire("Sea turtle", now=110.0) is False  # 10s < 30s


def test_same_species_after_cooldown_fires_again():
    d = AlertDispatcher(AlertConfig(cooldown_seconds=30))
    assert d.should_fire("Sea turtle", now=100.0) is True
    assert d.should_fire("Sea turtle", now=131.0) is True  # 31s >= 30s


def test_different_species_are_independent():
    d = AlertDispatcher(AlertConfig(cooldown_seconds=30))
    assert d.should_fire("Sea turtle", now=100.0) is True
    assert d.should_fire("Turtle", now=100.0) is True
