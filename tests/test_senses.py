"""What the macro reads from the game's own interface, and what it does about it."""
import functools
import json
import os
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.dirname(HERE)]
from diamondbee import core, hud, judge, planters, tokens  # noqa: E402
from diamondbee.app import Controller, Refused  # noqa: E402
from diamondbee.engine import Lost  # noqa: E402
from diamondbee.senses import Died, seconds_in  # noqa: E402
from test_diamondbee import FakeGame, ROUTES, SIZE, config, run  # noqa: E402
from test_extras import Told, engine  # noqa: E402

W, H = SIZE


@functools.lru_cache(None)
def strip(colour, w, h):
    """A plain rectangle to draw, with every point (a Needle keeps only some)."""
    n = hud.Needle(w, h, [])
    n.points = [(x, y, hud.rgb(colour)) for y in range(h) for x in range(w)]
    return n


def number(n):
    """The number on a haste icon, drawn the way the game shows it."""
    needle = hud.Needle(24, 14, [])
    needle.points = [(2 * i, 2 * j, hud.rgb(0xF3F3F3 if c == "#" else 0x101010))
                     for j, row in enumerate(hud.STACKS[n].split("/")) for i, c in enumerate(row) if c != "."]
    return needle


class Reading(unittest.TestCase):
    def see(self, *pics):
        g = FakeGame()
        g.pics = list(pics)
        return hud.Hud(g)

    def test_haste_and_speed(self):
        self.assertEqual(self.see().speed(), (0.0, 1.0))
        haste = [(strip(0xF0F0F0, 38, 1), 0, 73)]
        self.assertEqual(self.see(*haste).speed(), (0.0, 1.1))
        three = self.see(*haste, ("digit/3", 28, 60))
        self.assertAlmostEqual(three.speed()[1], 1.3)
        self.assertEqual(three.buffs()["Haste"], 3)
        self.assertAlmostEqual(self.see(*haste, ("oil", 76, 74)).speed()[1], 1.32)

    def test_every_haste_number(self):
        for n in range(2, 11):
            h = self.see((strip(0xF0F0F0, 38, 2), 76, 73), (number(n), 90, 59))
            self.assertAlmostEqual(h.speed()[1], 1 + n / 10, msg=n)

    def test_bear_morphs_add_to_the_speed(self):
        for bear in hud.BEARS:
            h = self.see(("bear" + bear, 88, 74))
            self.assertEqual(h.speed(), (4.0, 1.0), bear)
            self.assertIn(bear.capitalize() + " Bear Morph", h.buffs())

    def test_melody_is_not_haste_and_a_sliding_icon_keeps_the_number(self):
        note = [(strip(0xF0F0F0, 38, 2), 0, 73), (strip(0x242424, 8, 8), 4, 60)]
        self.assertEqual(self.see(*note).speed(), (0.0, 1.0))
        h = self.see((strip(0xF0F0F0, 38, 2), 76, 73), (number(4), 90, 59))
        self.assertAlmostEqual(h.speed()[1], 1.4)
        h.io.pics = [(strip(0xF0F0F0, 38, 2), 60, 73)]
        self.assertAlmostEqual(h.speed()[1], 1.4)
        h.io.pics = []
        self.assertEqual(h.speed(), (0.0, 1.0))

    def test_buffs(self):
        got = self.see((strip(0x22FF06, 38, 1), 76, 74), (strip(0x8DE4F3, 38, 1), 152, 74)).buffs()
        self.assertEqual(got, {"Focus": 1, "Baby Love": 1})
        self.assertEqual(self.see(("blessingx100", 200, 60)).buffs(), {"Balloon Blessing": 100})

    def test_boosted_fields(self):
        cell = 76
        back = strip(0xCCB84E, 38, 38)
        self.assertEqual(self.see((back, cell, 36), ("boost/pinetree1", cell + 8, 45)).boosted(),
                         {"Pine Tree": "booster"})
        self.assertEqual(self.see().boosted(), {})

    def test_messages_boxes_and_menus(self):
        self.assertEqual(self.see(("ladybug", 1000, 500)).said("rhino", "ladybug"), "ladybug")
        self.assertIsNone(self.see().said("rhino", "ladybug"))
        self.assertEqual(self.see(("passcooldown", 600, 40)).dispenser(), "cooldown")
        self.assertEqual(self.see(("passfull", 600, 40)).dispenser(), "full")
        self.assertTrue(self.see(("disconnected", W // 2 + 5, H // 2 + 5)).disconnected())
        self.assertFalse(self.see().disconnected())
        self.assertIsNone(self.see().yes())
        self.assertAlmostEqual(self.see(("yes", 500, 380)).yes()[1], (380 + 7.5) / H)
        self.assertIsNone(self.see().amulets())
        self.assertEqual(self.see(("loading", 600, 40)).loading(), "loading")
        self.assertEqual(self.see(("science", 600, 60)).loading(), "loaded")
        self.assertTrue(self.see(("shiftlock", 10, H - 40)).locked())
        self.assertTrue(self.see(("questlog", 64, 100)).tab("quests")["open"])

    def test_health_and_growth(self):
        half = [(strip(0x1FE744, 40, 8), 600, 200), (strip(0x6B131A, 40, 8), 640, 200)]
        self.assertEqual(self.see(*half).health(), [50.0])
        self.assertEqual(self.see().health(), [])
        grown = [(strip(0x86D570, 75, 6), 600, 200), (strip(0x567848, 25, 6), 675, 200)]
        self.assertEqual(self.see(*grown).growth(), 75.0)

    def test_nothing_is_known_without_a_window(self):
        g = FakeGame()
        g.open = False
        h = hud.Hud(g)
        self.assertFalse(h.ready)
        self.assertEqual((h.bag(), h.buffs(), h.speed(), h.boosted()), (None, None, (0.0, 1.0), None))
        self.assertEqual(h.report(), [("Roblox", "Not open")])
        g.open = True
        self.assertEqual(dict(h.report())["Game's top bar"], "Found")
        self.assertFalse(h.small())

    def test_waiting_times(self):
        for text, want in (("Ready in 1:02:03", 3723), ("4:05", 245), ("1h 2m", 3720), ("45s", 45),
                           ("Use the machine", None)):
            self.assertEqual(seconds_in(text), want, text)


class Acting(unittest.TestCase):
    def test_haste_does_not_make_it_overshoot(self):
        for haste in (True, False):
            g, cfg = Told(), config(haste=haste)
            g.speed = 28 * 1.3
            g.pics = [(strip(0xF0F0F0, 38, 1), 0, 73), ("digit/3", 28, 60)]
            e, _, _ = engine(g, cfg)
            e.travel("Pine Tree")
            off = abs(g.z - 100)
            self.assertTrue(off < 4 if haste else off > 20, off)

    def test_bear_morph_and_haste_that_come_and_go_on_the_way(self):
        g, cfg = Told(), config()
        bear, haste = [("bearpolar", 88, 74)], [(strip(0xF0F0F0, 38, 2), 0, 73), (number(5), 14, 59)]

        def change(game):
            part = int(game.t / 0.9) % 3
            game.pics = [[], bear, bear + haste][part]
            game.speed = [28, 32, 32 * 1.5][part]
        g.hooks.append(change)
        e, _, _ = engine(g, cfg)
        e.travel("Pine Tree")
        self.assertLess(abs(g.z - 100), 6)

    def test_a_single_odd_look_does_not_change_the_speed(self):
        g = FakeGame()
        e, _, _ = engine(g, config())
        looks = iter([(0.0, 1.0)] * 3 + [(0.0, 2.0)] + [(0.0, 1.0)] * 3 + [(4.0, 1.3)] * 50)
        e.hud.speed, seen = lambda: next(looks), set()
        for _ in range(40):
            e.wait(0.05)
            seen.add(e.faster)
        self.assertEqual(seen, {(0.0, 1.0), (4.0, 1.3)})

    def test_dying_starts_over_and_the_run_goes_on(self):
        g, cfg = FakeGame(), config()
        g.shown = lambda: [("died", 1000, 500)] if 30 < g.t < 33 else []
        e, _, logs = run(g, cfg, 0.1)
        self.assertEqual(e.stats["deaths"], 1, logs)
        self.assertGreater(e.stats["trips"], 1)
        self.assertEqual(g.down, set())

    def test_dying_on_the_way_ends_the_walk(self):
        g = Told()
        g.pics = [("died", 1000, 500)]
        e, _, _ = engine(g, config())
        with self.assertRaises(Died):
            e.wait(3)

    def test_a_lost_connection_is_noticed(self):
        g = Told()
        e, _, _ = engine(g, config())
        e.wait(5)
        g.pics = [("disconnected", W // 2 + 5, H // 2 + 5)]
        with self.assertRaises(Lost):
            e.wait(5)
        g = Told(lambda game: [("You were kicked. Error Code: 267", 0.5, 0.5)])
        g.pics = [(strip(0x393B3D, 300, 200), W // 2 - 150, H // 2 - 100)]
        e, _, _ = engine(g, config())
        with self.assertRaisesRegex(Lost, "267"):
            e.wait(5)

    def test_unexpected_question_gets_a_no(self):
        g = Told()
        g.shown = lambda: [] if g.clicks else [("yes", 500, 380), ("no", 700, 380)]
        e, logs, _ = engine(g, config())
        e.phase = "travelling"
        e.wait(5)
        self.assertEqual(len(g.clicks), 1)
        self.assertGreater(g.clicks[0][0], 0.54)

    def trip(self, shown=(), words=(), e_shows=True, **kw):
        g, cfg = Told(lambda game: list(words) if game.hidden else []), config()
        cfg["collect"] = [core.new_row("collect", enabled=True, name="Glue", route="Wealth Clock",
                                       every=600.0, **kw)]
        g.shown = lambda: list(shown) if g.hidden else []
        e, logs, _ = engine(g, cfg)
        e._button = lambda: e_shows
        e.errand("collect", e.cfg["collect"][0])
        return e, g, logs, e._waits([("collect", e.cfg["collect"][0])])[0][0]

    def test_dispenser_on_cooldown_is_not_marked_done(self):
        e, _, logs, left = self.trip([("passcooldown", 600, 40)], [("12:30", 0.5, 0.05)])
        self.assertEqual(e.stats["errands"], 0)
        self.assertAlmostEqual(left, 755, delta=60)
        e, _, _, left = self.trip()
        self.assertEqual(e.stats["errands"], 1)
        self.assertGreater(left, 35000)

    def test_no_button_is_tried_twice_then_later(self):
        e, g, logs, left = self.trip(e_shows=False)
        self.assertEqual(e.stats["errands"], 0)
        self.assertTrue(any("Trying once more" in t for t in logs))
        self.assertLess(left, 901)

    def garden(self, **kw):
        g, cfg = Told(), config()
        cfg["planner"] = planters.clean_plan(dict(
            planters.blank_plan(), auto=True, manual=True, loot=1.0,
            owned={"Paper": {"slot": "6", "fields_off": []}},
            tracks=[[{"planter": "Paper", "field": "Pine Tree", "hours": 1}], [], []]))
        e, logs, _ = engine(g, cfg)
        e._button = lambda: not g.hidden
        return g, e, logs

    def test_full_planter_slots_are_not_counted_as_planted(self):
        g, e, logs = self.garden()
        g.pics = [("3planters", 1000, 500)]
        self.assertTrue(e.tend())
        self.assertEqual(e.garden["cycles"], [None] * 3)
        self.assertFalse(e.tend())
        g.pics, e.no_plant = [], 0.0
        self.assertTrue(e.tend())
        self.assertEqual(e.garden["cycles"][0]["planter"], "Paper")

    def test_growing_planter_is_left_there(self):
        g, e, logs = self.garden()
        e.tend()
        c = e.garden["cycles"][0]
        c["grown"], g.hidden = c["hours"], 0.0
        g.pics = [("yes", 500, 380), ("no", 700, 380),
                  (strip(0x86D570, 50, 6), 600, 200), (strip(0x567848, 50, 6), 650, 200)]
        e.tend()
        self.assertIs(e.garden["cycles"][0], c)
        self.assertGreater(g.clicks[-1][0], 0.54, "it must press No")
        self.assertLess(c["grown"], c["hours"])

    def test_bug_ends_when_the_game_says_so(self):
        for seen, kills in ((True, 1), (False, 0)):
            g, cfg = Told(), config()
            cfg["bugs"] = [core.new_row("bugs", enabled=True, name="Ladybug", route="Pine Tree",
                                        every=60.0, fight=60.0, loot=1.0)]
            g.shown = lambda: [("ladybug", 1000, 500)] if seen and g.clicking and g.t > 15 else []
            e, logs, _ = engine(g, cfg)
            e.errand("bugs", e.cfg["bugs"][0])
            self.assertEqual((e.stats.get("kills", 0), e.stats["errands"]), (kills, kills), logs)
            left = e._waits([("bugs", e.cfg["bugs"][0])])[0][0]
            self.assertTrue(left > 2000 if seen else left <= 300, left)

    def dice(self, boosted_after, **kw):
        g, cfg = Told(), config()
        cfg["boosts"] = [core.new_row("boosts", enabled=True, name="Field Dice", slot="4", every=600,
                                      until="Pine Tree", limit=20, **kw)]
        thrown = lambda: sum(k == "4" for _, k in g.presses)
        g.shown = lambda: [(strip(0xCCB84E, 38, 38), 76, 36), ("boost/pinetree1", 84, 45)] \
            if thrown() >= boosted_after else []
        e, logs, _ = engine(g, cfg)
        e.phase = "gathering"
        cfg["boosts"][0]["gathering"] = e.cfg["boosts"][0]["gathering"] = True
        e.wait(60)
        return thrown(), logs, e.cfg["boosts"][0]["enabled"]

    def test_dice_are_thrown_until_the_field_is_boosted(self):
        thrown, logs, on = self.dice(2)
        self.assertEqual((thrown, on), (2, True), logs)

    def test_dice_stop_when_nothing_happens(self):
        thrown, logs, on = self.dice(99)
        self.assertEqual((thrown, on), (3, False), logs)

    def test_boosted_field_goes_first(self):
        routes = dict(ROUTES, Rose=ROUTES["Pine Tree"])
        g, cfg = FakeGame(), config()
        cfg["fields"] = [core.new_row("fields", name=n, route=n, enabled=True, back="Reset", minutes=0.2)
                         for n in ("Rose", "Pine Tree")]
        e, logs, _ = engine_plain(g, cfg, routes)
        e.boosted = {"Pine Tree": "booster"}
        e.next_look["buffs"] = 1e9
        e._cycle()
        self.assertEqual(list(e.stats["fields"]), ["Pine Tree"])


def engine_plain(g, cfg, routes):
    from diamondbee.engine import Engine
    logs = []
    e = Engine(g, cfg, routes, log=logs.append)
    e._mark, e.at_spawn = g.now(), True
    return e, logs, None


class OldSettings(unittest.TestCase):
    OLD = {"settings": {"balloon_extra": 20, "balloon_every": 0, "sprinkler_rgb": "#112233", "load_wait": 60,
                        "move_speed": 33.35, "hive": "Blue"},
           "bag": {"x0": 0.1}, "spots": {"yes": [0.5, 0.5]}, "nectar": {},
           "collect": [{"name": "Match", "board": "4 x 4", "chances": 8}]}

    def test_moved_over_with_a_copy_kept(self):
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "config.json")
            with open(path, "w", encoding="utf-8") as fh:
                json.dump(self.OLD, fh)
            for _ in range(2):
                store = core.Store(d)
            self.assertEqual(store.cfg["settings"]["move_speed"], 33.35)
            self.assertEqual(store.cfg["settings"]["balloon"], "Every time")
            self.assertEqual(store.cfg["collect"][0]["board"], "Yes")
            self.assertFalse(core.OLD & set(store.cfg) or core.OLD_SETTINGS & set(store.cfg["settings"]))
            with open(path + ".before-automatic", encoding="utf-8") as fh:
                self.assertEqual(json.load(fh), self.OLD)

    def test_new_settings_leave_no_copy(self):
        self.assertFalse(core.outdated(core.defaults()))


class Page(unittest.TestCase):
    def test_start_and_join_need_no_open_game(self):
        with tempfile.TemporaryDirectory() as d:
            game = Told()
            game.open, game.open_url = False, game.urls.append
            app = Controller(d, io=game, hotkeys=False)
            try:
                app.reader.close()
                app.set_value("settings", "private_server", "https://example.com/x")
                with self.assertRaisesRegex(Refused, "private server link"):
                    app.join()
                app.start()
                self.assertIn("private server link", " ".join(app.state()["notice"]["lines"]))
                app.set_value("settings", "private_server", "")
                app.start()                     # no hive slot yet: claiming finds it
                app.thread.join(20)
                self.assertEqual(len(game.urls), 3)
                app.set_value("settings", "auto_join", False)
                app.set_value("settings", "hive_slot", 3)
                app.start()
                self.assertIn("first", " ".join(app.state()["notice"]["lines"]))
                self.assertEqual(len(game.urls), 3)
            finally:
                app.close()

    def test_look_bee_and_things(self):
        with tempfile.TemporaryDirectory() as d:
            game = Told(lambda g: [("Gifted Tabby Bee", 0.5, 0.3), ("Level 14", 0.5, 0.4), ("Bond: 1.2M / 3M", 0.5, 0.5)])
            app = Controller(d, io=game, hotkeys=False)
            try:
                app.reader.close()
                app.reader = game
                seen = dict(app.look())
                self.assertEqual((seen["Game's top bar"], seen["Backpack"]), ("Found", "0%"))
                self.assertEqual(game.presses + game.clicks, [])
                self.assertEqual(app.read_bee(), {"Bee": "Gifted Tabby Bee", "Level": "14", "Bond": "1.2M / 3M"})
                game.words = lambda g: [("Pine Tree Field", 0.5, 0.5)]
                with self.assertRaises(Refused):
                    app.read_bee()
                rid = app.edit_list("tokens", "add Falling coconut")
                row = next(r for r in app.store.cfg["tokens"] if r["id"] == rid)
                self.assertEqual((row["name"], row["dwell"]), ("Falling coconut", 2.0))
                names = lambda: [r["name"] for r in app.store.cfg["tokens"]]
                self.assertEqual(names().index("Falling coconut"), 15)          # after the main ones
                for to, want in (("0", 0), ("3", 3), ("999", len(names()) - 1)):
                    self.assertEqual(app.edit_list("tokens", "to " + to, rid), rid)
                    self.assertEqual(names().index("Falling coconut"), want)
                with self.assertRaises(Refused):
                    app.edit_list("tokens", "to -1", rid)
                with self.assertRaises(Refused):
                    app.edit_list("tokens", "add nonsense")
                json.dumps([app.state(), app.config()])
            finally:
                app.close()

    def test_an_empty_bee_card_reads_as_nothing(self):
        self.assertEqual(judge.bee(["Shop", "Cost 5"]), {})


if __name__ == "__main__":
    unittest.main()
