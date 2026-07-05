"""Tests for the GeoJSON / CSV export. Pure functions, no hardware needed."""

import json

from seascope.geo import build_geojson, write_csv, write_geojson
from seascope.storage import DetectionRecord


def _rec(lat=25.0, lon=-77.0, species="Sea turtle"):
    return DetectionRecord(
        species=species,
        confidence=0.8,
        lat=lat,
        lon=lon,
        altitude=None,
        timestamp=1_700_000_000.0,
        source="test.mp4",
        id=1,
    )


def test_geojson_uses_lon_lat_order():
    fc = build_geojson([_rec(lat=25.0, lon=-77.0)])
    assert fc["type"] == "FeatureCollection"
    coords = fc["features"][0]["geometry"]["coordinates"]
    # GeoJSON is [longitude, latitude]. This test guards the most common bug.
    assert coords == [-77.0, 25.0]


def test_geojson_skips_records_without_location():
    with_loc = _rec()
    without = _rec()
    without.lat = None
    without.lon = None
    fc = build_geojson([with_loc, without])
    assert len(fc["features"]) == 1


def test_write_geojson_is_valid_json(tmp_path):
    out = tmp_path / "s.geojson"
    n = write_geojson([_rec()], out)
    assert n == 1
    parsed = json.loads(out.read_text())
    assert parsed["features"][0]["properties"]["species"] == "Sea turtle"


def test_write_csv_has_header_and_row(tmp_path):
    out = tmp_path / "s.csv"
    write_csv([_rec()], out)
    lines = out.read_text().strip().splitlines()
    assert lines[0].startswith("id,iso_time,species")
    assert "Sea turtle" in lines[1]
