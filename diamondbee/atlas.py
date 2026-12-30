"""The built-in paths: what they are called, and turning one into steps to play.

The paths come from Natro Macro (GPL-3.0). See natro/CREDITS.md. A step is a list:
  ramp, cannon             walk to the ramp; find the cannon
  walk TILES KEYS          hold the keys for that far, then let go
  dist TILES               keep the keys that are down for that far
  down/up KEY, tap KEY N, sleep SECONDS
  jump [[TILES, KEYS]..]   jump, walk, and wait to land
  slotwalk A B KEYS        walk A * hive slot + B tiles
  slot {N: steps, else: steps}, bees N [N or more] [fewer], slower SPEED [slower] [faster]
  check N                  a place to look whether we are on the line
"""
import json
import os

from . import paths

HERE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "natro")
TILE = 4.0                      # studs
TAP, GAP = 0.02, 0.015          # seconds a tapped key is down, and up again
HOME, JOIN = " > Hive", "Join > Hive"
FLYING = (" (Cannon)", " (Glider)")
MOVES = paths.MOVES

with open(os.path.join(HERE, "paths.json"), encoding="utf-8") as _fh:
    PATHS = json.load(_fh)

# The Snowbear Summoner stands beside Spider Field, but nobody has published a path to it.
# So this one walks to the field, and guide.py then looks around its edge for the button.
SEEK = {"Snowbear Summoner": "Spider"}
for _name, _near in SEEK.items():
    for _tail in ("", " (Cannon)"):
        if _near + _tail in PATHS:
            PATHS[_name + _tail] = dict(PATHS[_near + _tail], end="prompt")

# Nobody has published a path to the Ticket Tent either. It stands behind the red cannon, so go there; tent.py looks around.
PATHS["Ticket Tent"] = {"from": "", "end": "spot", "steps": [["ramp"], ["cannon"]]}

# The same walk under the names used elsewhere in the macro.
ALIASES = {"Field Booster": "Mountain Booster", "Sticker Stacker": "Sticker Stack"}
# Which way the camera is turned in each field, in steps of 45 degrees. Below zero is left.
TURNS = {"Blue Flower": 2, "Strawberry": 2, "Bamboo": -2, "Pumpkin": 2, "Pine Tree": -2,
         "Rose": -4, "Mountain Top": -4, "Coconut": 2}


def _names():
    out = {n: n for n in PATHS}
    for new, old in ALIASES.items():
        for tail in ("", FLYING[0]):
            if old + tail in out:
                out[new + tail] = old + tail
    for n, p in PATHS.items():
        if p["end"] == "field" and not n.endswith(FLYING[0]):
            for tail in FLYING:         # some fields have one way there, whatever you choose
                out[n + tail] = n + FLYING[0] if n + FLYING[0] in PATHS else n
    out[JOIN] = JOIN
    return out


NAMES = _names()


HIVES = 9.2     # tiles from one hive to the next


def book(own):
    """Every route by name. A recording of yours replaces the built-in one."""
    return {**{n: {"map": to} for n, to in NAMES.items()}, **(own or {})}


def built_in(route):
    return bool(route) and "map" in route


def ends(name):
    """What is at the end: 'field', 'prompt' (an E button), 'hive', or 'spot'."""
    return PATHS[name]["end"] if name in PATHS else "spot"


