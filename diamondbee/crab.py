"""Staying alive against the Coconut Crab: where to walk next.

Nothing here looks at the screen or presses keys. Places are studs from the middle of the Coconut
Field, with the crab's wall ahead. Facts from bsswiki.org: the crab stays along the back wall. It
lines up with you and jabs 7 times, three times over, 40 damage a jab. Then it goes to the middle
and drops 8 coconuts, 150 each, the first one on you. Touching it does 180. Leaving the field gives
it all its health back. The 24 second rhythm is the one Natro Macro uses; it works without seeing it.

It never stands still, because both attacks are aimed at where you are. Many times a second it tries
81 short walks in its head and takes the one that comes out safest.
"""
import math

CYCLE, CLAWS = 24.0, 19.0           # seconds; the coconuts fill the rest
SIDE = 36.0                         # how far to each side it runs. The field reaches 60
EDGE = -34.0, 0.0                   # never further back than this, or nearer to the crab
LANE = {"claws": -12.0, "coconuts": -28.0}
RADIUS = 13.0                       # studs to keep from where a coconut lands
AHEAD, TICK = 1.2, 0.12             # seconds it thinks ahead, and in which steps
SWITCH = 3                          # after this many steps the walk may change direction
CROSS = 6.0                         # how much it dislikes being in line with the crab
DRIVE = 1.0                         # how much it wants to keep running
WAYS = [(0, 0)] + [(x, z) for x in (-1, 0, 1) for z in (-1, 0, 1) if x or z]


class Brain:
    def __init__(self, now):
        self.start, self.side = now, -1
        self.way = (0, 0)

    def phase(self, now):
        return "claws" if (now - self.start) % CYCLE < CLAWS else "coconuts"

    def _path(self, pos, a, b, speed):
        """Where walk a, then b, leads: a place for every TICK. At the end of a run it turns round."""
        (x, z), turn, path = pos, 1, []
        for i in range(round(AHEAD / TICK)):
            dx, dz = a if i < SWITCH else b
            far = speed * TICK / (math.sqrt(2) if dx and dz else 1)
            x, z = x + turn * dx * far, z + dz * far
            if abs(x) >= SIDE and x * dx * turn > 0:
                turn = -turn
            path.append((x, max(EDGE[0], min(EDGE[1], z))))
        return path

    def _cost(self, path, phase, spots, crab):
        """How bad a walk is."""
        bad, lane = 0.0, LANE[phase]
        for i, (x, z) in enumerate(path):
            soon = 1.0 - 0.5 * i / len(path)            # what comes first counts most
            for sx, sz in spots:
                near = RADIUS - math.hypot(x - sx, z - sz)
                if near > 0:
                    bad += soon * (30 + 6 * near)
            if phase == "claws" and crab is not None and abs(x - crab) < 9:
                bad += soon * CROSS
            bad += 0.08 * abs(z - lane)
        return bad

    def step(self, now, pos, speed, spots=(), crab=None):
        """The keys to hold now, as (sideways, forward)."""
        phase = self.phase(now)
        if abs(pos[0]) >= SIDE:
            self.side = -1 if pos[0] > 0 else 1
        best = None
        for a in WAYS:
            for b in WAYS:
                bad = self._cost(self._path(pos, a, b, speed), phase, spots, crab)
                run = SWITCH * a[0] + (round(AHEAD / TICK) - SWITCH) * b[0]
                bad -= DRIVE * speed * TICK * self.side * run / 3
                bad += 25 * (a == (0, 0)) + 10 * (b == (0, 0)) - (a == self.way)
                if (abs(pos[0]) >= SIDE and a[0] * pos[0] > 0) or (pos[1] <= EDGE[0] and a[1] < 0) \
                        or (pos[1] >= EDGE[1] and a[1] > 0):
                    bad += 500                          # leaving the field starts the fight again
                if best is None or bad < best[0]:
                    best = bad, a
        self.way = best[1]
        return self.way
