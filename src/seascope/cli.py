"""Command line interface for SeaScope.

Subcommands:

  run             run the live detection + geo-logging pipeline
  info            print a summary of the stored sightings
  export          write the log out as geojson / csv / html / jsonl
  sync            push unsynced sightings to the server once
  extract-frames  chop a video into still frames (for building a dataset)
  export-model    convert weights to ONNX or TensorRT for the Jetson

Run `seascope <command> --help` for the options of each.
"""

from __future__ import annotations

import argparse
import logging
import sys

from .config import load_config
from .storage import DetectionStore
from .utils import setup_logging


def _add_common(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "-c", "--config", default="config/config.yaml",
        help="Path to the YAML config file (defaults are used if it is missing).",
    )
    parser.add_argument(
        "-v", "--verbose", action="store_true", help="Enable debug logging."
    )


def cmd_run(args: argparse.Namespace) -> int:
    from .pipeline import DetectionPipeline

    config = load_config(args.config)
    if args.source:
        config.pipeline.source = args.source
    if args.no_display:
        config.pipeline.display = False
    if args.loop:
        config.pipeline.loop = True
    DetectionPipeline(config).run()
    return 0


def cmd_info(args: argparse.Namespace) -> int:
    config = load_config(args.config)
    with DetectionStore(config.storage.database) as store:
        stats = store.stats()
    print(f"Database : {config.storage.database}")
    print(f"Total    : {stats['total']} sightings")
    print(f"Pending  : {stats['pending_sync']} waiting to sync")
    if stats["by_species"]:
        print("By species:")
        for species, n in stats["by_species"].items():
            print(f"  {species:20s} {n}")
    return 0


def cmd_export(args: argparse.Namespace) -> int:
    from . import geo

    config = load_config(args.config)
    with DetectionStore(config.storage.database) as store:
        records = store.all()

    writers = {
        "geojson": (geo.write_geojson, "data/output/sightings.geojson"),
        "csv": (geo.write_csv, "data/output/sightings.csv"),
        "html": (geo.write_html_map, "data/output/sightings_map.html"),
        "jsonl": (None, "data/output/sightings.jsonl"),
    }
    writer, default_out = writers[args.format]
    out = args.output or default_out

    if args.format == "jsonl":
        with DetectionStore(config.storage.database) as store:
            n = store.export_jsonl(out)
    else:
        n = writer(records, out)

    print(f"Wrote {n} record(s) to {out}")
    return 0


def cmd_sync(args: argparse.Namespace) -> int:
    from .sync import Syncer

    config = load_config(args.config)
    if args.endpoint:
        config.sync.endpoint = args.endpoint
    with DetectionStore(config.storage.database) as store:
        n = Syncer(config.sync, store).sync_once()
    print(f"Synced {n} sighting(s).")
    return 0


def cmd_extract_frames(args: argparse.Namespace) -> int:
    from .frames import extract_frames

    n = extract_frames(args.video, args.output, every=args.every, limit=args.limit)
    print(f"Saved {n} frame(s) to {args.output}")
    return 0


def cmd_export_model(args: argparse.Namespace) -> int:
    from ultralytics import YOLO

    model = YOLO(args.weights)
    path = model.export(format=args.format, imgsz=args.imgsz, half=args.half)
    print(f"Exported model to {path}")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="seascope",
        description="Edge marine wildlife detection and geo-logging.",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_run = sub.add_parser("run", help="Run the detection and geo-logging pipeline.")
    _add_common(p_run)
    p_run.add_argument("-s", "--source", help="Override the video source (file, camera index, or URL).")
    p_run.add_argument("--no-display", action="store_true", help="Run headless (no preview window).")
    p_run.add_argument("--loop", action="store_true", help="Loop the source forever.")
    p_run.set_defaults(func=cmd_run)

    p_info = sub.add_parser("info", help="Summarise the stored sightings.")
    _add_common(p_info)
    p_info.set_defaults(func=cmd_info)

    p_export = sub.add_parser("export", help="Export the log for mapping or analysis.")
    _add_common(p_export)
    p_export.add_argument("format", choices=["geojson", "csv", "html", "jsonl"])
    p_export.add_argument("-o", "--output", help="Output file path.")
    p_export.set_defaults(func=cmd_export)

    p_sync = sub.add_parser("sync", help="Upload unsynced sightings to the server.")
    _add_common(p_sync)
    p_sync.add_argument("--endpoint", help="Override the sync endpoint URL.")
    p_sync.set_defaults(func=cmd_sync)

    p_frames = sub.add_parser("extract-frames", help="Split a video into still frames.")
    _add_common(p_frames)
    p_frames.add_argument("video", help="Path to the input video.")
    p_frames.add_argument("-o", "--output", default="data/frames/extracted", help="Output directory.")
    p_frames.add_argument("--every", type=int, default=10, help="Keep one frame out of every N.")
    p_frames.add_argument("--limit", type=int, default=0, help="Stop after this many saved frames (0 = no limit).")
    p_frames.set_defaults(func=cmd_extract_frames)

    p_model = sub.add_parser("export-model", help="Convert weights for the Jetson (ONNX / TensorRT).")
    _add_common(p_model)
    p_model.add_argument("weights", help="Path to the .pt weights.")
    p_model.add_argument("--format", default="engine", choices=["onnx", "engine", "torchscript"], help="Export format. 'engine' is TensorRT.")
    p_model.add_argument("--imgsz", type=int, default=640)
    p_model.add_argument("--half", action="store_true", help="Use FP16 (recommended on the Nano).")
    p_model.set_defaults(func=cmd_export_model)

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    setup_logging(logging.DEBUG if getattr(args, "verbose", False) else logging.INFO)
    try:
        return args.func(args)
    except KeyboardInterrupt:
        print("\nInterrupted.", file=sys.stderr)
        return 130


if __name__ == "__main__":
    raise SystemExit(main())
