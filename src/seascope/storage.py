"""Local, offline-first storage for sightings.

A field device spends most of its life without a network, so the log has to live
on the device and survive reboots. SQLite is perfect for that: one file, no
server, transactional, and already on every Jetson image.

Every sighting is one row. A `synced` flag records whether it has made it to the
server yet, which is all the sync layer needs to know what to send.
"""

from __future__ import annotations

import json
import sqlite3
import time
from dataclasses import dataclass, asdict
from pathlib import Path


@dataclass
class DetectionRecord:
    species: str
    confidence: float
    lat: float | None
    lon: float | None
    altitude: float | None
    # Unix timestamp of the sighting.
    timestamp: float
    # Where the frame came from (file name, camera index, or stream URL).
    source: str
    # Path to the saved snapshot image, if one was written.
    snapshot_path: str | None = None
    # Filled in by the database.
    id: int | None = None
    synced: bool = False

    def to_payload(self) -> dict:
        """The shape we send to a server and write into GeoJSON properties."""
        return {
            "id": self.id,
            "species": self.species,
            "confidence": round(self.confidence, 4),
            "lat": self.lat,
            "lon": self.lon,
            "altitude": self.altitude,
            "timestamp": self.timestamp,
            "iso_time": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(self.timestamp)),
            "source": self.source,
            "snapshot_path": self.snapshot_path,
        }


_SCHEMA = """
CREATE TABLE IF NOT EXISTS sightings (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    species       TEXT    NOT NULL,
    confidence    REAL    NOT NULL,
    lat           REAL,
    lon           REAL,
    altitude      REAL,
    timestamp     REAL    NOT NULL,
    source        TEXT    NOT NULL,
    snapshot_path TEXT,
    synced        INTEGER NOT NULL DEFAULT 0
);
CREATE INDEX IF NOT EXISTS idx_sightings_synced ON sightings(synced);
CREATE INDEX IF NOT EXISTS idx_sightings_time   ON sightings(timestamp);
"""


class DetectionStore:
    """A thin, thread-safe wrapper around a SQLite sightings table."""

    def __init__(self, database: str | Path):
        self.path = Path(database)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        # check_same_thread=False because the sync loop and the detection loop
        # may both touch the store; every method takes the connection lock.
        self._conn = sqlite3.connect(str(self.path), check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        self._conn.executescript(_SCHEMA)
        self._conn.commit()

    def record(self, rec: DetectionRecord) -> DetectionRecord:
        """Insert a sighting and return it with its new id filled in."""
        cur = self._conn.execute(
            """
            INSERT INTO sightings
                (species, confidence, lat, lon, altitude, timestamp, source, snapshot_path, synced)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                rec.species,
                rec.confidence,
                rec.lat,
                rec.lon,
                rec.altitude,
                rec.timestamp,
                rec.source,
                rec.snapshot_path,
                int(rec.synced),
            ),
        )
        self._conn.commit()
        rec.id = cur.lastrowid
        return rec

    def unsynced(self, limit: int | None = None) -> list[DetectionRecord]:
        sql = "SELECT * FROM sightings WHERE synced = 0 ORDER BY timestamp ASC"
        params: tuple = ()
        if limit is not None:
            sql += " LIMIT ?"
            params = (limit,)
        rows = self._conn.execute(sql, params).fetchall()
        return [_row_to_record(r) for r in rows]

    def mark_synced(self, ids: list[int]) -> None:
        if not ids:
            return
        placeholders = ",".join("?" for _ in ids)
        self._conn.execute(
            f"UPDATE sightings SET synced = 1 WHERE id IN ({placeholders})", ids
        )
        self._conn.commit()

    def all(self) -> list[DetectionRecord]:
        rows = self._conn.execute(
            "SELECT * FROM sightings ORDER BY timestamp ASC"
        ).fetchall()
        return [_row_to_record(r) for r in rows]

    def stats(self) -> dict:
        """A quick summary, handy for the `seascope info` command."""
        total = self._conn.execute("SELECT COUNT(*) FROM sightings").fetchone()[0]
        pending = self._conn.execute(
            "SELECT COUNT(*) FROM sightings WHERE synced = 0"
        ).fetchone()[0]
        by_species = {
            row["species"]: row["n"]
            for row in self._conn.execute(
                "SELECT species, COUNT(*) AS n FROM sightings GROUP BY species ORDER BY n DESC"
            ).fetchall()
        }
        return {"total": total, "pending_sync": pending, "by_species": by_species}

    def export_jsonl(self, path: str | Path) -> int:
        """Write every sighting as one JSON object per line. Returns the count."""
        records = self.all()
        out = Path(path)
        out.parent.mkdir(parents=True, exist_ok=True)
        with out.open("w", encoding="utf-8") as fh:
            for rec in records:
                fh.write(json.dumps(rec.to_payload()) + "\n")
        return len(records)

    def close(self) -> None:
        self._conn.close()

    def __enter__(self) -> "DetectionStore":
        return self

    def __exit__(self, *exc) -> None:
        self.close()


def _row_to_record(row: sqlite3.Row) -> DetectionRecord:
    return DetectionRecord(
        id=row["id"],
        species=row["species"],
        confidence=row["confidence"],
        lat=row["lat"],
        lon=row["lon"],
        altitude=row["altitude"],
        timestamp=row["timestamp"],
        source=row["source"],
        snapshot_path=row["snapshot_path"],
        synced=bool(row["synced"]),
    )
