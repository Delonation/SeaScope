# Models

This folder holds the YOLO detector weights. They are not committed to git because they are large, so you download them once.

## What goes here

| File | Size | Notes |
| --- | --- | --- |
| `yolov8n-oiv7.pt` | ~7 MB | Nano model, Open Images classes. Fastest, least accurate. Good for the Jetson when speed matters. |
| `yolov8s-oiv7.pt` | ~22 MB | Small model. The default. A good balance on the Nano. |
| `yolov8l-oiv7.pt` | ~85 MB | Large model. Most accurate, too slow for the Nano. Use it on a desktop. |
| `yolov8n.pt` | ~6 MB | Standard COCO nano model. Handy for the boat/vehicle classes, not turtles. |

The `-oiv7` models are trained on Open Images v7, which is what gives you the `Turtle` and `Sea turtle` classes. The plain COCO models do not know turtles.

## Getting them

Ultralytics downloads these automatically the first time you reference them, or you can fetch them yourself:

```bash
# from the ultralytics releases
yolo settings                       # shows where ultralytics caches models
python -c "from ultralytics import YOLO; YOLO('yolov8s-oiv7.pt')"
```

Then move the file into this folder, or point `detector.weights` in the config at wherever it landed.

## Exported models

After you convert a model for the Jetson, the `.engine` (TensorRT) or `.onnx` file also lives here. Those are device specific, so an engine built on one Nano will not necessarily run on a different one. Rebuild it per device.
