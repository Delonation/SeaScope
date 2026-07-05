"""A tiny reference server that receives sightings from SeaScope.

This is here so you can test the sync path end to end without standing up real
infrastructure. It accepts the same POST that a production server would and
appends each sighting to a JSON Lines file, so you can watch data arrive.

It uses only the Python standard library, so there is nothing to install.

Run it:
    python scripts/mock_server.py --port 8000

Point SeaScope at it:
    seascope sync --endpoint http://127.0.0.1:8000/api/sightings

Or in config.yaml:
    sync:
      enabled: true
      endpoint: http://127.0.0.1:8000/api/sightings
"""

from __future__ import annotations

import argparse
import json
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

OUTPUT_FILE = Path("data/output/received_sightings.jsonl")


class Handler(BaseHTTPRequestHandler):
    def do_POST(self) -> None:  # noqa: N802 (name required by base class)
        length = int(self.headers.get("Content-Length", 0))
        body = self.rfile.read(length)
        try:
            sightings = json.loads(body)
        except json.JSONDecodeError:
            self.send_response(400)
            self.end_headers()
            self.wfile.write(b'{"error": "invalid json"}')
            return

        if not isinstance(sightings, list):
            sightings = [sightings]

        OUTPUT_FILE.parent.mkdir(parents=True, exist_ok=True)
        with OUTPUT_FILE.open("a", encoding="utf-8") as fh:
            for s in sightings:
                fh.write(json.dumps(s) + "\n")

        for s in sightings:
            print(
                f"received: {s.get('species')} "
                f"at {s.get('lat')}, {s.get('lon')} ({s.get('iso_time')})"
            )

        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(json.dumps({"accepted": len(sightings)}).encode())

    def log_message(self, *args) -> None:
        # Quiet the default per-request logging; we print our own lines above.
        pass


def main() -> None:
    parser = argparse.ArgumentParser(description="Mock SeaScope sync server.")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8000)
    args = parser.parse_args()

    server = HTTPServer((args.host, args.port), Handler)
    print(f"Listening on http://{args.host}:{args.port}/api/sightings")
    print(f"Writing received sightings to {OUTPUT_FILE}")
    print("Press Ctrl+C to stop.")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopped.")


if __name__ == "__main__":
    main()
