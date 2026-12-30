"""Auto Progression: the gear picker, counting bees, and what a run chooses by itself."""
import copy
import os
import random
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from diamondbee import atlas, autopilot, comb, core, progress, win  # noqa: E402
from diamondbee.app import Controller, Refused  # noqa: E402
from diamondbee.engine import Engine  # noqa: E402
from test_diamondbee import straight  # noqa: E402
from test_extras import Told, quest  # noqa: E402

ROUTES = {n: {"seconds": 1} for n in atlas.NAMES}


def hive(bees, wall=(200, 200, 205), covered=()):
    """A picture of a hive with this many bees, seen from the front."""
    w, h, wide, tall = 1280, 684, 190, 33.0
    d = bytearray(bytes((wall[2], wall[1], wall[0], 255)) * (w * h))
    left, floor = w / 2 - wide / 2, 385
    side = wide / 8

    def dot(x, y, c):
        if 0 <= x < w and 0 <= y < h:
            i = (y * w + x) * 4
            d[i:i + 3] = bytes((c[2], c[1], c[0]))
    rng = random.Random(bees)
    for n in range(bees):
        c, r = n % 5, n // 5
        if n in covered:
            continue
        cx, cy = left + side * (1 + 1.5 * c), floor - tall * (r + 0.5 + c % 2 / 2)
        face = rng.choice([(180, 160, 230), (70, 220, 220), (250, 250, 250), (90, 180, 60), (240, 220, 60)])
        for y in range(int(cy - tall / 2) - 1, int(cy + tall / 2) + 2):
            for x in range(int(cx - side) - 1, int(cx + side) + 2):
                u, v = abs(x - cx) / side, abs(y - cy) / (tall / 2)
                edge = max(v, u + v / 2)
                if edge <= 1.05:
                    dot(x, y, (235, 160, 20) if edge > 0.84 else face)
    return win.Frame(w, h, bytes(d))


class Comb(unittest.TestCase):
    def test_counts_or_says_nothing(self):
        right = 0
        for bees in (17, 23, 25, 30, 34, 38, 41, 45, 47, 50):
            said = comb.look(hive(bees))
            self.assertIn(said, (bees, None))
            right += said == bees
        self.assertGreaterEqual(right, 6)

    def test_bees_in_the_way(self):
        for hidden in ((7, 12, 13), (20, 21, 26, 27, 31)):
            self.assertIn(comb.look(hive(50, covered=hidden)), (50, None))

    def test_no_hive_no_number(self):
        self.assertIsNone(comb.look(None))
        for colour in ((60, 140, 60), (230, 165, 30), (0, 0, 0)):
            self.assertIsNone(comb.look(win.Frame(1280, 684, bytes((colour[2], colour[1], colour[0], 255)) * (1280 * 684))))