class _Maker:
    def __init__(self, name, slot, bees, speed):
        self.name, self.slot, self.bees, self.speed = name, slot, bees, speed
        self.items, self.steps, self.events = [], [], []
        self.held, self.owed = set(), 0.0

    def _go(self, length, by_distance):
        if length > 0:
            self.steps.append(paths.Step(tuple(self.events), length, by_distance))
            self.events = []

    def _key(self, key, down):
        self.events.append((key, down))
        (self.held.add if down else self.held.discard)(key)

    def _sleep(self, seconds):
        # Taps take a moment here that they do not in Natro. Take it off the next wait,
        # because in a cannon flight a tenth of a second is several studs.
        cut = min(self.owed, seconds)
        self.owed -= cut
        self._go(seconds - cut, False)

    def _walk(self, tiles, keys):
        for k in keys:
            self._key(k, True)
        self._go(tiles * TILE, True)
        for k in keys:
            self._key(k, False)

    def _cut(self):
        """End the walk so far, so something else can happen."""
        if self.events:
            self.steps.append(paths.Step(tuple(self.events), 0.0, False))
        if self.steps:
            self.items.append(("walk", paths.Path(self.name, "map", self.steps, False)))
        self.steps, self.events = [], []

    def add(self, steps):
        for op, *a in steps:
            if op == "walk":
                self._walk(*a)
            elif op == "dist":
                self._go(a[0] * TILE, True)
            elif op == "sleep":
                self._sleep(a[0])
            elif op in ("down", "up"):
                self._key(a[0], op == "down")
            elif op == "tap":
                for _ in range(a[1]):
                    self._key(a[0], True)
                    self._go(TAP, False)
                    self._key(a[0], False)
                    self._go(GAP, False)
                    self.owed += TAP + GAP
            elif op == "jump":
                self._key("space", True)
                self._go(0.1, False)
                self._key("space", False)
                for tiles, keys in a[0]:
                    self._walk(tiles, keys)
                far = sum(t for t, _ in a[0]) * TILE
                self._go(max(0.0, 1.3 - far / max(1.0, self.speed)), False)
            elif op == "ramp":
                self._walk(5, "w")
                self._walk(HIVES * self.slot - 4, "d")
            elif op == "slotwalk":
                self._walk(a[0] * self.slot + a[1], a[2])
            elif op == "slot":
                self.add(a[0].get(str(self.slot), a[0]["else"]))
            elif op == "bees":
                self.add(a[1] if self.bees >= a[0] else a[2])
            elif op == "slower":
                self.add(a[1] if self.speed < a[0] else a[2])
            elif op == "cannon":
                self._cut()
                self.items.append(("cannon", None))
            elif op == "check":
                self._cut()
                self.items.append(("check", "%s#%d" % (self.name, a[0])))
            else:
                raise ValueError("Unknown step: " + op)
        return self


def build(name, slot, bees, speed):
    """What to do in order: ("walk", Path), ("cannon", None) or ("check", key)."""
    made = _Maker(name, slot, bees, speed).add(PATHS[name]["steps"])
    made._cut()
    return made.items


def by_cannon(name):
    """True when a path starts by walking to the cannon."""
    return [s[0] for s in PATHS[name]["steps"][:2]] == ["ramp", "cannon"]


def needs_cannon(name):
    """True when a built-in path fires you out of the cannon. Walking up to it, as for the Ticket Tent, does not count."""
    steps = PATHS.get(NAMES.get(name), {}).get("steps", [])
    return '"cannon"' in json.dumps(steps) and steps[-1] != ["cannon"]


def flies(name, route):
    """True when this route, built in or recorded, is one that uses the cannon."""
    return needs_cannon(route["map"]) if built_in(route) else name.endswith(FLYING)


def approach():
    """From the top of the ramp to where the cannon is close by on the right."""
    made = _Maker("the cannon", 1, 50, 28.0).add(
        [["down", "space"], ["down", "d"], ["sleep", 0.1], ["up", "space"], ["up", "d"],
         ["walk", 2, "d"], ["walk", 1.5, "wd"]])
    made._cut()
    return made.items[0][1]


# From where you appear after joining to each hive: (keys, tiles).
# From the middle of a field to its edges, in flowers: forward and sideways as the camera faces on arrival.
_HALF = {"Sunflower": (1250, 2000), "Dandelion": (2500, 1000), "Mushroom": (1250, 1750),
         "Blue Flower": (2750, 750), "Clover": (2000, 1500), "Spider": (2000, 2000),
         "Strawberry": (1500, 2000), "Bamboo": (3000, 1250), "Pineapple Patch": (1750, 3000),
         "Stump": (1500, 1500), "Cactus": (1500, 2500), "Pumpkin": (1500, 2500), "Pine Tree": (2500, 1750),
         "Rose": (2500, 1500), "Mountain Top": (2250, 1500), "Pepper Patch": (1500, 2250),
         "Coconut": (1500, 2250)}


