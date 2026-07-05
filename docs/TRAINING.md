# Training on your own species

The pretrained Open Images weights already know a `Turtle` and a `Sea turtle` class, which is enough to get going. You will want to train your own model when one of these is true:

- You care about a species the model does not know (a specific kind of ray, a local fish, a particular seabird).
- The pretrained turtle detector misses too much on your footage, because your camera angle, water color, or lighting is different from what the model saw in training.

Fine-tuning on a few hundred of your own labeled frames usually fixes both.

## The shape of the job

1. Collect video from the same camera and setting you will deploy in. The closer the training data is to the real thing, the better.
2. Turn the video into frames.
3. Label the animals in those frames with bounding boxes.
4. Train a YOLOv8 model on the labels.
5. Point SeaScope at the new weights.

## Step 1: extract frames

SeaScope has this built in:

```bash
seascope extract-frames data/samples/st3.mp4 -o data/frames/turtle --every 10
```

`--every 10` keeps one frame in ten, which from a 30 fps clip is about three frames a second. That is usually enough variety without a pile of near-identical images. Use `--limit` to cap the total if a clip is long.

Aim for a few hundred frames that actually contain the animal, across different distances, angles, and lighting. A thousand good frames beats ten thousand repetitive ones.

## Step 2: label them

You need a labeling tool that exports YOLO format (one `.txt` per image, each line `class x_center y_center width height`, all normalized 0 to 1).

- [labelImg](https://github.com/HumanSignal/labelImg) is a simple desktop tool. Set the format to YOLO and draw boxes.
- [Roboflow](https://roboflow.com) is a web tool that also handles the train/val split and augmentation for you.
- [CVAT](https://www.cvat.ai) is heavier but good for a team.

Be consistent. If you label tight boxes on some frames and loose boxes on others, the model learns your inconsistency.

## Step 3: arrange the dataset

YOLOv8 expects this layout:

```
dataset/
├── images/
│   ├── train/
│   └── val/
├── labels/
│   ├── train/
│   └── val/
└── data.yaml
```

Put roughly 80 percent of your images in train and 20 percent in val. The `data.yaml` names your classes:

```yaml
path: ./dataset
train: images/train
val: images/val
names:
  0: sea_turtle
```

## Step 4: train

Start from a pretrained model so you are fine-tuning, not training from scratch. That needs far less data:

```bash
yolo detect train model=yolov8s.pt data=dataset/data.yaml epochs=100 imgsz=640
```

On a laptop GPU this takes a while. On CPU it takes a long while, so use a machine with a GPU or a cloud instance if you can. The Nano is for running the model, not training it.

When it finishes, your weights are in `runs/detect/train/weights/best.pt`.

## Step 5: use the new model

Copy the weights into the project and point the config at them:

```bash
cp runs/detect/train/weights/best.pt models/my_turtle.pt
```

```yaml
detector:
  weights: models/my_turtle.pt
  target_species:
    - turtle        # matches your "sea_turtle" class name
```

Then convert it to TensorRT for the Jetson the same way as any other model:

```bash
seascope export-model models/my_turtle.pt --format engine --half
```

## Tips that save time

- Label the hard cases on purpose: partly hidden animals, ones far from the camera, ones in murky water. Those are what the pretrained model gets wrong, so those are what teach it the most.
- If the model over-fires on something that is not your species, add frames of that thing with no label (a negative example) so it learns what to ignore.
- Retrain when the season or the water changes noticeably. A model tuned on clear summer water will struggle in green winter water.
