# SeaScope

Spot marine wildlife on a camera, tag every sighting with a GPS latitude and longitude, and keep a record of it even when there is no internet. SeaScope is built to run on an NVIDIA Jetson Nano out in the field so you can answer one simple question: where are the animals actually showing up?

The project started as a set of throwaway scripts for detecting sea turtles in video. This is the grown-up version. It still detects sea turtles by default, but now it geotags each sighting, stores everything in a local database that survives reboots and dead zones, and pushes the backlog to a server whenever a connection comes back. When you want to look at the data, one command turns the whole log into a map.

Author: Hammad Abid Hussain ([github.com/Delonation](https://github.com/Delonation))

---

## Why this exists

If you care about a species, the first thing you need is data on where it is. A person with binoculars and a notebook can do this, but they get tired, they cannot be in ten places at once, and they cannot watch a reef at 3am. A small camera with a detector on it can.

The hard parts are not the detection. They are everything around it:

- The device is usually offline. Cellular is spotty on the water and satellite is expensive, so the system cannot assume a network. It has to work first and sync later.
- A location is useless without a timestamp, and a detection is useless without a location. Every record needs all three: what, when, and where.
- One turtle sitting in front of the camera for a minute is one sighting, not eighteen hundred. The raw model fires on every frame, so something has to collapse that into real events.
- It has to survive being left alone. No babysitting, no reconnecting to a screen, just power it and walk away.

SeaScope is the plumbing for all of that.

## What it does

```
 camera / video ──▶ YOLO detector ──▶ keep target species only
                                            │
                    GPS (lat, lon) ─────────┤
                                            ▼
                                   new sighting? (cooldown)
                                            │ yes
                          ┌─────────────────┼──────────────────┐
                          ▼                 ▼                  ▼
                   save snapshot      write to SQLite      fire alert
                                            │
                                   (later, when online)
                                            ▼
                                   sync to server  ──▶  export as GeoJSON / map
```

1. Read frames from a camera, a video file, or a stream.
2. Run a YOLOv8 detector and keep only the species you asked for. Sea turtles by default, but it is one line of config to watch for something else.
3. Ask the GPS for the current position and stamp the sighting with it.
4. Decide whether this is a new sighting or the same animal still in view, using a per-species cooldown.
5. For a new sighting, save an annotated snapshot, write a row to a local SQLite database, and fire an alert (console, and optionally a webhook).
6. In the background, when a network is available, upload anything that has not been sent yet. Nothing is dropped if the upload fails, it just waits for the next try.
7. Whenever you want, export the whole log as GeoJSON, CSV, or a standalone map page so you can see where everything was found.

Steps 1 through 5 run completely offline.

## Project layout

```
CA-Sea/
├── src/seascope/          the Python package
│   ├── config.py          load settings from YAML, with env overrides
│   ├── detector.py        YOLO wrapper that filters to target species
│   ├── gps.py             serial NMEA, gpsd, fixed, or no GPS
│   ├── storage.py         offline-first SQLite store for sightings
│   ├── alerts.py          cooldown logic and alert channels
│   ├── sync.py            upload the backlog to a server when online
│   ├── geo.py             export to GeoJSON, CSV, and an HTML map
│   ├── frames.py          split a video into frames for dataset building
│   ├── pipeline.py        the main loop that ties it all together
│   └── cli.py             the `seascope` command
├── config/config.yaml     all runtime settings
├── models/                YOLO weights (.pt)
├── data/
│   ├── samples/           sample videos for testing
│   ├── frames/            extracted frames
│   └── output/            the database, snapshots, and exports (created at runtime)
├── deploy/systemd/        run SeaScope as a service on the Jetson
├── docs/                  setup guides and architecture notes
├── tests/                 unit tests
└── scripts/               helper scripts
```

## Quick start (laptop or desktop)

You need Python 3.9 or newer.

```bash
# 1. Create and activate a virtual environment
python -m venv .venv
source .venv/bin/activate        # on Windows: .venv\Scripts\activate

# 2. Install
pip install -r requirements.txt
pip install -e .                 # makes the `seascope` command available

# 3. Run on the bundled sample video
seascope run
```

A window opens showing the sample clip with boxes drawn around any sea turtle it finds, plus a small readout of the frame rate, the running sighting count, and the current GPS position. Press `q` to quit.

Then look at what it recorded:

```bash
seascope info                    # a summary of the stored sightings
seascope export geojson          # write data/output/sightings.geojson
seascope export html             # write a map page you can open in a browser
```

Drop the GeoJSON file into [geojson.io](https://geojson.io) or QGIS and every sighting appears as a point on the map.

## Configuration

Everything lives in [config/config.yaml](config/config.yaml). You only set the values you want to change, because every setting has a default. The sections are:

| Section | What it controls |
| --- | --- |
| `detector` | which weights to load, which species to keep, confidence threshold, image size, device, frame stride |
| `gps` | where location comes from: `serial`, `gpsd`, `fixed`, or `none` |
| `storage` | the database path, snapshot folder, and whether to save snapshots |
| `alerts` | console output, the cooldown window, and an optional webhook |
| `sync` | whether to upload, the server endpoint, and how often to try |
| `pipeline` | the video source, whether to show a preview, and whether to loop |

A few settings can also be set through environment variables, which is handy on a headless device:

```bash
export SEASCOPE_SOURCE=0                 # use camera 0
export SEASCOPE_GPS_PROVIDER=serial      # read a real GPS
export SEASCOPE_SERIAL_PORT=/dev/ttyUSB0
export SEASCOPE_DISPLAY=0                 # run without a preview window
seascope run
```

### Watching for a different species

The Open Images weights (`yolov8*-oiv7.pt`) know hundreds of classes, so you are not limited to turtles. Change one list:

```yaml
detector:
  target_species:
    - turtle
    - dolphin
    - whale
    - shark
```

The match is a case-insensitive substring against the model's class names, so `turtle` catches both `Turtle` and `Sea turtle`. If none of your words match any class, SeaScope warns you at startup and prints some of the class names the model does know.

## GPS options

The whole point is knowing where an animal was, so the location source matters. There are four:

- **serial**: read NMEA sentences straight from a USB GPS dongle. This is the normal field setup. On the Jetson the dongle usually appears as `/dev/ttyUSB0` or `/dev/ttyACM0`. Needs `pyserial` and `pynmea2` (`pip install -r requirements.txt` includes them).
- **gpsd**: talk to a running `gpsd` daemon. Useful if you already manage GPS that way. Needs the `gpsd-py3` package.
- **fixed**: always return one coordinate from the config. Right for a camera that never moves, like one bolted to a dock or a buoy, and for demos.
- **none**: record sightings without a location. Detection still works, the coordinates are just blank.

Real GPS is read on a background thread and the latest fix is cached, so waiting for a satellite never stalls the detection loop. Before the first real fix arrives, the serial and gpsd providers fall back to the fixed coordinate so early sightings still get an approximate position.

## Running on the Jetson Nano

The Nano is the target device, and it is a bit particular because it is ARM64 with an older CUDA stack. You cannot just `pip install torch` on it. The full walkthrough is in [docs/JETSON_SETUP.md](docs/JETSON_SETUP.md), but the short version is:

1. Flash JetPack, then install NVIDIA's prebuilt PyTorch wheel that matches your JetPack version.
2. Build torchvision from source to match that torch.
3. Install the rest with `pip install -r requirements-jetson.txt`.
4. Convert the model to TensorRT for a big speed jump: `seascope export-model models/yolov8s-oiv7.pt --format engine --half`.
5. Set `config/config.yaml` to `display: false` and point the source at your camera.
6. Install the systemd service in [deploy/systemd/](deploy/systemd/) so it starts on boot and restarts if it ever crashes.

Once the service is running, the device does its job with no screen and no keyboard. It watches, it logs, and it syncs when it can.

## Getting the data off the device

Three ways, depending on whether you have a network.

**Online, automatic.** Turn on sync in the config and point it at your server:

```yaml
sync:
  enabled: true
  endpoint: https://your-server.example.com/api/sightings
  api_token: your-token-here
```

The server receives a POST with a JSON array of sightings. SeaScope only marks them as synced after the server confirms, so a failed upload just means it tries again later.

**Offline, by hand.** Pull the SQLite file or a snapshot USB drive and export locally:

```bash
seascope export geojson -o sightings.geojson
seascope export csv -o sightings.csv
seascope export html -o map.html
```

**One-off push.** Force a single sync attempt without running the whole pipeline:

```bash
seascope sync --endpoint https://your-server.example.com/api/sightings
```

## Building your own dataset

The pretrained turtle class is a good start, but if you want to detect a species the model does not know, or improve accuracy on your own footage, you fine-tune. That starts with turning video into labeled frames:

```bash
seascope extract-frames data/samples/st3.mp4 -o data/frames/turtle --every 10
```

That saves one frame out of every ten. Label them with a tool like [labelImg](https://github.com/HumanSignal/labelImg) or [Roboflow](https://roboflow.com), then train with Ultralytics. See [docs/TRAINING.md](docs/TRAINING.md) for the walkthrough.

## Testing

The logic that does not need a camera or a model (storage, config, geo export, the alert cooldown) is covered by unit tests:

```bash
pip install -e ".[dev]"
pytest
```

## Command reference

```
seascope run              run the live detection and geo-logging pipeline
seascope info             print a summary of the stored sightings
seascope export FORMAT    export the log (geojson, csv, html, or jsonl)
seascope sync             push unsynced sightings to the server once
seascope extract-frames   split a video into still frames
seascope export-model     convert weights to ONNX or TensorRT for the Jetson
```

Add `--help` to any of them for the full options.

## Where to read more

- [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) explains how the pieces fit together and why they are split the way they are.
- [docs/JETSON_SETUP.md](docs/JETSON_SETUP.md) is the field-device setup, start to finish.
- [docs/HARDWARE.md](docs/HARDWARE.md) is a parts list for a working build.
- [docs/TRAINING.md](docs/TRAINING.md) covers fine-tuning on your own species.

## License

MIT. See [LICENSE](LICENSE).
