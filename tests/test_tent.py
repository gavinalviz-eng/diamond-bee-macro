"""Promo codes, event bees, and Auto Progression fitting itself to your gear and to trouble."""
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from diamondbee import atlas, autopilot, core, guide, progress, tent  # noqa: E402
from diamondbee.engine import Engine, Snagged  # noqa: E402
from test_diamondbee import straight  # noqa: E402
from test_extras import Told  # noqa: E402

ROUTES = {n: {"map": n} for n in atlas.NAMES}


def ready(game, **plan):
    own = core.defaults()
    own["settings"].update(bees=40)
    own["progress"].update(dict(auto=True), **plan)
    said, told = [], []
    e = Engine(game, autopilot.apply(own, ROUTES)[0], ROUTES, reader=game, log=said.append,
               event=lambda *a: told.append(a))
    e.own, e._mark = own, game.now()
    e.hud.known = lambda: True
    e.said, e.told = said, told
    return e


class Menu(Told):
    """The System menu: a box for a code, and what the game answers."""

    def __init__(self, box=True, answers=None):
        super().__init__()
        self.box_there, self.answers, self.typed, self.message, self.sent = box, answers or {}, "", "", []
        self.focus_box = False
        self.words = self.screen

    def screen(self, _):
        if not self.box_there:
            return [("Settings", 0.1, 0.2)]
        return [("Promo Codes", 0.1, 0.2), (self.typed or "Enter code", 0.08, 0.25), ("Redeem", 0.2, 0.25),
                (self.message, 0.5, 0.8)]

    def text(self, text):
        assert self.focus_box, "typed outside the box"
        self.typed += text

    def key(self, name, down):
        if name == "backspace":
            self.typed = self.typed[:-1] if down else self.typed
            return
        super().key(name, down)

    def mouse(self, down):
        at = self.mouse_at
        super().mouse(down)
        if down and at:
            self.focus_box = abs(at[1] - 0.25) < 0.02 and at[0] < 0.15
            if abs(at[1] - 0.25) < 0.02 and at[0] > 0.17 and self.typed:
                self.sent.append(self.typed)
                self.message = self.answers.get(self.typed, "Code redeemed!")


class Codes(unittest.TestCase):
    def test_each_code_once(self):
        g = Menu(answers={"Old1": "Invalid", "Club1": "You must be a member. Join the club!"})
        e = ready(g, codes="Good1, Old1, Club1")
        e.redeem_codes()
        self.assertEqual(g.sent, ["Good1", "Old1", "Club1"])
        self.assertEqual(e.codes_due(), ["Club1"])              # you may join the club later
        self.assertTrue(any("Good1" in t for t in e.said))
        self.assertTrue(any("Club1" in t for t in e.said))

    def test_nothing_is_typed_without_the_box(self):
        g = Menu(box=False)
        e = ready(g, codes="Good1")
        e.redeem_codes()
        self.assertEqual((g.sent, g.typed, e.last), ([], "", {}))

    def test_nothing_is_sent_when_it_cannot_be_read_back(self):
        g = Menu()
        g.text = lambda text: None
        e = ready(g, codes="Good1")
        e.redeem_codes()
        self.assertEqual((g.sent, e.last), ([], {}))

    def test_list_of_codes(self):
        self.assertEqual(progress.codes("a, Wax,Wax  38217;<b>x\nRoof"), ["Wax", "38217", "Roof"])
        self.assertGreater(len(progress.codes(progress.CODES)), 10)
        self.assertEqual([tent.verdict([t]) for t in ("You have already redeemed Wax", "Invalid", "hello")], ["done", "bad", None])


class Shop(Told):
    GOODS = [("Silver Egg", 50), ("Star Treat", 1000), ("Crimson Bee Egg", 250), ("Tabby Bee Egg", 500), ("Photon Bee Egg", 500)]

    def __init__(self, bought=()):
        super().__init__()
        self.at, self.bought, self.words, self.open_shop = 0, list(bought), self.screen, True

    def screen(self, _):
        name, price = self.GOODS[self.at]
        return [(name, 0.5, 0.6), ("%d Tickets" % price, 0.5, 0.65),
                ("Purchased" if name in self.bought else "Purchase", 0.5, 0.75)]

    def mouse(self, down):
        at = self.mouse_at
        super().mouse(down)
        if down and at and abs(at[1] - 0.75) < 0.02:
            if abs(at[0] - 0.5) < 0.05:
                self.bought.append(self.GOODS[self.at][0])
            elif abs(at[0] - 0.68) < 0.02:
                self.at = (self.at + 1) % len(self.GOODS)


