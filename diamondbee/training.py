"""Collecting pictures of the game to train a YOLO model from. It only looks: it never presses anything.

data/training/images   the pictures          data/training/labels   one text file of boxes for each
data/training/classes.txt   the names the box numbers stand for
"""
import os
import threading
import time

from . import tokens, win

NAMES = [n for n in tokens.EVERY if any(n in main for main in tokens.MAIN.values())] + ["Falling coconut", "Coconut crab"]
WIDE = 1280             # pixels across, at most
GAP = 1.5               # seconds between pictures
FULL = 3000             # pictures in the folder
NEW = 2.0               # average change (0-255) that makes a picture worth keeping


def prepare(folder):
    """Make the folders and the list of names. An existing list keeps its order, because boxes count on it."""
    for part in ("images", "labels"):
        os.makedirs(os.path.join(folder, part), exist_ok=True)
    listing = os.path.join(folder, "classes.txt")
    have = []
    if os.path.exists(listing):
        with open(listing, encoding="utf-8") as fh:
            have = [line.strip() for line in fh if line.strip()]
    if set(NAMES) - set(have):              # new names go at the end
        with open(listing, "w", encoding="utf-8") as fh:
            fh.write("\n".join(have + [n for n in NAMES if n not in have]) + "\n")


def save(folder, frame):
    """Keep one picture. It has no boxes yet, so it gets no label file: an empty one would mean "nothing here"."""
    prepare(folder)
    stem = time.strftime("%Y%m%d-%H%M%S-") + "%03d" % (time.time() * 1000 % 1000)
    path = os.path.join(folder, "images", stem + ".png")
    with open(path, "wb") as fh:
        fh.write(frame.png())
    return path


def count(folder):
    """(pictures, of which have a label file)"""
    def stems(part, end):
        try:
            return {n[:-4] for n in os.listdir(os.path.join(folder, part)) if n.endswith(end)}
        except OSError:
            return set()
    images = stems("images", ".png")
    return len(images), len(images & stems("labels", ".txt"))


class Recording:
    """Saves a picture every moment on its own thread, until it is stopped or has enough."""

    def __init__(self, io, folder, log):
        self.io, self.folder, self.log = io, folder, log
        self.saved, self.on = 0, True
        self._stop = threading.Event()
        self.thread = threading.Thread(target=self._run, daemon=True)
        self.thread.start()

    def stop(self):
        self._stop.set()
        self.thread.join(3)

    def _run(self):
        last, room = None, FULL - count(self.folder)[0]
        try:
            while self.saved < room and not self._stop.wait(GAP):
                # Only while Roblox is in front, so no other window is ever in a picture.
                small = self.io.frame(64) if self.io.ready() else None
                if not small or last is not None and len(last) == len(small.data) and \
                        sum(abs(a - b) for a, b in zip(small.data[1::4], last[1::4])) < NEW * len(last) / 4:
                    continue
                frame = self.io.frame(WIDE)
                if frame and self.io.ready():
                    save(self.folder, frame)
                    last, self.saved = small.data, self.saved + 1
        except OSError as err:
            self.log("Recording stopped: %s" % err)
        finally:
            self.on = False
            self.log("Recording ended. %d pictures saved in data/training." % self.saved)
