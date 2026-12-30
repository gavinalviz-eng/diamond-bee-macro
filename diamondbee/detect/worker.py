"""The detection loop, in its own process so a slow model cannot hold up the window
or the walking. It only looks: it never presses anything.

Messages in:   ("options", dict)   ("view", until)   ("save", folder)   ("stop",)
Messages out:  ("ready", labels, device)   ("look", dict)   ("picture", bmp bytes, dict)
               ("saved", path or None)   ("error", text)
"""
import os
import time

from .. import win
from .detectors import DetectorError, YoloDetector

# A change to any of these needs a new detector. The rest apply to the next look.
REBUILD = ("model", "model_dir", "device")
PICTURE_GAP = 1 / 12        # seconds between preview pictures


def fit(w, h, size):
    """The largest w x h of the same shape inside a square, never enlarged."""
    scale = min(1, size / max(w, h))
    return max(2, int(w * scale)), max(2, int(h * scale))


def save_example(folder, frame, found):
    """A picture and its boxes in YOLO's training format."""
    images, labels = os.path.join(folder, "images"), os.path.join(folder, "labels")
    os.makedirs(images, exist_ok=True)
    os.makedirs(labels, exist_ok=True)
    listing = os.path.join(folder, "classes.txt")
    names = []
    if os.path.exists(listing):
        with open(listing, encoding="utf-8") as fh:
            names = [line.strip() for line in fh if line.strip()]
    rows = []
    for d in found:
        if d.label not in names:
            names.append(d.label)
        rows.append("%d %.6f %.6f %.6f %.6f" % (names.index(d.label), d.x, d.y, d.w, d.h))
    stem = time.strftime("%Y%m%d-%H%M%S-") + "%03d" % (time.time() * 1000 % 1000)
    path = os.path.join(images, stem + ".png")
    with open(path, "wb") as fh:
        fh.write(frame.png())
    with open(os.path.join(labels, stem + ".txt"), "w", encoding="utf-8") as fh:
        fh.write("\n".join(rows))
    with open(listing, "w", encoding="utf-8") as fh:
        fh.write("\n".join(names))
    return path


def run(pipe, opts, exe):
    try:
        win.setup()
        _loop(pipe, opts, win.GameIO(exe))
    except (EOFError, BrokenPipeError, ConnectionError):
        pass                    # the app closed
    except DetectorError as err:
        _tell(pipe, str(err))
    except Exception as err:    # reported, so the app can carry on without detection
        _tell(pipe, "Detection stopped: %s" % (str(err)[:200] or type(err).__name__))


def _tell(pipe, text):
    try:
        pipe.send(("error", text))
    except (OSError, ValueError):
        pass


def _loop(pipe, opts, io):
    detector = YoloDetector(opts)
    pipe.send(("ready", detector.labels, getattr(detector, "on", "")))
    times, view_until, last_picture, due = [], 0, 0, time.perf_counter()
    while True:
        save_to = None
        while pipe.poll():
            message = pipe.recv()
            if message[0] == "stop":
                return
            if message[0] == "view":
                view_until = message[1]
            elif message[0] == "save":
                save_to = message[1]
            elif message[0] == "options":
                old, opts = opts, message[1]
                if any(old[k] != opts[k] for k in REBUILD):
                    detector = YoloDetector(opts)
                    pipe.send(("ready", detector.labels, getattr(detector, "on", "")))

        # Wait for the next slot, so the rate is steady whatever each look costs.
        now = time.perf_counter()
        due = max(due + 1 / opts["fps"], now - 0.001)
        if due > now:
            time.sleep(due - now)

        taken = time.perf_counter()
        rect = io.rect()
        frame = win.capture(*rect, *fit(rect[2], rect[3], detector.size)) if rect else None
        if not frame:
            times.clear()
            pipe.send(("look", {"t": taken, "game": False, "found": [], "fps": 0, "ms": 0}))
            if save_to:
                pipe.send(("saved", None))
            time.sleep(0.25)
            due = time.perf_counter()
            continue
        found = detector.find(frame, opts["confidence"], opts["overlap"])
        end = time.perf_counter()
        times = [t for t in times if end - t < 1.0] + [end]
        look = {"t": taken, "game": True, "front": io.ready(), "w": frame.w, "h": frame.h,
                "found": [tuple(d) for d in found], "ms": (end - taken) * 1000,
                "fps": (len(times) - 1) / (end - times[0]) if len(times) > 1 else 0}
        pipe.send(("look", look))
        if save_to:
            try:
                pipe.send(("saved", save_example(save_to, frame, found)))
            except OSError:
                pipe.send(("saved", None))
        if end < view_until and end - last_picture >= PICTURE_GAP:
            last_picture = end
            pipe.send(("picture", frame.bmp(), look))
