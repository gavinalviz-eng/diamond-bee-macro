"""A Coconut Crab to practise on. What the wiki does not say is a guess, and is varied between fights:
how long each warning lasts, how wide a claw is, and when its rhythm begins. Red circles are 19 studs
from the middle to the edge, measured in pictures of real fights."""
import math
import random

from diamondbee import arena

HALF = (60, 42)         # the field, in studs: 30 by 21 flowers


class Crab:
    """Hooks into a FakeGame, whose field is centred on (0, 100)."""

    def __init__(self, game, seed=0, shift=0.0, lasts=600.0):
        r = self.rnd = random.Random(seed)
        self.g, self.t0, self.lasts = game, None, lasts
        self.jab, self.lead = r.uniform(0.12, 0.25), r.uniform(0.7, 1.4)
        self.claw, self.wide = r.uniform(4, 7), r.uniform(18, 20)
        self.shift, self.x, self.left, self.falls = shift, 0.0, 0, []
        self.hits, self.log, self.escaped, self.last = 0, [], 0, game.t
        self.done, self.touch = set(), 0.0
        game.hooks.append(self.tick)

    def tick(self, g):
        dt, self.last = g.t - self.last, g.t
        px, pz = g.x, g.z - 100
        if self.t0 is None:
            if abs(px) < HALF[0] and abs(pz) < HALF[1]:
                self.t0 = g.t
            return
        if abs(px) > HALF[0] or abs(pz) > HALF[1]:
            self.escaped += dt
        run = g.t - self.t0 + self.shift
        cycle, at = divmod(run, 24.0)
        if at < 19:                                 # three rounds: line up, seven jabs, a pause
            turn, now = divmod(at, 19 / 3)
            if now < 1.5:
                self.x += max(-45 * dt, min(45 * dt, px - self.x))
            elif now < 1.5 + 7 * self.jab:
                key = cycle, turn, int((now - 1.5) / self.jab)
                if key not in self.done:
                    self.done.add(key)
                    if abs(px - self.x) < self.claw:
                        self.hurt(40, "claw")
        else:                                       # eight jumps in the middle, a coconut for each
            self.x += max(-90 * dt, min(90 * dt, -self.x))
            n = int((at - 19) / 0.6)
            if n < 8 and (cycle, n) not in self.done:
                self.done.add((cycle, n))
                spot = (px, pz) if n == 0 else tuple(self.rnd.uniform(-h, h) for h in HALF)
                self.falls.append((g.t + self.lead, *spot))
        for f in [f for f in self.falls if f[0] <= g.t]:
            self.falls.remove(f)
            if math.hypot(px - f[1], pz - f[2]) < self.wide:
                self.hurt(150, "coconut")
        if pz > 34 and abs(px - self.x) < 14 and g.t > self.touch:
            self.touch = g.t + 1
            self.hurt(180, "touched")

    def hurt(self, much, how):
        self.hits += much
        self.log.append((round(self.g.t, 1), how))

    def percent(self):
        return max(0, 100 - 100 * (self.g.t - self.t0) / self.lasts) if self.t0 is not None else 100

    def places(self, *part):
        """Its health bar, as Hud.health_places() gives it."""
        if self.t0 is None or not self.percent():
            return []
        depth = (arena.BACK + 30 - (self.g.z - 100)) * arena.COS
        off = (self.x - self.g.x) / depth * arena.LENS * 9 / 16
        return [(self.percent(), 0.5 + off, 0.1, arena.BAR / depth * 9 / 16)] if abs(off) < 0.5 else []

    def circles(self):
        """The red circles in view, as studs from the player."""
        near = [(x - self.g.x, z - (self.g.z - 100)) for _, x, z in self.falls]
        return [(x, z) for x, z in near if arena.on_screen(x, z, 16 / 9)]

    def seen(self):
        """What a model that knows the crab would report, as (label, x, z)."""
        return [("falling_coconut", x, z) for _, x, z in self.falls] + [("coconut_crab", self.x, 40)]
