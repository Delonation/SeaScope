# Contributing

Thanks for taking a look. This is a small project, so the process is light.

## Getting set up

```bash
python -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
pytest
```

If the tests pass, you are ready.

## How the code is organized

Read [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) first. The short version: each module in `src/seascope` does one job, and the pipeline strings them together. The rule that shapes everything is that detection and storage must work with no network. Sync is the only part allowed to assume the internet exists, and even it treats the network as usually absent.

## Ground rules

- Keep the hot path (read frame, detect, store) simple and synchronous. Long-running or blocking work goes on a background thread, like the GPS reader and the syncer already do.
- Add a test for anything that does not need a camera or a GPU. Storage, config, geo export, and the alert cooldown all have tests and are the model to follow.
- If you touch geo export, remember GeoJSON is `[longitude, latitude]`. There is a test guarding that. Do not remove it.
- Match the style of the code already there. Small functions, plain names, comments that explain why rather than what.

## Adding common things

- A new alert channel: add a method to `AlertDispatcher.fire` and a field to `AlertConfig`.
- A new GPS source: subclass `GPSProvider` and wire it into `create_gps`.
- A new export format: add a writer to `geo.py` and a choice to the `export` subcommand in `cli.py`.

## Before you open a pull request

- Run `pytest` and make sure it is green.
- If you added a dependency, put it in the right place: `requirements.txt` for the laptop, and think hard before adding anything to `requirements-jetson.txt`, because the Jetson gets torch and OpenCV from NVIDIA, not PyPI.
- Note your change in `CHANGELOG.md` under an unreleased heading.
