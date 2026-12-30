"""Quests, machines, bosses, hopping, rolling, linked accounts, the timeline and honey."""
import json
import os
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.dirname(HERE)]
from diamondbee import progress, core, history, hud, judge, paths, patterns, planters, relay, remote, win  # noqa: E402
from diamondbee.app import Controller, Refused  # noqa: E402
from diamondbee.engine import ROLL, Engine  # noqa: E402
from diamondbee.reader import Line, NoReader  # noqa: E402
from test_diamondbee import Eyes, FakeGame, ROUTES, config, straight  # noqa: E402


class Told(FakeGame):
    """What is on screen is whatever `words(game)` says, as (text, x, y) in window fractions."""

    def __init__(self, words=lambda game: [], **kw):
        super().__init__(**kw)
        self.words, self.asked = words, 0

    def close(self):
        pass

    def region(self, x0, y0, x1, y1):
        self.box = (x0, y0, x1, y1)
        return win.Frame(100, 100, bytes(40000))

    def read(self, frame, grow=1):
        self.asked += 1
        x0, y0, x1, y1 = self.box
        return [Line(t, (x - x0) / (x1 - x0) * 100, (y - y0) / (y1 - y0) * 100, 0, 0)
                for t, x, y in self.words(self) if x0 <= x <= x1 and y0 <= y <= y1]


def engine(game, cfg, routes=ROUTES, **kw):
    logs, events = [], []
    e = Engine(game, cfg, routes, log=logs.append, reader=game, event=lambda *a: events.append(a), **kw)
    e._mark, e.at_spawn = game.now(), True
    return e, logs, events


def quest(name, *objectives, giver="Black Bear"):
    return {"name": name, "giver": giver, "known": True, "missing": 0, "objectives": [
        {"text": "", "done": d, "type": t, "target": g, "amount": "1"} for t, g, d in objectives]}


class Quests(unittest.TestCase):
    def step(self, quests, routes, **kw):
        cfg = config()
        cfg["quests"].update(enabled=True, turn_in=True, **kw)
        return judge.next_quest_step({"quests": quests}, cfg, routes, lambda k, r: 0)

    def test_field_that_helps_most_quests(self):
        got = self.step([quest("A", ("POLLEN", "Red", 5)), quest("B", ("POLLEN", "Rose Field", None)),
                         quest("C", ("POLLEN", "Blue Flower Field", 100))],
                        {"Mushroom": 1, "Rose": 1, "Blue Flower": 1})
        self.assertEqual(got, ("gather", "Rose", ["A", "B"]))
        self.assertEqual(judge.fields_for({"type": "POLLEN", "target": "Blue Flower Field"}), ["Blue Flower"])
        self.assertIsNone(self.step([quest("A", ("POLLEN", "Rose Field", 5))], {"Rose": 1}, skip="a"))
        self.assertIsNone(self.step([quest("A", ("FEED", "Treat", 0))], {"Rose": 1}))

    def test_hands_in_only_what_is_surely_finished(self):
        done = quest("A", ("POLLEN", "Red", 100))
        self.assertEqual(self.step([done], {"Black Bear": 1})[0], "hand in")
        self.assertIsNone(self.step([dict(done, missing=1)], {"Black Bear": 1}))
        self.assertIsNone(self.step([quest("A", ("POLLEN", "Pine Tree", None))], {"Black Bear": 1}))

    def test_a_quest_never_starts_a_trip_that_spends(self):
        cfg = config()
        cfg["quests"].update(enabled=True)
        row = core.new_row("collect", name="Blue Field Booster", route="X", confirm=True)
        cfg["collect"] = [row]
        q = {"quests": [quest("A", ("USE", "Blue Field Booster", 0))]}
        self.assertIsNone(judge.next_quest_step(q, cfg, {"X": 1}, lambda k, r: 0))
        row["confirm"] = False
        self.assertEqual(judge.next_quest_step(q, cfg, {"X": 1}, lambda k, r: 0)[0], "trip")
        self.assertIsNone(judge.next_quest_step(q, cfg, {"X": 1}, lambda k, r: 9))

    def test_engine_gathers_then_hands_in(self):
        routes = dict(ROUTES, **{"Rose": straight("w", 100), "Black Bear": straight("d", 40)})
        cfg = config()
        cfg["quests"].update(enabled=True, turn_in=True)
        cfg["fields"][0]["minutes"] = 0.5
        g = Told()
        e, logs, _ = engine(g, cfg, routes, quests={"quests": [quest("Zed", ("POLLEN", "Rose", 50))]})
        e.scanned_at = 0.0
        self.assertTrue(e.quest_step())
        self.assertIn("Rose", e.stats["fields"])
        e.quests["quests"][0]["objectives"][0]["done"] = 100
        talk = [9]
        g.shown = lambda: [("dialog", 630, 600)] if len(g.clicks) < talk[0] else []
        self.assertTrue(e.quest_step())
        self.assertEqual(len(g.clicks), 9)
        self.assertIsNone(e.scanned_at)
        self.assertFalse(e.quest_step())


