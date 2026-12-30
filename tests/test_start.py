"""The start of a run at the hive: what it sees there, and when it makes honey."""
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.dirname(HERE)]
from diamondbee import core, guide, hud, win  # noqa: E402
from test_diamondbee import FakeGame, config, solid  # noqa: E402
from test_extras import engine  # noqa: E402

GREY = 238, 238, 242


def top(e=False, r=False):
    """The top of the window as wide as on a 2560 screen, with the E box, the R box, or both."""
    data = solid(1024, 80, (90, 120, 60))
    for there, x, w in ((e, 334, 68), (r, 694, 41)):
        for y in range(20, 60) if there else ():
            data[(y * 1024 + x) * 4:(y * 1024 + x + w) * 4] = bytes((*GREY[::-1], 255)) * w
    return win.Frame(1024, 80, bytes(data))


class Hive(FakeGame):
    """The label changes the way it does in the game: ready, making, empty."""

    def __init__(self, bag=0.0, balloon=0.0):
        super().__init__()
        self.bag, self.balloon, self.busy, self.menu = bag, balloon, False, True

    def says(self):
        if abs(self.x) + abs(self.z) > 8:
            return None
        if self.bag <= 0 and self.balloon <= 0:
            return "empty"
        return "making" if self.busy else "ready"

    def region(self, *box):
        says = self.says()
        return top(says in ("ready", "making"), says is not None and "esc" not in self.recent[-1:])

    def sleep(self, s):
        super().sleep(s)
        if self.busy:
            self.bag, self.balloon = max(0, self.bag - 10 * s), max(0, self.balloon - (0 if self.bag else 5 * s))
            self.busy = self.says() == "making"

    def key(self, name, down):
        if down and name == "e" and self.says() in ("ready", "making"):
            self.busy = not self.busy
        super().key(name, down)


def start(g, **settings):
    e, logs, _ = engine(g, config(**settings))
    e.reader = None                 # by the boxes alone, as when Windows cannot read text
    e.hud.make_honey = lambda: g.says() == "ready"
    e.hud.balloon_done = lambda: False
    e._cycle = lambda: e.stop() or e.wait(0)
    return e, logs


class Start(unittest.TestCase):
    def test_tells_the_two_boxes_apart(self):
        for e, r in ((0, 0), (0, 1), (1, 0), (1, 1)):
            self.assertEqual((guide.shows_button(top(e, r)), guide.shows_view_hive(top(e, r))), (bool(e), bool(r)))

    def test_with_nothing_to_convert_it_goes_straight_on(self):
        g = Hive()
        e, logs = start(g)
        e.run()
        self.assertLess(e.active, 5)
        self.assertNotIn("r", [k for _, k in g.presses])        # no reset, and never View Hive
        self.assertNotIn("e", [k for _, k in g.presses])
        self.assertIn("o", [k for _, k in g.presses])
        self.assertIn("You are at your hive.", logs)

    def test_empties_the_bag_and_the_balloon_then_goes(self):
        for bag, balloon, least in ((50, 0, 5), (0, 40, 8), (50, 40, 12)):
            g = Hive(bag, balloon)
            e, _ = start(g, balloon=core.BALLOON[1])
            e.run()
            self.assertEqual((g.bag, g.balloon), (0, 0))
            self.assertEqual([k for _, k in g.presses].count("e"), 1)
            self.assertTrue(least <= e.active <= least + 12, e.active)

    def test_away_from_the_hive_it_resets_first(self):
        g = Hive()
        g.x = 200
        e, _ = start(g, auto_claim=False)
        e.run()
        self.assertEqual([k for _, k in g.presses][:3], ["esc", "r", "enter"])

    def test_no_r_while_the_menu_is_shut(self):
        g, tries = Hive(), []
        real = g.region
        g.region = lambda *box: top(False, True) if [k for _, k in g.presses].count("esc") < 2 else real(*box)
        e, _ = start(g)
        e.reset()
        self.assertEqual([k for _, k in g.presses][:4], ["esc", "esc", "r", "enter"])

    def test_an_empty_bar_is_nothing_and_not_unreadable(self):
        h = hud.Hud(FakeGame())
        h.known = lambda: True
        for colour, want in (((118, 118, 108), 0.0), ((98, 100, 91), 0.0), ((255, 255, 255), None)):
            h.crop = lambda *a, c=colour: win.Frame(1, 1, bytes((*c[::-1], 255)))
            self.assertEqual(h.bag(), want)

    def test_the_top_bar_is_not_the_label(self):
        g = Hive()
        e, _ = start(g)
        e.reader, e.hud.known = object(), lambda: True
        e._text = lambda box: [("Honey 107,616", .4, .01), ("Pollen 0", .5, .01), ("Use Red Cannon", .5, .2)]
        self.assertEqual(e._label(), "useredcannon")
        self.assertTrue(gold_sides())


def gold_sides():
    return guide.gold(win.Frame(48, 27, bytes((10, 180, 240, 255)) * (48 * 27))) > 0.9 and \
        guide.gold(win.Frame(48, 27, bytes((200, 160, 90, 255)) * (48 * 27))) == 0


if __name__ == "__main__":
    unittest.main()