class Gear(unittest.TestCase):
    def test_every_piece_can_be_picked_and_read_back(self):
        listed = set()
        for kind, *groups in progress.GEAR:
            for group in groups:
                for choice in group:
                    listed.add(choice)
                    done = progress.set_gear([], kind, choice)
                    self.assertEqual(progress.best_gear(done)[kind], choice)
                    self.assertEqual(progress.best_gear(progress.set_gear(done, kind, ""))[kind], "")
        self.assertEqual(listed, {s.id for s in progress.STEPS if s.kind == "gear"} | set(progress.OTHER))
        self.assertFalse(progress.IDS & set(progress.OTHER))

    def test_every_item_is_offered_whatever_the_colour(self):
        count = {"Tool": 20, "Backpack": 12, "Mask or hat": 12, "Boots": 5, "Belt": 6, "Left guard": 6, "Right guard": 6,
                 "Glider": 2, "Sprinkler": 5, "Best planter": 15, "Star amulet": 5}        # clay planters: each, and both
        for colour in progress.COLOURS:
            cfg = core.defaults()
            cfg["progress"]["colour"] = colour
            self.assertEqual({g["kind"]: len(g["choices"]) for g in progress.view(cfg)["gear"]}, count)

    def test_guards_are_picked_apart(self):
        done = progress.set_gear(progress.set_gear([], "Left guard", "riley"), "Right guard", "guard1")
        best = progress.best_gear(done)
        self.assertEqual((best["Left guard"], best["Right guard"]), ("riley", "guard1"))
        self.assertIn("guard_red", done)
        self.assertNotIn("guard2", done)
        old = progress.best_gear(["guard_red", "guard_blue", "guard1", "guard2"])       # saved before they were apart
        self.assertEqual((old["Left guard"], old["Right guard"]), ("guard2", "guard1"))

    def test_things_the_plan_skips(self):
        done = progress.set_gear([], "Tool", "spark_staff")
        self.assertLessEqual({"vacuum", "pulsar", "wand", "quests1"}, set(done))
        self.assertFalse({"clippers", "golden_rake", "dipper"} & set(done))
        self.assertEqual(progress.clean_done(done + ["nonsense"]), done)
        self.assertIn("wand", progress.set_gear([], "Tool", "red_scythe"))
        cfg = core.defaults()
        cfg["progress_done"] = ["wand"]                 # ticked in the list, where the two are one step
        tool = progress.view(cfg)["gear"][0]
        self.assertEqual(tool["best"], "wand")
        self.assertIn(["wand", "Bubble Wand or Scythe"], tool["choices"])
        self.assertNotIn("helmet", progress.set_gear([], "Mask or hat", "bbm"))

    def test_what_comes_before_counts_as_had(self):
        done = progress.set_gear(["tabby"], "Tool", "dipper")
        self.assertLessEqual({"tabby", "rake", "vacuum", "pulsar", "dipper", "quests1"}, set(done))
        self.assertNotIn("petal_wand", done)
        done = progress.set_gear(done, "Tool", "pulsar")            # picked too much at first
        self.assertNotIn("dipper", done)
        self.assertNotIn("guard1", progress.set_gear([], "Left guard", "guard2"))
        self.assertNotIn("mask3", progress.set_gear([], "Mask or hat", "mask_demon"))
        self.assertIn("gift40", progress.set_gear([], "Star amulet", "ssa"))
        self.assertIsNone(progress.set_gear([], "Tool", "boots1"))
        self.assertIsNone(progress.set_gear([], "Shoes", ""))

    def test_place_in_the_quest_lines(self):
        scan = {"quests": [quest("Spring Out Of The Mountain (30)", giver="Spirit Bear"),
                           quest("Ultimate Ant Annihilation 5", giver="Panda Bear"),
                           quest("Riley Bee's Honeyday Candles", giver="Riley Bee")]}
        self.assertEqual(progress.places(scan), {"Spirit Bear": 30, "Panda Bear": 27})
        self.assertEqual(progress.least_bees(scan), 35)
        self.assertEqual(progress.least_bees(None), 0)


class Choosing(unittest.TestCase):
    def cfg(self, bees=30, colour="Blue", **owned):
        cfg = core.defaults()
        cfg["settings"]["bees"] = bees
        cfg["progress"].update(auto=True, colour=colour)
        cfg["planner"]["owned"] = {p: {"slot": s, "fields_off": []} for p, s in owned.items()}
        return cfg

    def test_field_fits_the_hive(self):
        for bees, colour, field in ((3, "Blue", "Blue Flower"), (8, "Blue", "Bamboo"), (30, "Blue", "Pine Tree"),
                                    (30, "Red", "Rose"), (12, "White", "Pineapple Patch")):
            run, told = autopilot.apply(self.cfg(bees, colour), ROUTES)
            self.assertEqual([f["name"] for f in run["fields"] if f["enabled"]], [field])
            self.assertIn(field, told[0])
            self.assertEqual(core.problems(run, ROUTES), [])

    def test_your_own_settings_stay(self):
        cfg = self.cfg(Plastic="6")
        before = copy.deepcopy(cfg)
        autopilot.apply(cfg, ROUTES)
        self.assertEqual(cfg, before)

    def test_never_spends(self):
        cfg = self.cfg(Plastic="6", Paper="5")
        run = autopilot.apply(cfg, ROUTES)[0]
        self.assertEqual(list(run["planner"]["owned"]), ["Plastic"])
        self.assertTrue(run["planner"]["auto"])
        self.assertFalse(run["progress"]["craft"] or run["quests"]["turn_in"])
        self.assertFalse([t for t in run["crafts"] + run["bosses"] if t["enabled"]])
        self.assertFalse([t for t in run["collect"] if t["enabled"] and t.get("confirm")])

    def test_shut_fields_get_no_planter(self):
        run = autopilot.apply(self.cfg(16, Plastic="6"), ROUTES)[0]
        self.assertLessEqual({"Coconut", "Pepper Patch", "Mountain Top"}, set(run["planner"]["fields_off"]))

    def test_no_planter_ticked_leaves_them_off(self):
        run, told = autopilot.apply(self.cfg(), ROUTES)
        self.assertFalse(run["planner"]["auto"])
        self.assertTrue(any("My planters" in t for t in told))


