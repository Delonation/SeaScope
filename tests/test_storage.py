"""Tests for the offline sightings store. No hardware or model needed."""

import time

from seascope.storage import DetectionRecord, DetectionStore


def _record(species="Sea turtle", synced=False, ts=None):
    return DetectionRecord(
        species=species,
        confidence=0.91,
        lat=25.0343,
        lon=-77.3963,
        altitude=1.2,
        timestamp=ts or time.time(),
        source="test.mp4",
        synced=synced,
    )


def test_record_assigns_id(tmp_path):
    store = DetectionStore(tmp_path / "s.db")
    rec = store.record(_record())
    assert rec.id is not None
    assert store.stats()["total"] == 1
    store.close()


def test_unsynced_and_mark_synced(tmp_path):
    store = DetectionStore(tmp_path / "s.db")
    a = store.record(_record(ts=1.0))
    b = store.record(_record(ts=2.0))

    pending = store.unsynced()
    assert [r.id for r in pending] == [a.id, b.id]  # ordered by time

    store.mark_synced([a.id])
    still_pending = store.unsynced()
    assert [r.id for r in still_pending] == [b.id]
    assert store.stats()["pending_sync"] == 1
    store.close()


def test_stats_group_by_species(tmp_path):
    store = DetectionStore(tmp_path / "s.db")
    store.record(_record(species="Sea turtle"))
    store.record(_record(species="Sea turtle"))
    store.record(_record(species="Turtle"))
    by = store.stats()["by_species"]
    assert by["Sea turtle"] == 2
    assert by["Turtle"] == 1
    store.close()


def test_export_jsonl(tmp_path):
    store = DetectionStore(tmp_path / "s.db")
    store.record(_record())
    out = tmp_path / "out.jsonl"
    n = store.export_jsonl(out)
    assert n == 1
    lines = out.read_text().strip().splitlines()
    assert len(lines) == 1
    assert '"species": "Sea turtle"' in lines[0]
    store.close()


def test_persists_across_reopen(tmp_path):
    db = tmp_path / "s.db"
    store = DetectionStore(db)
    store.record(_record())
    store.close()

    reopened = DetectionStore(db)
    assert reopened.stats()["total"] == 1
    reopened.close()
