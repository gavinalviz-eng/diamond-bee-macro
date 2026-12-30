"""Train a YOLO model on data/training and put it in data/models. Started by "Train YOLO.bat".

Only pictures with a label file count. An empty label file means that nothing is in the picture.
"""
import os
import random
import shutil
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
FOLDER = os.path.join(HERE, "data", "training")
FEWEST = 1000          # what the user asked for: 1,000 to 2,000 pictures


def boxes(path, names):
    """The boxes of one label file. Raises ValueError with what is wrong."""
    out = []
    with open(path, encoding="utf-8") as fh:
        for n, line in enumerate(fh, 1):
            if not line.strip():
                continue
            try:
                kind, *place = line.split()
                kind, place = int(kind), [float(v) for v in place]
            except ValueError:
                raise ValueError("%s, line %d is not a box" % (os.path.basename(path), n)) from None
            if not 0 <= kind < names or len(place) != 4 or not all(0 <= v <= 1 for v in place):
                raise ValueError("%s, line %d is outside the picture or has an unknown name" % (os.path.basename(path), n))
            out.append(kind)
    return out


def prepare(folder):
    """Write the lists that YOLO needs. Returns (data.yaml, pictures, {name: boxes})."""
    with open(os.path.join(folder, "classes.txt"), encoding="utf-8") as fh:
        names = [line.strip() for line in fh if line.strip()]
    images, labels = os.path.join(folder, "images"), os.path.join(folder, "labels")
    ready, seen = [], dict.fromkeys(names, 0)
    for name in sorted(os.listdir(images)):
        label = os.path.join(labels, os.path.splitext(name)[0] + ".txt")
        if name.lower().endswith(".png") and os.path.isfile(label):
            for kind in boxes(label, len(names)):
                seen[names[kind]] += 1
            ready.append(os.path.join(images, name))
    # Pictures taken one after another look alike, so whole stretches of 10 are held back to test on.
    parts = [ready[i:i + 10] for i in range(0, len(ready), 10)]
    random.Random(1).shuffle(parts)
    held = max(1, len(parts) // 5)
    for part, chosen in (("val", parts[:held]), ("train", parts[held:])):
        with open(os.path.join(folder, part + ".txt"), "w", encoding="utf-8") as fh:
            fh.write("\n".join(p.replace("\\", "/") for group in chosen for p in group))
    data = os.path.join(folder, "data.yaml")
    with open(data, "w", encoding="utf-8") as fh:
        fh.write("path: '%s'\ntrain: train.txt\nval: val.txt\nnames:\n" % folder.replace("\\", "/").replace("'", "''"))
        fh.writelines("  %d: '%s'\n" % (i, n.replace("'", "''")) for i, n in enumerate(names))
    return data, len(ready), seen


def main():
    try:
        data, pictures, seen = prepare(FOLDER)
    except (OSError, ValueError) as err:
        sys.exit("Not ready to train: %s" % err)
    print("%d pictures with labels." % pictures)
    for name, count in seen.items():
        print("%6d  %s%s" % (count, name, "   (few: it may not learn this one)" if count < 30 else ""))
    if pictures < FEWEST:
        sys.exit("At least %d labelled pictures are needed. Up to 2,000 is better." % FEWEST)
    from ultralytics import YOLO
    model = YOLO("yolo11n.pt")
    # No mirroring or colour changes: a token is told apart by its colour and its picture.
    model.train(data=data, epochs=150, patience=30, imgsz=960, batch=8, project=os.path.join(FOLDER, "runs"),
                fliplr=0.0, hsv_h=0.005, hsv_s=0.3)
    made = YOLO(str(model.trainer.best)).export(format="onnx", imgsz=960)
    models = os.path.join(HERE, "data", "models")
    os.makedirs(models, exist_ok=True)
    n = 1
    while os.path.exists(os.path.join(models, "bee-%d.onnx" % n)):
        n += 1
    shutil.copy(made, os.path.join(models, "bee-%d.onnx" % n))
    print("\nDone: bee-%d.onnx. Choose it in Diamond Bee under Gather, AI detection." % n)


if __name__ == "__main__":
    main()
