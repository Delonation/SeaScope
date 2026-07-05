"""Tests for config loading, defaults, and environment overrides."""

import textwrap

import pytest

from seascope.config import load_config


def test_defaults_when_no_file():
    cfg = load_config(None)
    assert cfg.detector.confidence == 0.35
    assert cfg.gps.provider == "fixed"
    assert cfg.pipeline.display is True


def test_missing_file_falls_back_to_defaults(tmp_path):
    cfg = load_config(tmp_path / "does_not_exist.yaml")
    assert cfg.detector.weights.endswith(".pt")


def test_partial_config_overrides_only_named_values(tmp_path):
    path = tmp_path / "c.yaml"
    path.write_text(
        textwrap.dedent(
            """
            detector:
              confidence: 0.6
            gps:
              provider: serial
              serial_port: /dev/ttyACM0
            """
        )
    )
    cfg = load_config(path)
    assert cfg.detector.confidence == 0.6
    assert cfg.gps.provider == "serial"
    assert cfg.gps.serial_port == "/dev/ttyACM0"
    # Untouched values keep their defaults.
    assert cfg.detector.iou == 0.45


def test_unknown_key_raises(tmp_path):
    path = tmp_path / "c.yaml"
    path.write_text("detector:\n  banana: true\n")
    with pytest.raises(ValueError):
        load_config(path)


def test_env_override_wins(tmp_path, monkeypatch):
    monkeypatch.setenv("SEASCOPE_GPS_PROVIDER", "none")
    monkeypatch.setenv("SEASCOPE_SOURCE", "0")
    cfg = load_config(None)
    assert cfg.gps.provider == "none"
    assert cfg.pipeline.source == "0"