class Machines(unittest.TestCase):
    ITEMS = ["Red Extract", "Blue Extract", "Glitter"]

    def make(self, item, limit=2, **kw):
        cfg = config()
        cfg["crafts"] = [core.new_row("crafts", enabled=True, name="Mix", route="Wealth Clock",
                                      item=item, amount=3, limit=limit, **kw)]
        place = hud.Hud(FakeGame()).blender()
        self.at = {k: place[k] for k in ("next", "more", "go", "close", "take")}
        g = Told(lambda game: [(self.ITEMS[self.count(game, "next") % 3], 0.35, 0.4)])
        return g, cfg

    def count(self, game, what):
        return sum(c == self.at[what] for c in game.clicks)

    def test_blender_makes_the_right_item_up_to_the_limit(self):
        g, cfg = self.make("Glitter")
        self.assertEqual(core.problems(cfg, ROUTES), [])
        e, logs, _ = engine(g, cfg)
        for _ in range(4):
            e.errand("crafts", e.cfg["crafts"][0])
        self.assertEqual((self.count(g, "go"), self.count(g, "more")), (2, 4))
        self.assertFalse(e.cfg["crafts"][0]["enabled"])

    def test_nothing_is_spent_when_the_item_is_not_there(self):
        g, cfg = self.make("Purple Potion")
        e, logs, _ = engine(g, cfg)
        e.errand("crafts", e.cfg["crafts"][0])
        self.assertEqual(self.count(g, "go"), 0)
        self.assertTrue(any("nothing was used" in t for t in logs))

    def planning(self, items, **plan):
        g, cfg = self.make("Blue Extract")
        cfg["crafts"] = []
        cfg["settings"]["bees"] = 35
        cfg["progress"].update(dict(ahead=1, farm=True, craft=True, craft_limit=2), **plan)
        order = [s.id for s in progress.STEPS]
        cfg["progress_done"] = order[:order.index("mask2")]
        e, logs, _ = engine(g, cfg)
        for name in ("Blender", "Bamboo", "Sunflower", "Pineapple Patch"):
            e.routes.setdefault(name, next(iter(ROUTES.values())))
        e.quests = {"items": [{"name": n, "count": c} for n, c in items.items()], "quests": []}
        e.scanned_at, went = 0.0, []
        e.gather = lambda row: went.append(row["name"])
        return g, e, went

    def test_the_plan_crafts_then_gathers(self):
        items = {"Blueberry": 700, "Royal Jelly": 90, "Oil": 25, "Glitter": 15}
        g, e, went = self.planning(items)
        self.assertTrue(e.plan_step())
        self.assertEqual((self.count(g, "go"), self.count(g, "more"), went), (1, 3, []))
        self.assertEqual((e.brewing, e._have("Blueberry"), e._have("Royal Jelly")), (("Blue Extract", 4), 500, 50))
        self.assertTrue(e.plan_step())                  # the Blender is busy: gather meanwhile
        self.assertEqual(went, ["Bamboo"])
        e._tally("Blueberry", 500)
        for _ in range(4):
            e.active = e.cook_at + 1
            e.plan_step()
        self.assertEqual(self.count(g, "go"), 2)        # never more visits than allowed
        self.assertGreaterEqual(e._have("Blue Extract"), 4)

    def test_the_plan_does_nothing_unasked(self):
        items = {"Blueberry": 700, "Royal Jelly": 90}
        g, e, went = self.planning(items, farm=False, craft=False)
        self.assertFalse(e.plan_step())
        g, e, went = self.planning(items, craft=False)
        self.assertTrue(e.plan_step())
        self.assertEqual((self.count(g, "go"), went), (0, ["Bamboo"]))
        g, e, went = self.planning({"Blueberry": 500, "Blue Extract": 50, "Oil": 25, "Glitter": 15})
        self.assertFalse(e.plan_step())
        self.assertFalse(core.defaults()["progress"]["farm"] or core.defaults()["progress"]["craft"])

    def test_problems_name_what_is_missing(self):
        cfg = config()
        cfg["crafts"] = [core.new_row("crafts", enabled=True, name="Mix", route="Wealth Clock")]
        text = " ".join(core.problems(cfg, ROUTES))
        self.assertIn("needs an item", text)

    def test_a_busy_blender_is_left_alone(self):
        g, cfg = self.make("Glitter")
        g.pics = [("endcraftr", 500, 400)]
        e, logs, _ = engine(g, cfg)
        e.errand("crafts", e.cfg["crafts"][0])
        self.assertEqual(self.count(g, "go"), 0)
        self.assertTrue(any("still busy" in t and "10 min" in t for t in logs), logs)

    def test_sticker_stack_uses_what_was_asked_or_nothing(self):
        for item, pics, clicks in (("Tickets", [], 1), ("Stickers", [("stickernormal", 420, 330)], 1),
                                   ("Stickers", [], 0)):
            g, cfg = self.make(item, machine="Sticker Stacker")
            g.pics = pics + [("yes", 500, 380)]
            cfg["crafts"][0]["amount"] = 1
            e, _, _ = engine(g, cfg)
            e.sheltered, e.asking = 1, True
            said = e.machine(cfg["crafts"][0])
            self.assertEqual(len(g.clicks), 2 * clicks)
            self.assertEqual(said is None, bool(clicks))


