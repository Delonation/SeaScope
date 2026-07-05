"""Turn the sightings log into map-ready formats.

"Now we know where they exist" is the payoff of the whole project. This module
takes the stored sightings and writes them out as:

  GeoJSON  the universal format for points on a map. Drop it into QGIS,
           geojson.io, Leaflet, Mapbox, or ArcGIS and every sighting shows up.
  CSV      for spreadsheets and quick analysis.
  HTML     a single self-contained page that plots the points on a Leaflet map.

GeoJSON and CSV are fully offline. The HTML map needs internet the first time it
is opened because it pulls the Leaflet library and map tiles from the web.
"""

from __future__ import annotations

import csv
import json
from pathlib import Path

from .storage import DetectionRecord


def build_geojson(records: list[DetectionRecord]) -> dict:
    """Build a GeoJSON FeatureCollection. Sightings without coords are skipped."""
    features = []
    for rec in records:
        if rec.lat is None or rec.lon is None:
            continue
        # GeoJSON is always [longitude, latitude]. Getting this backwards is the
        # single most common mistake with geospatial data, so it is worth a note.
        features.append(
            {
                "type": "Feature",
                "geometry": {"type": "Point", "coordinates": [rec.lon, rec.lat]},
                "properties": rec.to_payload(),
            }
        )
    return {"type": "FeatureCollection", "features": features}


def write_geojson(records: list[DetectionRecord], path: str | Path) -> int:
    fc = build_geojson(records)
    out = Path(path)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(fc, indent=2), encoding="utf-8")
    return len(fc["features"])


def write_csv(records: list[DetectionRecord], path: str | Path) -> int:
    out = Path(path)
    out.parent.mkdir(parents=True, exist_ok=True)
    fields = [
        "id",
        "iso_time",
        "species",
        "confidence",
        "lat",
        "lon",
        "altitude",
        "source",
        "snapshot_path",
    ]
    with out.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=fields)
        writer.writeheader()
        for rec in records:
            payload = rec.to_payload()
            writer.writerow({k: payload.get(k) for k in fields})
    return len(records)


_HTML_TEMPLATE = """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=device-width, initial-scale=1" />
<title>SeaScope Sightings Map</title>
<link rel="stylesheet" href="https://unpkg.com/leaflet@1.9.4/dist/leaflet.css" />
<script src="https://unpkg.com/leaflet@1.9.4/dist/leaflet.js"></script>
<style>
  html, body {{ margin: 0; height: 100%; font-family: system-ui, sans-serif; }}
  #map {{ height: 100%; }}
  .legend {{ background: #fff; padding: 8px 10px; border-radius: 6px;
             box-shadow: 0 1px 4px rgba(0,0,0,.3); font-size: 13px; }}
</style>
</head>
<body>
<div id="map"></div>
<script>
  const data = __GEOJSON__;
  const map = L.map('map');
  L.tileLayer('https://tile.openstreetmap.org/{{z}}/{{x}}/{{y}}.png', {{
    maxZoom: 19,
    attribution: '&copy; OpenStreetMap contributors'
  }}).addTo(map);

  const layer = L.geoJSON(data, {{
    pointToLayer: (feature, latlng) => L.circleMarker(latlng, {{
      radius: 7, color: '#0b6e4f', weight: 2, fillColor: '#2ec4b6', fillOpacity: 0.8
    }}),
    onEachFeature: (feature, lyr) => {{
      const p = feature.properties;
      lyr.bindPopup(
        `<b>${{p.species}}</b><br>` +
        `confidence: ${{(p.confidence * 100).toFixed(1)}}%<br>` +
        `${{p.iso_time}}<br>` +
        `${{p.lat.toFixed(5)}}, ${{p.lon.toFixed(5)}}`
      );
    }}
  }}).addTo(map);

  if (data.features.length > 0) {{
    map.fitBounds(layer.getBounds().pad(0.2));
  }} else {{
    map.setView([25.0343, -77.3963], 6);
  }}

  const legend = L.control({{ position: 'bottomright' }});
  legend.onAdd = () => {{
    const div = L.DomUtil.create('div', 'legend');
    div.innerHTML = `<b>SeaScope</b><br>${{data.features.length}} sightings`;
    return div;
  }};
  legend.addTo(map);
</script>
</body>
</html>
"""


def write_html_map(records: list[DetectionRecord], path: str | Path) -> int:
    """Write a standalone Leaflet map. Needs internet to load tiles + library."""
    fc = build_geojson(records)
    html = _HTML_TEMPLATE.replace("__GEOJSON__", json.dumps(fc))
    out = Path(path)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(html, encoding="utf-8")
    return len(fc["features"])
