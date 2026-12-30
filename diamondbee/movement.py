"""How a detected target becomes walking.

Nothing here looks at the screen or presses keys. Positions are studs on the
ground, so camera movement caused by walking is already taken out. Swap or tune
these without touching the detectors.

Tuning, all under Gather, AI detection:
  confirm    how long a target must stay in view before it counts (Tracker)
  smoothing  how much a jittery box is averaged out (Follower)
  speed      share of the time the walk keys are held (pulse)
"""
import math

SAME = 5.0      # studs: closer than this and it is the same target as last time
FORGET = 0.25   # seconds a target may flicker out before its reaction delay restarts
PERIOD = 0.12   # seconds: one tap of the walk keys when the speed is below 100%


class Tracker:
    """Remembers how long each target has been in view."""

    def __init__(self):
        self.known = []     # [name, x, z, first seen, last seen]

    def clear(self):
        self.known = []

    def steady(self, seen, now, confirm):
        """The part of `seen` that has been in view for `confirm` seconds."""
        self.known = [k for k in self.known if now - k[4] <= FORGET]
        out, free = [], list(self.known)
        for item in seen:
            _, x, z, rule = item
            near = [k for k in free if k[0] == rule["name"]
                    and math.hypot(k[1] - x, k[2] - z) < SAME]
            if near:
                k = min(near, key=lambda k: math.hypot(k[1] - x, k[2] - z))
                free = [f for f in free if f is not k]
                k[1], k[2], k[4] = x, z, now
            else:
                k = [rule["name"], x, z, now, now]
                self.known.append(k)
            if now - k[3] >= confirm:
                out.append(item)
        return out


class Follower:
    """A moving average of where the target is."""

    def __init__(self, x, z, now):
        self.x, self.z, self.t = x, z, now

    def update(self, x, z, now, smoothing):
        """Move toward the new reading. `smoothing` is the averaging time in seconds."""
        share = 1.0
        if smoothing > 0:
            share = 1 - math.exp(-max(0.0, now - self.t) / smoothing)
        self.t = now
        self.x += (x - self.x) * share
        self.z += (z - self.z) * share
        return self.x, self.z


def pulse(now, percent):
    """(walk now?, seconds until that changes) for a speed from 1 to 100%."""
    if percent >= 100:
        return True, math.inf
    at, on = now % PERIOD, PERIOD * percent / 100
    # Never return zero: the caller waits this long.
    return (True, max(0.001, on - at)) if at < on else (False, max(0.001, PERIOD - at))