class Bosses(unittest.TestCase):
    def boss(self, **kw):
        cfg = config()
        cfg["bosses"] = [core.new_row("bosses", enabled=True, name="Tunnel Bear", boss="Tunnel Bear",
                                      route="Pine Tree", fight=200.0, loot=2.0, **kw)]
        return cfg

    def test_fights_until_the_name_is_gone(self):
        g = Told(lambda game: [("Tunnel Bear Lvl 6", 0.5, 0.1)] if game.t < 60 else [])
        e, logs, events = engine(g, self.boss())
        self.assertEqual(e.fight("Tunnel Bear", 200, 2), "over")
        self.assertTrue(60 < e.active < 100, e.active)
        self.assertEqual(e.fight("King Beetle", 200, 2), "unseen")

    def test_waits_for_baby_love_first(self):
        cfg = self.boss(wait_for="Baby Love", wait_route="Pine Tree", wait_max=5.0)
        cfg["tokens"] = [core.new_row("tokens", name="Baby Love")]
        self.assertEqual(core.problems(cfg, ROUTES), [])
        g = Told()
        g.hooks.append(lambda game: game.t > 40 and not game.collected and not game.tokens
                       and game.tokens.append([6, 6, 0.1]))
        e, logs, _ = engine(g, cfg, eyes=Eyes(g, cfg, label="baby_love"))
        e.wait_for_buff(e.cfg["bosses"][0])
        self.assertTrue(40 < e.active < 120, e.active)
        self.assertFalse(any("Going anyway" in t for t in logs))
        cfg["detect"]["enabled"] = False
        self.assertEqual(core.problems(cfg, ROUTES), [])       # the buff bar shows it
        cfg["bosses"][0]["wait_for"] = "Scratch"
        self.assertTrue(any("only AI detection" in p for p in core.problems(cfg, ROUTES)))

    def test_amulets(self):
        want = "Pollen 3, Capacity"
        self.assertTrue(judge.better(["+10% Pollen", "+5,000 Capacity"], ["+20% Pollen", "+4,000 Capacity"], want))
        self.assertFalse(judge.better(["+10% Pollen"], ["+10% Pollen"], want))
        self.assertFalse(judge.better([], ["+90% Pollen"], want))
        for new, button in (("+20% Pollen", "replace"), ("+2% Pollen", "keep"), ("smudge", "keep")):
            cfg = config()
            cfg["amulet"]["want"] = want
            g = Told(lambda game: [("+10% Pollen", 0.43, 0.5), (new, 0.57, 0.5)])
            g.pics = [("keep", 510, 500)]
            e, _, _ = engine(g, cfg)
            e.pick_amulet()
            self.assertEqual(g.clicks, [e.hud.amulets()[button]])

    def test_hops_until_found_then_goes_home(self):
        cfg = config()
        cfg["hop"].update(enabled=True, target="Vicious Bee", fields="Rose", servers=5, fight=30.0, loot=1.0)
        routes = dict(ROUTES, **{"Rose": straight("w", 100), core.JOIN: straight("s", 10)})
        self.assertEqual(core.problems(cfg, routes), [])
        g = Told(lambda game: [("Vicious Bee (Lvl 4)", 0.5, 0.1)] if len(game.urls) == 2 else [])
        e, logs, _ = engine(g, cfg, routes)
        e.hop()
        self.assertEqual(len(g.urls), 3)
        self.assertTrue(any("Found Vicious Bee" in t for t in logs))