class Running(unittest.TestCase):
    def engine(self, seen, bees=20):
        own = core.defaults()
        own["settings"]["bees"] = bees
        own["progress"]["auto"] = True
        game, said, told = Told(), [], []
        game.frame = lambda out_w=None: seen
        e = Engine(game, autopilot.apply(own, ROUTES)[0], ROUTES, log=said.append, event=lambda k, t: told.append((k, t)))
        e.own = own
        return e, said, told

    def test_counts_and_chooses_again(self):
        e, said, told = self.engine(hive(50), 8)
        self.assertEqual([f["name"] for f in e.cfg["fields"] if f["enabled"]], ["Bamboo"])
        e.count_bees()
        self.assertEqual(told, [("bees", "50")])
        self.assertEqual(e.set["bees"], 50)
        self.assertEqual([f["name"] for f in e.cfg["fields"] if f["enabled"]], ["Pine Tree"])
        self.assertIs(e.plan, e.cfg["planner"])
        self.assertEqual((e.yaw % 8, e.pitch), (0, 0))

    def test_not_sure_keeps_your_number(self):
        e, said, told = self.engine(hive(0))
        e.count_bees()
        self.assertEqual((told, e.set["bees"]), ([], 20))
        self.assertTrue(any("could not be counted" in t for t in said))
        self.assertEqual((e.yaw % 8, e.pitch), (0, 0))

    def test_a_whole_run(self):
        """Start: the hive is counted, then the quests are read, then it gathers where the plan says."""
        routes = {n: straight("w", 100) for n in ("Pine Tree", "Bamboo", "Sunflower", "Pineapple Patch", "Strawberry")}
        e, said, told = self.engine(hive(50), 8)
        e.routes, e.reader, order = routes, e.io, []
        e._claim_if_none = lambda: None
        e.own["progress_done"] = e.cfg["progress_done"] = [s.id for s in progress.STEPS][:-12]
        count, gather = e.count_bees, e.gather
        e.count_bees = lambda: (order.append("hive"), count())
        e._read_list = lambda tab, *a: (order.append(tab), ([], [], []))[1]
        e.gather = lambda row: (order.append(row["name"]), gather(dict(row, minutes=0.3)), len(order) > 5 and e.stop())
        e.run()
        self.assertEqual(order[:3], ["hive", "quests", "items"])
        self.assertIn("Pine Tree", order[3:])
        self.assertTrue(any(t.startswith("Next: ") for t in said), said)

    def test_app_wiring(self):
        with tempfile.TemporaryDirectory() as d:
            c = Controller(d, io=Told(), hotkeys=False)
            c.set_gear("Tool", "bubble_wand")
            c.set_step("wand", False)
            self.assertEqual(progress.best_gear(c.store.cfg["progress_done"])["Tool"], "pulsar")
            c.set_gear("Tool", "dipper")
            self.assertEqual({g["kind"]: g["best"] for g in c.config()["progress"]["gear"]}["Tool"], "dipper")
            with self.assertRaises(Refused):
                c.set_gear("Tool", "nothing")
            self.assertEqual(c.config()["progress"]["doing"], [])
            c.store.cfg["progress"]["auto"] = True
            self.assertTrue(c.config()["progress"]["doing"])
            c._event("bees", "41")
            self.assertEqual(c.store.cfg["settings"]["bees"], 41)