class Bees(unittest.TestCase):
    def going(self, g, have, **plan):
        e = ready(g, **dict(dict(tickets=True), **plan))
        e.quests, e.scanned_at = {"quests": [], "items": [{"name": "Ticket", "count": have}]}, 0.0
        e.travel = lambda name, **kw: name
        e._to_tent = lambda: True
        e.hud.yes = lambda: None
        return e

    def test_order(self):
        def order(colour):
            cfg, out = core.defaults(), []
            cfg["settings"]["bees"], cfg["progress"]["colour"] = 50, colour
            while progress.next_event_bee(cfg):
                out.append(progress.next_event_bee(cfg).id)
                cfg["progress_done"].append(out[-1])
            return out
        self.assertEqual(order("Blue"), ["tabby", "photon", "cobalt", "festive", "crimson"])
        self.assertEqual(order("Red"), ["tabby", "photon", "crimson", "cobalt", "festive"])
        cfg = core.defaults()
        cfg["settings"]["bees"] = 20
        self.assertIsNone(progress.next_event_bee(cfg))

    def test_buys_only_the_right_one(self):
        g = Shop()
        e = self.going(g, 700)
        self.assertTrue(e.ticket_step())
        self.assertEqual(g.bought, ["Tabby Bee Egg"])
        self.assertIn(("step", "tabby"), e.told)
        self.assertEqual(e._have("Ticket"), 200)
        self.assertFalse(e.ticket_step())               # not enough for the next

    def test_one_you_have_is_ticked_off(self):
        g = Shop(["Tabby Bee Egg"])
        e = self.going(g, 700)
        e.ticket_step()
        self.assertEqual(g.bought, ["Tabby Bee Egg"])
        self.assertEqual(e._have("Ticket"), 700)
        self.assertEqual(progress.next_event_bee(e.cfg).id, "photon")

    def test_never_without_being_asked_or_when_unsure(self):
        g = Shop()
        self.assertFalse(self.going(g, 9000, tickets=False).ticket_step())
        self.assertFalse(self.going(g, 499).ticket_step())
        g.GOODS = [("Silver Egg", 50), ("Tabby Bee Egg", 550)]      # another price than it knows
        e = self.going(g, 9000)
        e.ticket_step()
        e.active = e.tent_at + 1
        e.ticket_step()
        self.assertEqual((g.bought, e.tent_off), ([], True))
        self.assertEqual(tent.offer([("Tabby Bee", 0, 0), ("500 Robux", 0, 0), ("Buy", 0, 0)], "Tabby Bee", 500), "unsure")


class Fitting(unittest.TestCase):
    def test_walk_speed_from_the_hives(self):
        for slot in (2, 3, 4, 5):
            true = guide.PAST + atlas.HIVES * slot
            self.assertIsNone(guide.speed_from(true * 1.01))
            self.assertAlmostEqual(guide.speed_from(true / 1.04), 1.04, 3)
        self.assertIsNone(guide.speed_from(guide.PAST + atlas.HIVES * 2.5))     # between two hives: could be either
        self.assertIsNone(guide.speed_from(9.0))
        e = ready(Told())
        before = e.speed()
        e.trust_speed(1.05)
        self.assertAlmostEqual(e.speed(), before * 1.05)
        e.goal = "Pine Tree"
        e.went_wrong("the way there failed", 2)
        self.assertAlmostEqual(e.speed(), before)

    def test_sprinklers(self):
        for best, more in (("", 0), ("sprinkler1", 0), ("sprinkler2", 1), ("sprinkler4", 3), ("saturator", 0)):
            g = Told()
            e = ready(g)
            e.own["progress_done"] = progress.set_gear([], "Sprinkler", best)
            e._place_more()
            self.assertEqual([k for _, k in g.presses].count(e.set["sprinkler_slot"]), more)

    def test_trips_grow_with_the_bag(self):
        e = ready(Told())
        row = dict(e.cfg["fields"][0], minutes=10, bag=95)
        e._fit_bag(row, [0, 30, 60], 600)
        self.assertAlmostEqual(row["minutes"], 16.3)
        e._fit_bag(row, [0, 10], 16.3 * 60)
        self.assertEqual(row["minutes"], 20)
        e._fit_bag(row, [0, 95], 300)
        self.assertEqual(row["minutes"], 20)

    def test_a_failing_field_is_swapped(self):
        e = ready(Told())
        self.assertEqual([f["name"] for f in e._open_fields()], ["Pine Tree"])
        e.goal = "Pine Tree"
        e.went_wrong("the way there failed", 2)
        self.assertEqual([f["name"] for f in e._open_fields()], ["Pine Tree"])
        e.went_wrong("the way there failed", 2)
        self.assertEqual([f["name"] for f in e._open_fields()], ["Bamboo"])
        e.active += 3600
        self.assertEqual([f["name"] for f in e._open_fields()], ["Pine Tree"])

    def test_the_run_goes_on_when_one_way_is_blocked(self):
        g = Told()
        e = ready(g, redeem=False)
        e.routes = {n: straight("w", 100) for n in ("Pine Tree", "Bamboo")}
        for t in e.cfg["collect"]:
            t["enabled"] = False
        e._claim_if_none = e.count_bees = e.convert = lambda: None
        e.scan = lambda: setattr(e, "scanned_at", 0.0)
        e.quest_step = e.plan_step = lambda: False
        went = []

        def gather(row):
            went.append(row["name"])
            e.goal = row["name"]
            if row["name"] == "Pine Tree":
                raise Snagged("Stuck")
            e.stop()
            e.wait(0.1)
        e.gather = gather
        e.run()
        self.assertEqual(went, ["Pine Tree", "Pine Tree", "Bamboo"])

    def test_nothing_for_an_hour_ends_the_run(self):
        e = ready(Told())
        self.assertTrue(e._still_good())
        e.active += 1900
        self.assertFalse(e._still_good())
        self.assertTrue(e._still_good())
        e.active += 1900
        with self.assertRaises(RuntimeError):
            e._still_good()


if __name__ == "__main__":
    unittest.main()