class Rolling(unittest.TestCase):
    def roll(self, results, **kw):
        cfg = config()
        cfg["roller"].update(**kw)
        g = Told(lambda game: [(results[min(len(game.clicks), len(results) - 1)], 0.5, 0.5)])
        e, logs, events = engine(g, cfg)
        e.run(ROLL)
        return e.status, len(g.clicks)

    def test_stops_on_the_wanted_bee(self):
        self.assertEqual(self.roll(["Cool Bee", "Rad Bee", "Tabby Bee", "Cool Bee"], want="Photon, Tabby")[1], 2)
        self.assertEqual(self.roll(["Cool Bee", "Gifted Rad Bee"], want="Tabby",
                                   gifted="Stop on any gifted bee")[1], 1)
        self.assertEqual(self.roll(["Tabby Bee", "Gifted Tabby Bee"], want="Tabby",
                                   gifted="Only if gifted")[1], 1)

    def test_limit_and_unreadable_results_stop_it(self):
        self.assertEqual(self.roll(["Cool Bee"], want="Tabby", limit=7)[1], 7)
        status, clicks = self.roll(["Cool Bee", "%&#"], want="Tabby", limit=50)
        self.assertIn("could not be read", status)
        self.assertEqual(clicks, 1)

    def test_mutations(self):
        self.assertEqual(self.roll(["+3% Energy", "+2 Attack"], kind="Mutation", want="Attack")[1], 1)

    def test_needs_setting_up(self):
        self.assertEqual(len(core.roll_problems(config())), 1)


class Linked(unittest.TestCase):
    KEY = "correct horse"

    def test_signed_fresh_and_once(self):
        box, text = relay.Inbox(), relay.pack(self.KEY, "field Rose", 1000)
        self.assertIsNone(relay.Inbox().open("another key", text, 1000))
        self.assertIsNone(relay.Inbox().open(self.KEY, text.replace("Rose", "Clover"), 1000))
        self.assertIsNone(relay.Inbox().open(self.KEY, text, 1500))
        self.assertIsNone(relay.Inbox().open("short", relay.pack("short", "x", 1000), 1000))
        self.assertEqual(box.open(self.KEY, text, 1001), "field Rose")
        self.assertIsNone(box.open(self.KEY, text, 1002))
        for junk in ("db-relay", "db-relay a b", "db-relay \u00e9 b c"):
            self.assertIsNone(box.open(self.KEY, junk, 1000))

    def test_alt_hears_only_the_main(self):
        got, replies = [], [[{"id": "1"}]]
        cfg = {"remote": False, "token": "T", "channel": "5", "owner": ""}
        r = remote.Remote(lambda: cfg, None, got.append, lambda c, q="", body=None: replies.pop(0),
                          link=lambda: {"role": "Alt", "key": self.KEY}, order=got.append)
        r.close()
        r.poll()
        replies.append([{"id": "2", "content": "db-relay x 1 field Clover", "author": {"id": "9"}},
                        {"id": "3", "content": relay.pack(self.KEY, "field Rose"), "author": {"id": "9", "bot": True}},
                        {"id": "4", "content": "stop", "author": {"id": "9"}}])
        r.poll()
        self.assertEqual(got, ["field Rose"])

    def test_alt_changes_field_mid_trip(self):
        g, cfg = Told(fill_per_s=0.1), config()
        cfg["fields"][0]["minutes"] = 60.0
        e, _, events = engine(g, cfg, dict(ROUTES, Rose=straight("w", 100)))
        g.hooks.append(lambda game: game.t > 60 and setattr(e, "order", "Rose"))
        e.gather(e.cfg["fields"][0])
        self.assertLess(e.active, 120)
        self.assertIn(("relay", "Pine Tree"), events)
        e.cfg["fields"][0]["minutes"] = 0.5
        e._cycle()
        self.assertIn("Rose", e.stats["fields"])