def half(name):
    """(sideways, forward) in studs. The table is in milliseconds at 18 studs a second."""
    ahead, side = _HALF.get(name, (1500, 1500))
    return side * 0.018, ahead * 0.018

CLAIM = {1: [("d", 4), ("dw", 20)], 2: [("wd", 13), ("w", 6)], 3: [("w", 20), ("s", 4)],
         4: [("aw", 13), ("w", 6)], 5: [("a", 4), ("aw", 20)], 6: [("aw", 12), ("a", 13), ("aw", 10)]}


def claim_walk(slot):
    made = _Maker("hive %d" % slot, slot, 50, 28.0).add([["walk", n, k] for k, n in CLAIM[slot]])
    made._cut()
    return made.items[0][1]


# ---- picking up what a Beesmas machine drops: seconds to wait, then the walk ----
_ROW = [["walk", 6, "w"], ["walk", 1.25, "d"], ["walk", 6, "s"], ["walk", 1.25, "d"]]
_HOP = [["down", "space"], ["sleep", 0.5], ["up", "space"]]
LOOT = {
    "Stockings": (0.5, [["walk", 8, "w"], ["walk", 2.5, "s"], ["walk", 3, "d"], *_HOP, ["walk", 3, "d"], ["sleep", 0.6],
                        ["walk", 9, "a"], *_HOP, ["walk", 3, "a"], ["sleep", 0.6], ["walk", 6, "d"]]),
    "Honey Wreath": (4, [["walk", 1, "s"], ["walk", 4.5, "sa"], ["walk", 1, "a"], *_ROW * 3, ["walk", 6, "w"]]),
    "Beesmas Feast": (3, [["tap", ",", 1], ["walk", 3, "wd"], ["walk", 1, "d"],
                          *[["walk", 5, "s"], ["walk", 1.5, "a"], ["walk", 5, "w"], ["walk", 1.5, "a"]] * 2,
                          ["walk", 5, "s"]]),
    "Candles": (4, [["walk", 4, "w"], ["walk", 6, "d"], ["walk", 10, "a"]]),
    "Samovar": (5, [["walk", 4, "wd"], ["walk", 1, "d"],
                    *[["walk", 6, "s"], ["walk", 1.25, "a"], ["walk", 6, "w"], ["walk", 1.25, "a"]] * 3,
                    ["walk", 6, "s"]]),
    "Lid Art": (5, [["walk", 3, "wd"],
                    *[["walk", 4.5, "s"], ["walk", 1.25, "a"], ["walk", 4.5, "w"], ["walk", 1.25, "a"]] * 2,
                    ["walk", 4.5, "s"]])}


def plain_name(name):
    """The place a built-in path goes to, however it gets there."""
    for tail in FLYING:
        name = name[:-len(tail)] if name.endswith(tail) else name
    return name


def loot_walk(name, speed):
    """(seconds to wait, Path) for a machine that drops things, or None."""
    if name not in LOOT:
        return None
    made = _Maker("loot at " + name, 1, 50, speed).add(LOOT[name][1])
    made._cut()
    return LOOT[name][0], made.items[0][1]


# ---- the writing on the E button at the end ----
_WORDS = {"Wealth Clock": "clock wealth", "Ant Pass": "ant pass", "Honeystorm": "honeystorm storm summon",
          "Blender": "blender blend", "Wind Shrine": "shrine donat wind", "Honey Wreath": "wreath",
          "Lid Art": "lid art", "Sticker Stack": "sticker stack", "Stockings": "stocking"}


def words(name):
    """Any of these in the button's text means it is the right one."""
    for tail in FLYING:
        name = name[:-len(tail)] if name.endswith(tail) else name
    if name in _WORDS:
        return _WORDS[name].split()
    drop = {"dispenser", "booster", "bee", "bear", "memory", "match", "machine", "house"}
    return [w for w in name.lower().split() if w not in drop and len(w) > 2] \
        + (["memory", "match"] if "Memory" in name else []) + (["boost"] if "Booster" in name else [])