class OnFoot(unittest.TestCase):
    """Disable Red Cannon, for accounts that have not unlocked it."""

    def test_no_path_left_uses_the_cannon_and_every_field_can_be_reached(self):
        routes = core.on_foot(core.defaults(), atlas.book({"Rose (Cannon)": {"steps": []}, "Mine": {"steps": []}}))[1]
        self.assertIn("Mine", routes)
        self.assertNotIn("Rose (Cannon)", routes)
        for name, route in routes.items():
            if atlas.built_in(route) and name not in (atlas.JOIN, progress.TENT):
                self.assertNotIn("cannon", [kind for kind, _ in atlas.build(route["map"], 3, 25, 28.0)], name)
        for field in core.GAME_FIELDS:
            for name in (field, field + " (Planter)", field + core.HOME):
                self.assertIn(name, routes)
        gone = {atlas.plain_name(n) for n in atlas.NAMES} - {atlas.plain_name(n) for n in routes}
        self.assertEqual(gone, {"Gummy Beacon", "Robo Party De-level", "Royal Jelly Dispenser"})

    def test_a_run_walks_whatever_was_chosen(self):
        cfg = core.defaults()
        cfg["settings"]["trips_by"] = "Cannon"
        for f in cfg["fields"]:
            f["way"] = "Glider"
        cfg["collect"].append(core.new_row("collect", name="Royal Jelly Dispenser", route="Royal Jelly Dispenser"))
        for t in cfg["collect"]:
            t["enabled"] = t["name"] in ("Wealth Clock", "Royal Jelly Dispenser")
        run, routes, lost = core.on_foot(cfg, atlas.book({}))
        self.assertEqual(lost, ["Royal Jelly Dispenser"])
        self.assertEqual([t["name"] for t in run["collect"] if t["enabled"]], ["Wealth Clock"])
        self.assertEqual(core.problems(run, routes), [])
        self.assertEqual({core.route_there(f) for f in run["fields"]}, {f["name"] for f in cfg["fields"]})
        self.assertEqual(cfg["fields"][0]["way"], "Glider")             # your own setting stays
        e = Engine(Told(), run, routes)
        self.assertEqual(e.way("Wealth Clock"), "Wealth Clock")

    def test_your_own_recording_still_counts(self):
        cfg = core.defaults()
        cfg["collect"].append(core.new_row("collect", name="Royal Jelly Dispenser", route="Royal Jelly Dispenser", enabled=True))
        self.assertEqual(core.on_foot(cfg, atlas.book({}))[2], ["Royal Jelly Dispenser"])
        self.assertEqual(core.on_foot(cfg, atlas.book({"Royal Jelly Dispenser": {"steps": []}}))[2], [])

    def test_the_switch(self):
        with tempfile.TemporaryDirectory() as d:
            c = Controller(d, io=Told(), hotkeys=False)
            c.store.cfg["fields"][0]["way"] = "Cannon"
            self.assertIn("Pine Tree (Cannon)", c._on_foot()[1])
            c.store.cfg["settings"]["no_cannon"] = True
            with self.assertRaises(Refused):
                c.test_route("Pine Tree (Cannon)")
            for auto in (False, True):
                c.store.cfg["progress"]["auto"] = auto
                self.assertEqual({f["way"] for f in c._for_run()[0]["fields"]}, {"Walk"})

    def test_the_slot_from_settings_is_used_without_looking_for_the_cannon(self):
        for off, looked in ((True, 0), (False, 1)):
            cfg = core.defaults()
            cfg["settings"].update(no_cannon=off, hive_slot=4)
            e, seen = Engine(Told(), cfg, atlas.book({})), []
            e.find_hive, e.face, e.follow, e._check = True, lambda: None, lambda path: None, lambda key: None
            e._learn_slot = lambda: seen.append(1)
            e.play_map("Pine Tree")
            self.assertEqual(len(seen), looked)


if __name__ == "__main__":
    unittest.main()