class Robo(unittest.TestCase):
    def test_picks_gathers_and_stops_at_the_pass_limit(self):
        cfg = config()
        cfg["robo"].update(enabled=True, prefer="Cog Boost, Skip", round=1.0, minutes=20.0)
        cfg["fields"][0]["enabled"] = False
        routes = dict(ROUTES, **{"Robo Bear": straight("d", 30), "Rose": straight("w", 100)})
        self.assertEqual(core.problems(cfg, routes), [])

        def words(game):
            n = len([c for c in game.clicks if c[0] == 0.3])
            return [("Cog Boost", 0.3, 0.3)] if n == 0 else (
                [("Collect Pollen from the Rose Field", 0.5, 0.2)] if game.t < 100 else [])
        g = Told(words)
        e, logs, _ = engine(g, cfg, routes)
        self.assertTrue(e._cycle())
        self.assertTrue(any("after 1 choices" in t for t in logs), logs)
        self.assertFalse(e._cycle())


class Nectar(unittest.TestCase):
    def track(self, *rows):
        return [[{"planter": p, "field": f, "hours": h} for p, f, h in row] for row in rows]

    def test_timeline_repeats_and_waits_out_a_clash(self):
        plan = planters.clean_plan(dict(planters.blank_plan(), manual=True, tracks=self.track(
            [("Plastic", "Rose", 1), ("Paper", "Bamboo", 1)], [("Plastic", "Clover", 1)], [])))
        s = planters.blank_state()
        i, c = planters.turn(plan, s)
        self.assertEqual((i, c["field"]), (0, "Rose"))
        s["cycles"][0], s["next"][0] = c, 1
        self.assertIsNone(planters.turn(plan, s))       # Plastic is in use
        s["cycles"][0] = None
        self.assertEqual(planters.turn(plan, s)[1]["planter"], "Paper")
        self.assertEqual(planters.clean_state(json.loads(json.dumps(s)))["next"], [1, 0, 0])
        bad = self.track([("Gold", "Rose", 1), ("Plastic", "Rose", 99)], [], [])
        self.assertEqual(planters.clean_plan({"tracks": bad})["tracks"], [[], [], []])

    def test_engine_follows_the_timeline(self):
        g, cfg = Told(), config()
        cfg["planner"] = planters.clean_plan(dict(
            planters.blank_plan(), auto=True, manual=True, loot=1.0,
            owned={"Paper": {"slot": "6", "fields_off": []}},
            tracks=self.track([], [("Paper", "Pine Tree", 1)], [])))
        self.assertEqual(core.problems(cfg, ROUTES), [])
        e, logs, _ = engine(g, cfg)
        self.assertTrue(e.tend())
        self.assertEqual(e.garden["cycles"][1]["planter"], "Paper")
        self.assertEqual(e.garden["next"], [0, 1, 0])

    def test_levels_come_from_the_buff_bar(self):
        g = Told()
        e, _, _ = engine(g, config())
        e.read_nectar()                     # no icons at all changes nothing
        self.assertEqual(planters.level(e.garden, "Satisfying", g.clock()), 0)
        g.pics = [(hud.Needle.solid(12, 19, hud.NECTAR["Satisfying"]), 300, 55)]
        e.read_nectar()
        self.assertAlmostEqual(planters.level(e.garden, "Satisfying", g.clock()), 50, delta=3)


