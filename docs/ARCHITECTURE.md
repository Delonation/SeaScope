# Architecture

This is a tour of how SeaScope is put together and why it is split the way it is. If you just want to run the thing, the README is enough. Read this if you want to change it.

## The one idea that shapes everything

The device is offline first. Detection and storage never touch the network. Uploading is a separate, optional thing that happens later. If you keep that in mind, most of the design decisions explain themselves.

## The flow of one frame

```
frame ──▶ Detector.detect() ──▶ [Detection, Detection, ...]
                                       │  (only target species)
GPSProvider.get_fix() ─────────────────┤
                                       ▼
                        AlertDispatcher.should_fire(species)
                                       │  new event?
                                       ▼
              DetectionStore.record(DetectionRecord)   ← the source of truth
                                       │
                        AlertDispatcher.fire(record)
```

Every frame goes through the detector. Detections that are not a target species are dropped right away. The survivors get the current GPS fix attached, then the alert cooldown decides whether this is a genuinely new sighting or the same animal the detector has been seeing for the last thirty frames. Only new sightings get written and alerted.

## The pieces

Each module does one job and hands off to the next. They are deliberately small so you can test them without a camera or a GPU.

### config.py

Reads one YAML file into a set of small dataclasses. Anything you leave out gets a sensible default, so the project runs with no config file at all. A handful of settings can be overridden with environment variables, which matters on a headless device where editing YAML over SSH is annoying. Unknown keys raise an error instead of being silently ignored, so a typo in the config does not turn into a confusing runtime bug.

### detector.py

Wraps an Ultralytics YOLO model. Its real job is filtering: the Open Images weights know hundreds of classes, and this narrows them to the handful you care about with a substring match on the class names. That is the same trick the original turtle script used, generalized to a list of species. It returns plain `Detection` objects (label, confidence, box) so nothing downstream has to know anything about YOLO.

The heavy `ultralytics` and `torch` imports live inside the class, not at the top of the file. That way importing the package for a test or a tooling script does not drag in the whole deep-learning stack.

### gps.py

Four interchangeable providers behind one interface: `serial`, `gpsd`, `fixed`, and `none`. The two that talk to hardware read on a background thread and cache the latest fix, so `get_fix()` returns instantly and the detection loop never blocks on a satellite. The factory picks the right one from config, and the hardware providers carry the fixed coordinate as a fallback for the gap before the first real fix arrives.

### storage.py

A thin wrapper around a SQLite table. SQLite is the right call for a field device: one file, no server, transactional, already on the Jetson. Each sighting is one row with a `synced` flag. That flag is the entire contract with the sync layer: unsynced rows are the outbox.

### alerts.py

Holds the cooldown logic and the alert channels. The cooldown is what turns a stream of per-frame boxes into discrete events. Without it, a stationary turtle would generate hundreds of identical records and hundreds of alerts. The pipeline uses `should_fire` for both jobs, so the alert rule and the logging rule stay in sync by construction.

### sync.py

Takes unsynced rows, POSTs them to a server, and marks them synced only after the server confirms. It can run inline or on a background thread. Every failure path leaves the rows queued, so losing signal mid-upload costs nothing. This is the only module that assumes a network exists, and even it treats the network as something that usually is not there.

### geo.py

Turns the log into GeoJSON, CSV, and a standalone HTML map. GeoJSON is the payoff: it is the universal format for points on a map, so the data drops straight into QGIS, geojson.io, Leaflet, or ArcGIS. The one thing to be careful about is coordinate order. GeoJSON is always `[longitude, latitude]`, which is the reverse of how people say it, and getting it backwards is the most common geospatial bug there is. There is a unit test whose only job is to guard that order.

### pipeline.py

The main loop. It owns the source, walks frames, and calls everything above in order. Its dependencies can be injected, so a test can hand it a fake detector and a fake GPS and drive the whole loop without hardware. It also does the practical things: frame striding to save compute on the Nano, an optional preview window with a heads-up display, and clean startup and shutdown of the background GPS and sync threads.

### cli.py

Argparse with one subcommand per job: `run`, `info`, `export`, `sync`, `extract-frames`, `export-model`. Thin on purpose. Each subcommand loads config, does one thing, and returns.

## Why threads and not async

There are exactly two things that would otherwise block the detection loop: reading a serial GPS and uploading over a flaky network. Both are simple, long-lived background jobs. A thread each is easier to reason about than an event loop, and it keeps the hot path (read frame, detect, store) as plain synchronous code that is easy to follow and easy to profile.

## Where the state lives

There is exactly one piece of durable state: the SQLite database. Snapshots and exports are derived from it and can be regenerated or thrown away. If you back up one file, back up that one.

## Extending it

- **A new alert channel** (email, MQTT, a buzzer): add a method to `AlertDispatcher.fire` and a setting in `AlertConfig`.
- **A new GPS source**: subclass `GPSProvider` (or `_BackgroundReader` if it polls hardware) and add a branch to `create_gps`.
- **A new export format**: add a writer to `geo.py` and a choice to the `export` subcommand.
- **A different model entirely**: as long as it returns boxes with class names, wrap it to produce `Detection` objects and the rest of the pipeline does not change.
