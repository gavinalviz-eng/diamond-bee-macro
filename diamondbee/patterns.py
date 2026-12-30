"""Gathering shapes, as points to walk through.

Points are (right, forward) from -1 to 1, scaled to the field's size. Every lap
ends back at the middle. The engine steers toward each point from wherever the
character is, so leaving the shape for a token does not break it.
"""
import json
import math
import os

# Patterns from Natro Macro's collection (GPL-3.0): see natro/CREDITS.md. They have a fixed
# number of lines, so "Lines or rings" does not change them.
with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "natro", "patterns.json"),
          encoding="utf-8") as _fh:
    NATRO = {n: [tuple(q) for q in p["points"]] for n, p in json.load(_fh).items()}

SEEKER = "Token Seeker"
STILL = "Stand Still"
AUTO = "Auto"
TOOLS = ["Any other", "Tide Popper", "Petal Wand", "Dark Scythe", "Gummyballer", "Porcelain Dipper"]
# My own pairing of shapes with how each tool collects: a starting point, not measured.
_AUTO = {"Tide Popper": "Tide Sweep", "Petal Wand": "Petal Bowl", "Dark Scythe": "Corner Weave",
         "Gummyballer": "Diamond Rings", "Porcelain Dipper": "Honey Rows"}


def resolve(name, tool, hive):
    """The shape that "Auto" stands for."""
    if name != AUTO:
        return name
    return _AUTO.get(tool) or ("Corner Weave" if hive == "Red" else "Tide Sweep")


def _rows(reps):
    """Side to side, moving up the field."""
    pts = []
    for i in range(reps + 1):
        z = -1 + 2 * i / reps
        pts += [(-1, z), (1, z)] if i % 2 == 0 else [(1, z), (-1, z)]
    return pts


def _lanes(reps):
    """Up and down, moving across the field."""
    return [(z, x) for x, z in _rows(reps)]


def _weave(reps):
    """Rows one way, lanes on the way back, so every tile is crossed twice."""
    return _rows(reps) + list(reversed(_lanes(reps)))


def _boxes(reps):
    pts = []
    for i in range(1, reps + 1):
        r = i / reps
        pts += [(-r, r), (r, r), (r, -r), (-r, -r), (-r, r)]
    return pts


def _diamonds(reps):
    pts = []
    for i in range(1, reps + 1):
        r = i / reps
        pts += [(0, r), (r, 0), (0, -r), (-r, 0), (0, r)]
    return pts


def _orbit(reps):
    pts = []
    for i in range(1, reps + 1):
        r = i / reps
        pts += [(r * math.sin(a * math.pi / 4), r * math.cos(a * math.pi / 4)) for a in range(9)]
    return pts


def _hourglass(reps):
    return [(1, 1), (-1, 1), (1, -1), (-1, -1), (0, 0)] * reps


def _trident(reps):
    """From the back edge up each of several prongs in turn."""
    pts, prongs = [], reps + 1
    for i in range(prongs):
        x = -1 + 2 * i / (prongs - 1)
        pts += [(x, -1), (x, 1), (x, -1)]
    return pts


def _petals(reps):
    pts = []
    for i in range(4 * reps):
        a = i * math.pi / (2 * reps)
        for turn in (-0.25, 0.25):
            pts.append((math.sin(a + turn), math.cos(a + turn)))
        pts.append((0, 0))
    return pts


def _tide_sweep(reps):
    """Wide sideways passes, up the field and back down, for tools that throw a wave ahead."""
    return _rows(reps) + list(reversed(_rows(reps)))


def _tide_shuttle(reps):
    """Side to side on the middle line, then one push forward and back."""
    return [(-1, 0), (1, 0)] * reps + [(0, 0), (0, 1), (0, -1)]


def _petal_bowl(reps):
    """Down one side, across the back, up the other, a step narrower each time."""
    pts = []
    for i in range(reps, 0, -1):
        r = i / reps
        pts += [(-r, 1), (-r, -r), (r, -r), (r, 1)]
    return pts


def _corner_weave(reps):
    """Both diagonals corner to corner, then rows."""
    return [(-1, -1), (1, 1), (1, -1), (-1, 1)] + _rows(reps)


SHAPES = {"Honey Rows": _rows, "Long Lanes": _lanes, "Cross Weave": _weave,
          "Box Rings": _boxes, "Diamond Rings": _diamonds, "Orbit": _orbit,
          "Hourglass": _hourglass, "Trident": _trident, "Petals": _petals,
          "Tide Sweep": _tide_sweep, "Tide Shuttle": _tide_shuttle, "Petal Bowl": _petal_bowl,
          "Corner Weave": _corner_weave}


def load_custom(folder):
    """data/patterns/name.json holds [[right, forward], ...] from -1 to 1."""
    found = {}
    if not os.path.isdir(folder):
        return found
    for name in sorted(os.listdir(folder)):
        if not name.endswith(".json"):
            continue
        try:
            with open(os.path.join(folder, name), encoding="utf-8") as fh:
                pts = [(float(x), float(z)) for x, z in json.load(fh)]
        except (OSError, ValueError, TypeError):
            continue
        if pts and all(abs(v) <= 1 for p in pts for v in p):
            found[name[:-5]] = pts
    return found


def names(custom=()):
    return [AUTO] + list(SHAPES) + list(NATRO) + [SEEKER, STILL] \
        + [n for n in custom if n not in SHAPES and n not in NATRO]


def points(name, width, length, reps, custom=None):
    """One lap, in studs from the middle of the field."""
    if name in (STILL, SEEKER):
        pts = []
    elif name in NATRO:
        pts = NATRO[name]
    elif custom and name in custom and name not in SHAPES:
        pts = custom[name]
    else:
        pts = SHAPES.get(name, _diamonds)(max(1, int(reps)))
    return [(x * width / 2, z * length / 2) for x, z in pts] + [(0.0, 0.0)]
