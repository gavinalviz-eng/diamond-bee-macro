"""Loads every path and plays it by distance, so it stays right when the speed changes.

Two kinds of path become the same thing, a list of steps:
  key routes    recorded under Settings, Routes: which keys went down and up, and when
  point paths   gathering shapes and data/patterns/*.json: points to walk through
A step with walk keys held lasts for a number of studs. Any other step, such as
standing still, lasts for a number of seconds.
"""
import math
from collections import namedtuple

from . import patterns

# ---- configuration ----
SOURCES = ("routes", "shapes", "custom")    # which kinds load_all() returns
FRAME = 0.01            # seconds between recalculations while walking
SPEED_WAIT = 5.0        # seconds a speed of zero is waited out before giving up
TEST_SIZE = (32.0, 32.0, 2)     # width, length and rings for a point path played by itself


def read_speed(cfg):
    """Studs per second, read again every frame. Change this to get it from elsewhere."""
    return cfg["settings"]["move_speed"]


# ---- the paths ----
MOVES = {"w": (0, 1), "s": (0, -1), "d": (1, 0), "a": (-1, 0)}
Step = namedtuple("Step", "events length by_distance")      # events happen before the length
Path = namedtuple("Path", "name kind steps loop")


def _moving(held):
    return any(sum(MOVES[k][i] for k in held if k in MOVES) for i in (0, 1))


def from_route(name, route):
    """A recorded walk. Its seconds become studs at the speed it was recorded at."""
    events, steps, held = route.get("events") or [], [], set()
    # A cannon flight takes the same time at any walk speed, so from the E that launches
    # to the last jump key (closing the glider) seconds are kept instead of studs.
    launch = [t for t, k, down in events if k == "e" and down]
    jumps = [t for t, k, down in events if k == "space"]
    flight = (launch[0], jumps[-1]) if name.endswith(("(Cannon)", "(Glider)")) \
        and launch and jumps and jumps[-1] > launch[0] else (0, 0)
    ends = [e[0] for e in events[1:]] + [route.get("seconds", 0)]
    if events and events[0][0] > 0:
        steps.append(Step((), events[0][0], False))
    for (at, key, down), end in zip(events, ends):
        (held.add if down else held.discard)(key)
        gap = max(0.0, end - at)
        walking = _moving(held) and not flight[0] <= at < flight[1]
        steps.append(Step(((key, bool(down)),), gap * route["speed"] if walking else gap, walking))
    return Path(name, "keys", steps, False)


def from_points(name, points, loop=True):
    """Points in studs, starting from (0, 0). Each leg is a diagonal, then a straight."""
    steps, held, at = [], set(), (0.0, 0.0)

    def leg(dx, dz):
        nonlocal held
        want = {k for k, on in (("d", dx > 0), ("a", dx < 0), ("w", dz > 0), ("s", dz < 0)) if on}
        events = tuple((k, False) for k in sorted(held - want)) + tuple(
            (k, True) for k in sorted(want - held))
        steps.append(Step(events, math.hypot(dx, dz), True))
        held = want

    for x, z in points:
        dx, dz = x - at[0], z - at[1]
        both = min(abs(dx), abs(dz))
        across, ahead = math.copysign(both, dx), math.copysign(both, dz)
        if both > 1e-6:
            leg(across, ahead)
        if abs(dx - across) > 1e-6 or abs(dz - ahead) > 1e-6:
            leg(dx - across if abs(dx) > both else 0, dz - ahead if abs(dz) > both else 0)
        at = (x, z)
    if held:
        steps.append(Step(tuple((k, False) for k in sorted(held)), 0.0, False))
    return Path(name, "points", steps, loop)


def load_all(routes, custom=None, sources=SOURCES):
    """({name: Path}, [names that had nothing in them])."""
    found, empty = {}, []

    def add(path):
        if any(s.length > 0 and s.by_distance for s in path.steps):
            found[path.name] = path
        else:
            empty.append(path.name)

    if "shapes" in sources:
        for name in [*patterns.SHAPES, *patterns.NATRO]:
            add(from_points(name, patterns.points(name, *TEST_SIZE)))
    if "custom" in sources:
        for name in custom or {}:
            if name not in patterns.SHAPES and name not in patterns.NATRO:
                add(from_points(name, patterns.points(name, *TEST_SIZE, custom)))
    if "routes" in sources:         # last, so a route wins over a shape of the same name
        for name, route in (routes or {}).items():
            if "map" not in route:      # built-in ones need the hive slot: see atlas.py
                add(from_route(name, route))
    return found, empty


class Walk:
    """Progress along one path. It presses nothing: it says which keys change."""

    def __init__(self, path, laps=1):
        """`laps` counts only for paths that loop. None means keep going."""
        self.steps = path.steps
        whole = sum(s.length for s in path.steps)
        self.laps = (laps if path.loop else 1) if whole > 0 else 0
        self.i, self.into, self.studs = 0, 0.0, 0.0
        self.done = not self.steps or self.laps == 0

    def begin(self):
        """Key changes to make before the first frame."""
        return [] if self.done else list(self.steps[0].events)

    def left(self, speed):
        """Seconds to the next key change, or infinity while the speed is not above zero."""
        step = self.steps[self.i]
        rest = step.length - self.into
        if not step.by_distance:
            return rest
        return rest / speed if speed > 0 else math.inf

    def back(self, studs):
        """Take back ground that was not really covered, within the current step."""
        if not self.done and self.steps[self.i].by_distance:
            self.into = max(0.0, self.into - studs)

    def advance(self, seconds, speed):
        """Move on by one frame. Returns the key changes that were passed, in order."""
        events = []
        while not self.done:
            need = self.left(speed)
            if seconds < need - 1e-9:
                if self.steps[self.i].by_distance:
                    self.into += max(0.0, speed) * seconds
                    self.studs += max(0.0, speed) * seconds
                else:
                    self.into += seconds
                break
            # Time left over carries into the next step, so errors do not add up.
            seconds = max(0.0, seconds - need)
            if self.steps[self.i].by_distance:
                self.studs += self.steps[self.i].length - self.into
            self.i, self.into = self.i + 1, 0.0
            if self.i == len(self.steps):
                if self.laps is not None:
                    self.laps -= 1
                if self.laps == 0:
                    self.done = True
                    break
                self.i = 0
            events += self.steps[self.i].events
        return events
