# Changelog

## 1.0.0

The first real release. The project went from a handful of one-off detection scripts to a proper package built to run offline on a Jetson Nano.

Added:

- A `seascope` package with a clean split between detection, GPS, storage, alerting, sync, and export.
- GPS support with four interchangeable providers: serial NMEA, gpsd, a fixed coordinate, and none. Real GPS is read on a background thread so it never blocks detection.
- Offline-first storage in SQLite. Every sighting is stored locally with a synced flag, so nothing is lost without a network.
- A per-species alert cooldown that collapses per-frame detections into real sighting events, so a stationary animal is one record, not hundreds.
- Background sync that uploads the backlog to a server when a connection is available and retries anything that fails.
- Export to GeoJSON, CSV, JSON Lines, and a standalone HTML map, so you can see where every animal was found.
- A `seascope` command line with subcommands: run, info, export, sync, extract-frames, export-model.
- YAML configuration with sensible defaults and environment variable overrides.
- A systemd service for running unattended on the Jetson.
- A mock sync server for testing the upload path.
- Unit tests for storage, config, geo export, and the alert cooldown.
- Documentation: architecture, Jetson setup, hardware, and training guides.

Changed:

- Detection now filters to a configurable list of species instead of a hardcoded turtle check.
- Frame extraction is a package function with a frame limit and progress output, not a bare script.

Removed:

- The old loose scripts at the repository root (`turtle_detector.py`, `boat_detector.py`, `script.py`, and the stray copy).