class Moving(unittest.TestCase):
    def test_flight_keeps_its_seconds(self):
        route = {"speed": 20, "seconds": 9, "events": [
            [0, "w", True], [2, "w", False], [2, "e", True], [2.1, "e", False], [2.5, "w", True],
            [5, "space", True], [5.1, "space", False], [7, "w", False]]}
        for name, seconds in (("Rose (Cannon)", 2.6), ("Rose", 0)):
            steps = paths.from_route(name, route).steps
            timed = sum(s.length for s in steps if not s.by_distance)
            studs = sum(s.length for s in steps if s.by_distance)
            self.assertAlmostEqual(studs, 20 * (6.5 - seconds), 3)
            self.assertGreaterEqual(timed, seconds)

    def test_auto_pattern_and_balloon(self):
        self.assertEqual(patterns.resolve("Auto", "Petal Wand", "Blue"), "Petal Bowl")
        self.assertEqual(patterns.resolve("Auto", "Any other", "Red"), "Corner Weave")
        self.assertEqual(patterns.resolve("Orbit", "Petal Wand", "Red"), "Orbit")
        for tool in patterns.TOOLS:
            self.assertIn(patterns.resolve("Auto", tool, "Blue"), patterns.SHAPES)
        g, cfg = Told(), config(balloon=core.BALLOON[2])
        g.shown = lambda: [("hiveballoon", 1100, 500)] if g.t >= 30 else []
        e, _, _ = engine(g, cfg)
        e._button = lambda: True
        e._balloon()
        self.assertTrue(30 <= e.active < 34, e.active)


class Honey(unittest.TestCase):
    def test_reading_rate_and_picture(self):
        self.assertEqual(history.read_honey(["Honey", "1,234,567"]), 1234567)
        self.assertEqual(history.read_honey(["1.5B"]), 1.5e9)
        self.assertIsNone(history.read_honey(["Honey"]))
        self.assertFalse(history.agree(100, 1000) or history.agree(None, 5))
        points = [[0, 100], [1800, 600], [2700, 50], [3600, 550]]
        self.assertEqual(history.per_hour(points), 1000)
        self.assertEqual(history.short(1.234e9), "1.23B")
        self.assertTrue(history.picture(points).png().startswith(b"\x89PNG"))
        self.assertIsNone(history.picture([]))
        self.assertEqual(history.clean([[1, 2], "x", None, [3]]), [[1.0, 2.0]])


class Whole(unittest.TestCase):
    def test_app_wiring(self):
        with tempfile.TemporaryDirectory() as d:
            game = Told(lambda g: [("12,500", 0.35, 0.03)])
            app = Controller(d, io=game, hotkeys=False)
            try:
                app.reader.close()
                app.reader = game
                app._honey()
                self.assertEqual(app.store.honey[0][1], 12500)
                self.assertEqual(len(app.honey()), 1)
                app.set_plan("tracks", [[{"planter": "Plastic", "field": "Rose", "hours": 2}], [], []])
                with self.assertRaises(Refused):
                    app.set_plan("tracks", [[{"planter": "Plastic", "field": "Moon", "hours": 2}], [], []])
                with self.assertRaises(Refused):
                    app.roll()
                app.set_value("relay", "key", "private words")
                self.assertNotIn("private words", json.dumps(app.store.preset()))
                json.dumps([app.state(), app.config()])
            finally:
                app.close()

    def test_a_broken_reader_leaves_gathering_on(self):
        class Broken(Told):
            def read(self, frame, grow=1):
                raise NoReader("gone")
        g, cfg = Broken(), config()
        cfg["bosses"] = [core.new_row("bosses", enabled=True, boss="X", route="Pine Tree", every=1.0)]
        e, logs, _ = engine(g, cfg)
        g.hooks.append(lambda game: game.t > 300 and e.stop())
        e.run()
        self.assertGreater(e.stats["trips"], 0, logs)
        self.assertEqual(g.down, set())


if __name__ == "__main__":
    unittest.main()
