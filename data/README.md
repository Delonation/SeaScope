# Data

How this folder is organized. The large files (videos, extracted frames, runtime output) are kept out of git, so this explains what belongs where.

```
data/
├── samples/    sample videos for testing and demos (not committed)
├── frames/     frames pulled out of videos for dataset building (not committed)
└── output/     created at runtime (not committed)
    ├── sightings.db        the SQLite database, the source of truth
    ├── snapshots/          an annotated image per sighting
    ├── sightings.geojson   exported map data
    ├── sightings.csv       exported table
    └── sightings_map.html  standalone map page
```

## samples

Put test videos here. A clip with a sea turtle in it is enough to see the whole pipeline work. The config points at `data/samples/st2.mp4` by default.

## frames

Output of `seascope extract-frames`. This is the start of building your own training set. See [docs/TRAINING.md](../docs/TRAINING.md).

## output

Everything the pipeline produces at runtime. It is created automatically the first time you run, and it is safe to delete: the database is the only thing you cannot regenerate, and the exports are all derived from it. Back up `sightings.db` and you have backed up everything that matters.
