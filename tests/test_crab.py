"""The Coconut Crab fight against a simulated crab, and collecting pictures to train from."""
import os
import sys
import tempfile
import time
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.dirname(HERE)]
import crab_sim  # noqa: E402
import train_yolo  # noqa: E402
from diamondbee import core, crab, extras, hud, training, win  # noqa: E402
from test_diamondbee import FakeGame, config  # noqa: E402
from test_extras import engine  # noqa: E402


def arena(seed=0, shift=0.0, lasts=1e9):
    g = FakeGame(0)
    g.z = 100.0
    c = crab_sim.Crab(g, seed, shift, lasts)
    e, logs, events = engine(g, config(use_tool=False))
    e.hud.health_places = c.places
    e._beaten = lambda name: "won" if c.percent() <= 0 else None
    return g, c, e, logs


class Fight(unittest.TestCase):
    def test_takes_far_less_damage_than_the_circle(self):
        new = old = 0
        for seed, shift in ((201, 0), (202, 9)):
            with mock.patch.object(extras, "CRAB_TIME", 96):
                g, c, e, _ = arena(seed, shift)
                self.assertEqual(e.crab_fight("Coconut Crab", 96, 0), "over")
                self.assertEqual((c.escaped, g.down), (0, set()))
                new += c.hits
            _, c, e, _ = arena(seed, shift)
            e.wander("Orbit", 20, 20, 1, False, lambda e=e: e.active > 96)
            old += c.hits
        self.assertLess(new, 0.75 * old)

    def test_wins_then_picks_up_the_loot(self):
        g, c, e, _ = arena(3, lasts=40)
        self.assertEqual(e.fight("Coconut Crab", 600, 3), "won")
        self.assertEqual(e.stats["kills"], 1)
        self.assertLess(e.active, 60)

    def test_stops_when_it_dies_or_the_crab_heals(self):
        g, c, e, _ = arena(4)
        g.hooks.append(lambda game: setattr(e, "dead", game.t > 10))
        self.assertEqual(e.crab_fight("Coconut Crab", 900, 0), "died")
        self.assertLess(e.active, 11)
        g, c, e, logs = arena(5)
        c.percent = lambda: 60 if g.t < 12 else 100
        self.assertEqual(e.crab_fight("Coconut Crab", 900, 0), "fled")
        self.assertTrue(any("left the field" in t for t in logs))

    def test_a_crab_that_lives_is_tried_again_soon(self):
        g, c, e, _ = arena()
        row = core.new_row("bosses", name="Coconut Crab", boss="Coconut Crab", route="Pine Tree")
        for said in ("over", "fled"):
            e.fight = lambda *a, said=said: said
            self.assertEqual(e._do("bosses", row)[:2], ("later", 1800))
        e.fight = lambda *a: "won"
        self.assertEqual(e._do("bosses", row), ("done",))

    def test_leaves_the_spot_where_a_coconut_lands(self):
        for x, z in ((0, -12), (20, -20), (-30, -12)):
            brain, pos = crab.Brain(0), [x, z]
            for i in range(20):
                dx, dz = brain.step(20 + i * 0.05, pos, 28, [(x, z)])
                far = 28 * 0.05 / (1.414 if dx and dz else 1)
                pos = [pos[0] + dx * far, pos[1] + dz * far]
            self.assertGreater(((pos[0] - x) ** 2 + (pos[1] - z) ** 2) ** 0.5, 12)

    def test_reads_where_a_health_bar_is(self):
        data = bytearray(bytes((40, 90, 40, 255)) * (200 * 60))
        for y in range(20, 26):
            for x in range(100, 140):
                r, g, b = hud.rgb(0x1FE744 if x < 130 else 0x6B131A)
                data[(y * 200 + x) * 4:(y * 200 + x) * 4 + 3] = bytes((b, g, r))
        self.assertEqual(hud.bar_places(win.Frame(200, 60, bytes(data))), [(75.0, 120.0, 20)])


class Pictures(unittest.TestCase):
    def test_records_only_the_game_and_only_what_changed(self):
        g, n = FakeGame(), [0]

        def frame(wide=None):
            n[0] += g.moving
            return win.Frame(8, 4, bytes([n[0] * 9 % 256]) * 128)
        g.frame, g.moving = frame, True
        with tempfile.TemporaryDirectory() as d, mock.patch.object(training, "GAP", 0.01):
            r = training.Recording(g, d, lambda t: None)
            time.sleep(0.4)
            g.moving = False
            time.sleep(0.1)
            still = r.saved
            time.sleep(0.2)
            self.assertGreater(still, 2)
            self.assertEqual(r.saved, still)
            g.moving, g.front = True, False         # another window is in front
            time.sleep(0.2)
            self.assertLessEqual(r.saved, still + 1)
            r.stop()
            self.assertFalse(r.on)
            self.assertEqual(training.count(d), (r.saved, 0))
            with open(os.path.join(d, "classes.txt"), encoding="utf-8") as fh:
                self.assertEqual(fh.read().split("\n")[:-1], training.NAMES)

    def test_new_names_go_at_the_end(self):
        with tempfile.TemporaryDirectory() as d:
            with open(os.path.join(d, "classes.txt"), "w") as fh:
                fh.write("Rage\nMy own\n")
            training.prepare(d)
            training.prepare(d)
            with open(os.path.join(d, "classes.txt")) as fh:
                names = fh.read().split("\n")[:-1]
            self.assertEqual(names[:2], ["Rage", "My own"])
            self.assertEqual(sorted(names), sorted(training.NAMES + ["My own"]))

    def test_lists_for_training(self):
        with tempfile.TemporaryDirectory() as d:
            training.prepare(d)
            for i in range(60):
                open(os.path.join(d, "images", "p%02d.png" % i), "wb").close()
                if i < 55:
                    with open(os.path.join(d, "labels", "p%02d.txt" % i), "w") as fh:
                        fh.write("4 0.5 0.5 0.1 0.1\n" if i else "")
            data, pictures, seen = train_yolo.prepare(d)
            self.assertEqual((pictures, seen["Token Link"]), (55, 54))
            parts = [open(os.path.join(d, n + ".txt")).read().split("\n") for n in ("train", "val")]
            self.assertEqual(sum(map(len, parts)), 55)
            self.assertFalse(set(parts[0]) & set(parts[1]))
            with open(os.path.join(d, "labels", "p01.txt"), "w") as fh:
                fh.write("99 0.5 0.5 0.1 0.1")
            with self.assertRaises(ValueError):
                train_yolo.prepare(d)


if __name__ == "__main__":
    unittest.main()
