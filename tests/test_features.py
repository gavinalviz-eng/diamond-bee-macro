"""Drift, sticking, linked trips, nectar goals, Memory Match and Discord commands."""
import json
import math
import os
import random
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.dirname(HERE)]
from diamondbee import atlas, core, memory, patterns, planters, remote, vision  # noqa: E402
from diamondbee.app import Controller, Refused  # noqa: E402
from diamondbee.engine import Engine, Snagged, due  # noqa: E402
from test_diamondbee import FakeGame, ROUTES, config, run, straight  # noqa: E402

HOUR = 3600


def engine(game, cfg, routes=ROUTES, **kw):
    logs = []
    e = Engine(game, cfg, routes, log=logs.append, **kw)
    e._mark, e.at_spawn = game.now(), True
    return e, logs


class Walled(FakeGame):
    """A fence at z = 50. A jump clears it, but only where x is past `gap`."""

    def __init__(self, gap=None):
        super().__init__()
        self.gap, self.hop = gap, -9.0

    def key(self, name, down):
        if name == "space" and down and (self.gap is None or self.x > self.gap):
            self.hop = self.t
        super().key(name, down)

    def sleep(self, s):
        before = self.z
        super().sleep(s)
        if before <= 50 < self.z and self.t - self.hop > 0.5:
            self.z = 50.0


class Walking(unittest.TestCase):
    def test_jumps_over_a_fence_and_still_arrives(self):
        g = Walled()
        e, logs = engine(g, config())
        e.travel("Pine Tree")
        self.assertTrue(any("Stuck" in t for t in logs))
        self.assertLess(math.hypot(g.x, g.z - 100), 12, (g.x, g.z))
        self.assertEqual(g.down, set())

    def test_sidesteps_then_returns_to_the_line(self):
        g = Walled(gap=5)
        e, logs = engine(g, config())
        e.travel("Pine Tree")
        self.assertGreater(g.z, 85)
        self.assertLess(abs(g.x), 3)

    def test_gives_up_when_nothing_helps(self):
        g = Walled(gap=1000)
        e, _ = engine(g, config())
        with self.assertRaises(Snagged):
            e.travel("Pine Tree")
        g = Walled(gap=1000)
        e, events, logs = run(g, config())
        self.assertIn("three times", e.status)
        self.assertEqual(g.down, set())

    def test_no_false_alarms_on_an_open_route(self):
        g = FakeGame()
        e, logs = engine(g, config())
        e.travel("Pine Tree")
        self.assertFalse(any("Stuck" in t for t in logs))

    def test_sprinkler_corrects_drift(self):
        """Something keeps nudging the character sideways, as lag and haste do."""
        ends = {}
        for seen in (False, True):
            g, cfg = FakeGame(0), config()
            cfg["fields"][0].update(pattern="Honey Rows", minutes=3.0, chase=False)
            e, _ = engine(g, cfg)
            e.travel("Pine Tree")
            at = [g.t]

            def nudge(game):
                game.x += 0.3 * (game.t - at[0])
                at[0] = game.t
            g.hooks.append(nudge)
            e.anchored = seen
            if seen:                        # the Supreme Saturator stands at the field's middle
                e.hud.saturator = lambda: [(0.5 - g.x / (70 * 1280 / 720), 0.5 + (g.z - 100) / 70)]
            end = e.active + 90
            worst = [0.0]
            g.hooks.append(lambda game: worst.__setitem__(
                0, max(worst[0], math.hypot(e.pos[0] - game.x, e.pos[1] - (game.z - 100)))))
            e.wander("Honey Rows", 32, 32, 3, False, lambda: e.active > end)
            ends[seen] = worst[0]
        self.assertGreater(ends[False], 12)
        self.assertLess(ends[True], 4)

    def test_radius_keeps_it_near_the_sprinkler(self):
        g, cfg = FakeGame(0), config()
        e, _ = engine(g, cfg)
        e.travel("Pine Tree")
        g.trace.clear()
        end = e.active + 40
        e.wander("Honey Rows", 60, 60, 3, False, lambda: e.active > end, radius=15)
        self.assertLess(max(math.hypot(x, z) for x, z in g.trace), 17)

    def test_shift_lock_is_always_switched_off_again(self):
        for stop_at in (None, 40):
            g, cfg = FakeGame(), config()
            cfg["fields"][0]["lock"] = True
            e, _ = engine(g, cfg)
            if stop_at:
                g.hooks.append(lambda game: game.t > stop_at and e.stop())
                e.run()
            else:
                e.gather(e.cfg["fields"][0])
            presses = [k for _, k in g.presses].count("shift")
            self.assertGreater(presses, 0)
            self.assertEqual(presses % 2, 0)

    def test_cannon_route_and_smart_way_back(self):
        routes = {"Pine Tree (Cannon)": straight("w", 100)}
        g, cfg = FakeGame(), config()
        cfg["fields"][0].update(way="Cannon", back="Smart")
        self.assertEqual(core.problems(cfg, routes), [])
        e, _ = engine(g, cfg, routes)
        e.gather(e.cfg["fields"][0])            # no walk back recorded, so it resets
        self.assertEqual(len(g.spawn_bags), 1)
        g = FakeGame()
        e, _ = engine(g, cfg, dict(routes, **{"Pine Tree > Hive": straight("s", 100)}))
        e.gather(e.cfg["fields"][0])
        self.assertEqual(g.spawn_bags, [])

class Trips(unittest.TestCase):
    def test_linked_trips_skip_the_hive(self):
        routes = dict(ROUTES, **{"Wealth Clock > Pine Tree": straight("d", 50)})
        g, cfg = FakeGame(), config()
        cfg["fields"][0]["enabled"] = False
        cfg["collect"] = [core.new_row("collect", enabled=True, name="Clock",
                                       route="Wealth Clock", every=1000.0)]
        cfg["bugs"] = [core.new_row("bugs", enabled=True, name="Bug", route="Pine Tree",
                                    every=1000.0, fight=2.0, loot=1.0)]
        e, _ = engine(g, cfg, routes)
        e._cycle()
        self.assertEqual(e.stats["errands"], 2)
        self.assertEqual(len(g.spawn_bags), 1)

    def test_on_the_hour_and_respawn_bonus(self):
        cfg = config(respawn_bonus=15)
        for kind in core.TRIPS:
            cfg[kind] = []
        cfg["collect"] = [core.new_row("collect", enabled=True, minute=0)]
        cfg["bugs"] = [core.new_row("bugs", enabled=True, every=20.0)]
        mondo, bug = cfg["collect"][0]["id"], cfg["bugs"][0]["id"]
        top = 500_000 * HOUR

        def left(now, last):
            return {t["id"]: s for s, _, t in due(cfg, last, now)}
        self.assertEqual(left(top - 60, {mondo: top - 3000})[mondo], 60)
        self.assertLessEqual(left(top + 30, {mondo: top - 3000})[mondo], 0)
        self.assertEqual(left(top + 90, {mondo: top + 40})[mondo], 3510)
        self.assertAlmostEqual(left(top, {bug: top})[bug], 17 * 60)

    def test_interrupt_ends_a_trip_early(self):
        g, cfg = FakeGame(0.1), config()
        cfg["fields"][0]["minutes"] = 60.0
        cfg["collect"] = [core.new_row("collect", enabled=True, name="Clock", interrupt=True,
                                       route="Wealth Clock", every=5.0)]
        e, _ = engine(g, cfg, last={cfg["collect"][0]["id"]: g.clock()})
        e.gather(e.cfg["fields"][0])
        self.assertLess(e.active, 400)

    def test_balloon_time_is_spaced_out(self):
        g, cfg = FakeGame(), config(balloon=core.BALLOON[1])
        e, _ = engine(g, cfg)
        took = []
        for _ in range(2):
            g.bag, start = 60, e.active
            g.e_shows = lambda until=g.t + 30: g.t < until
            e.convert()
            took.append(e.active - start)
        self.assertGreater(took[0], 29)
        self.assertLess(took[0], 40)
        self.assertLess(took[1], 10)

    def test_yes_button(self):
        g, cfg = FakeGame(), config()
        cfg["collect"] = [core.new_row("collect", enabled=True, name="Shrine", confirm=True,
                                       route="Wealth Clock")]
        self.assertEqual(core.problems(cfg, ROUTES), [])
        g.shown = lambda: [("yes", 500, 380)] if g.hidden and not g.clicks else []
        e, _ = engine(g, cfg)
        e.errand("collect", e.cfg["collect"][0])
        self.assertEqual(len(g.clicks), 1)
        self.assertAlmostEqual(g.clicks[0][0], 514.5 / 1280, 3)


class Position(unittest.TestCase):
    """Where in the field a pattern starts. Pine Tree reaches 45 studs ahead and 31.5 to the side."""

    def trip(self, routes=ROUTES, **row):
        g, cfg = FakeGame(0), config()
        cfg["fields"][0].update(dict(pattern="Stand Still", minutes=0.3, sprinkler=True, chase=False), **row)
        e = Engine(g, cfg, routes)
        e._mark = g.now()
        spots = []
        quick = e.tap
        e.tap = lambda k, s=0.1: (k == cfg["settings"]["sprinkler_slot"] and spots.append((g.x, g.z - 100)), quick(k, s))[1]
        return g, e, spots

    def test_starts_at_the_chosen_edge_less_the_distance(self):
        for start, want in (("Centre", (0, 0)), ("Up", (0, 29)), ("Down right", (15.5, -29)), ("Left", (-15.5, 0))):
            with self.subTest(start):
                g, e, spots = self.trip(start=start, distance=4)
                e.gather(e.cfg["fields"][0])
                self.assertAlmostEqual(spots[0][0], want[0], delta=1.5)
                self.assertAlmostEqual(spots[0][1], want[1], delta=1.5)
                self.assertEqual(g.down, set())

    def test_walks_home_from_where_the_route_ended(self):
        home = dict(ROUTES)
        self.assertIn("Pine Tree" + core.HOME, home)
        g, e, _ = self.trip(start="Up right", distance=5, back="Walk")
        seen = []
        play = e.play
        e.play = lambda name: (seen.append((name, g.x, g.z - 100)), play(name))[1]
        e.gather(e.cfg["fields"][0])
        at = next(s for s in seen if s[0].endswith(core.HOME))
        self.assertAlmostEqual(at[1], 0, delta=1.5)
        self.assertAlmostEqual(at[2], 0, delta=1.5)

    def test_a_wall_takes_the_drift_away(self):
        g, e, _ = self.trip(start="Right", distance=4, align=2, align_every=1, pattern="Honey Rows", minutes=1.0)
        e.travel("Pine Tree")
        wall = lambda game: setattr(game, "x", min(game.x, 31.5))
        g.hooks.append(wall)
        g.x -= 5                                    # five studs off on arrival
        e.take_place(e.cfg["fields"][0])
        self.assertAlmostEqual(g.x, 15.5, delta=1.2)
        g.x += 4                                    # and four while gathering
        end = e.active + 40
        e.square_every = 1
        e.wander("Box Rings", 8, 8, 1, False, lambda: e.active > end)
        e.go(0, 0)
        self.assertAlmostEqual(g.x, 15.5, delta=1.2)

    def test_edge_follows_the_camera(self):
        _, e, _ = self.trip()
        for turns, want in ((0, (0, 10)), (2, (-10, 0)), (-2, (10, 0)), (4, (0, -10))):
            e.edge = (0.0, 10.0)
            e.turn_edge(turns)
            for got, w in zip(e.edge, want):
                self.assertAlmostEqual(got, w)

    def test_tilt_and_turns_are_undone(self):
        g, e, _ = self.trip(tilt=2, turns=6)
        e.gather(e.cfg["fields"][0])
        self.assertEqual((e.pitch, e.yaw % 8), (0, 0))
        self.assertEqual(e.field_turns(dict(e.cfg["fields"][0], turns=8)), 0)
        self.assertEqual(e.field_turns(dict(e.cfg["fields"][0], turns=6)), -2)

    def test_no_time_limit_waits_for_the_bag(self):
        g, e, _ = self.trip(minutes=0, pattern="Diamond Rings")
        g.fill = 1.0
        e.gather(e.cfg["fields"][0])
        self.assertGreater(e.stats["bags"], 0.9)

    def test_every_field_has_a_size(self):
        self.assertEqual(sorted(atlas._HALF), sorted(core.GAME_FIELDS))


class Nectar(unittest.TestCase):
    def plan(self, **kw):
        owned = {n: {"slot": "7", "fields_off": []} for n in kw.pop("own", ["Plastic", "Tacky"])}
        return planters.clean_plan(dict(planters.blank_plan(), auto=True, owned=owned, **kw))

    def test_every_field_has_one_nectar(self):
        self.assertEqual(sorted(planters.NECTAR_OF), sorted(core.GAME_FIELDS))
        for p, f in planters.WAX:
            self.assertIn(p, planters.PLANTERS)
            self.assertIn(f, planters.NECTAR_OF)

    def test_bad_plans_are_cleaned(self):
        plan = planters.clean_plan({"build": 9, "maintain": 2, "goals": [["Honey", 5]],
                                    "owned": {"Tacky": {"slot": "x"}, "Gold": {}}, "mode": 4})
        self.assertEqual((plan["build"], plan["maintain"]), (3, 0))
        self.assertEqual(plan["goals"], planters.blank_plan()["goals"])
        self.assertEqual(plan["owned"], {"Tacky": {"slot": "7", "fields_off": []}})
        for junk in (None, 5, [], {"owned": []}):
            planters.clean_plan(junk)
            planters.clean_state(junk)

    def test_priority_then_best_planter(self):
        plan = self.plan(own=["Plastic", "Petal", "Hydroponic"])
        routes, state = set(planters.NECTAR_OF), planters.blank_state()
        c = planters.choose(plan, state, routes, 0)
        self.assertEqual(planters.NECTAR_OF[c["field"]], "Comforting")
        self.assertIn(c["planter"], ("Petal", "Hydroponic"))
        planters.set_level(state, "Comforting", 100, 0)
        self.assertEqual(planters.NECTAR_OF[planters.choose(plan, state, routes, 0)["field"]],
                         "Motivating")

    def test_fastest_fields(self):
        best = {p: planters.fastest(p) for p in planters.PLANTERS}
        self.assertEqual(best["Hydroponic"], ["Pine Tree"])
        self.assertEqual(best["Heat-Treated"], ["Pepper Patch"])
        self.assertEqual(best["Petal"], ["Spider"])
        self.assertEqual(sorted(best["Pesticide"]), ["Bamboo", "Spider", "Strawberry"])
        self.assertEqual(len(best["Plastic"]), len(planters.NECTAR_OF))
        self.assertAlmostEqual(planters.full_hours("Hydroponic", "Pine Tree"), 8.45, places=2)
        for p, table in planters.SPEED.items():
            self.assertIn(p, planters.PLANTERS)
            self.assertTrue(all(f in planters.NECTAR_OF and 1 < s <= 1.6 for f, s in table.items()))

    def test_each_planter_goes_to_its_fastest_field(self):
        every = set(planters.NECTAR_OF)
        for name in ("Hydroponic", "Heat-Treated", "Petal", "Red Clay", "Blue Clay", "Candy", "Pesticide", "Tacky"):
            c = planters.choose(self.plan(own=[name]), planters.blank_state(), every, 0)
            self.assertIn(c["field"], planters.fastest(name), name)
        # Just harvested there, so the next best field is quicker for now.
        state = planters.blank_state()
        state["worn"]["Pine Tree"] = [9.5, 0]
        self.assertEqual(planters.choose(self.plan(own=["Hydroponic"]), state, every, 0)["field"], "Bamboo")
        # With the goals first, Petal serves the top goal instead.
        self.assertEqual(planters.NECTAR_OF[planters.choose(
            self.plan(own=["Petal"], fastest=False), planters.blank_state(), every, 0)["field"]], "Comforting")

    def test_single_use_planters_are_only_spent_on_goals(self):
        goals = [["Invigorating", 60]] + [[n, 0] for n in planters.NECTARS if n != "Invigorating"]
        plan = self.plan(own=["Paper", "Petal"], goals=goals)
        routes = {"Spider", "Bamboo"}
        self.assertEqual(planters.choose(plan, planters.blank_state(), routes, 0)["planter"], "Petal")
        plan = self.plan(own=["Paper"], goals=goals)
        self.assertIsNone(planters.choose(plan, planters.blank_state(), routes, 0))

    def test_one_of_each_planter_and_field(self):
        plan, state = self.plan(own=list(planters.PLANTERS)), planters.blank_state()
        for i in range(3):
            state["cycles"][i] = planters.choose(plan, state, set(planters.NECTAR_OF), 0)
        self.assertEqual(len({c["planter"] for c in state["cycles"]}), 3)
        self.assertEqual(len({c["field"] for c in state["cycles"]}), 3)

    def test_respects_blocks_and_routes(self):
        plan = self.plan(fields_off=["Bamboo"], own=["Plastic"])
        plan["owned"]["Plastic"]["fields_off"] = ["Dandelion"]
        got = {f for _, f in planters.pairs(plan, {"Bamboo", "Dandelion", "Pine Tree"})}
        self.assertEqual(got, {"Pine Tree"})
        self.assertTrue(any("Motivating" in p for p in planters.problems(plan, {"Pine Tree"})))

    def test_automatic_stops_at_the_goal(self):
        plan, state = self.plan(own=["Petal"], mode="Automatic"), planters.blank_state()
        planters.set_level(state, "Comforting", 50, 0)
        c = planters.choose(plan, state, {"Bamboo"}, 0)
        self.assertLess(c["hours"], planters.full_hours("Petal", "Bamboo"))
        self.assertAlmostEqual(planters.gain(c), 10, places=3)

    def test_nectar_runs_down_and_caps(self):
        state = planters.blank_state()
        planters.set_level(state, "Refreshing", 50, 0)
        self.assertAlmostEqual(planters.level(state, "Refreshing", 6 * HOUR), 25)
        self.assertEqual(planters.level(state, "Refreshing", 99 * HOUR), 0)

    def test_wax_once_a_month(self):
        plan, state = self.plan(own=["Tacky"], wax=True), planters.blank_state()
        c = planters.choose(plan, state, {"Bamboo", "Dandelion"}, 1e9)
        self.assertEqual((c["planter"], c["field"]), ("Tacky", "Bamboo"))
        c["grown"], state["cycles"][0] = c["hours"], c
        planters.harvested(state, 0, 1e9)
        self.assertNotEqual(planters.choose(plan, state, {"Bamboo", "Dandelion"}, 1e9 + 9)["field"],
                            "Bamboo")

    def test_two_days_hold_the_goals(self):
        """Three planters cannot hold four nectars at 60%, but the first goals should do well."""
        plan = self.plan(own=["Petal", "Hydroponic", "Heat-Treated", "Pesticide", "Tacky"])
        state, now, levels = planters.blank_state(), 0.0, []
        for step in range(48 * 12):
            now += 300
            planters.grow(state, 300)
            while planters.ready(state) is not None:
                planters.harvested(state, planters.ready(state), now)
            while None in state["cycles"]:
                c = planters.choose(plan, state, set(planters.NECTAR_OF), now)
                if not c:
                    break
                state["cycles"][state["cycles"].index(None)] = c
            if step > 24 * 12:
                levels.append(planters.level(state, "Comforting", now))
        self.assertGreater(sum(levels) / len(levels), 25)

    def test_engine_plants_and_harvests(self):
        routes = dict(ROUTES, **{"Bamboo": straight("w", 60)})
        g, cfg = FakeGame(), config()
        cfg["fields"][0]["enabled"] = False
        cfg["planner"] = self.plan(own=["Paper", "Plastic"], loot=2.0)
        garden, saves = planters.blank_state(), []
        e, _, logs = run(g, cfg, 2.4, routes, garden=garden, save_garden=lambda: saves.append(1))
        self.assertTrue(any("Planted" in t for t in logs), logs)
        self.assertTrue(any("Harvested" in t for t in logs), logs)
        self.assertGreater(planters.level(garden, "Comforting", g.clock()), 0)
        self.assertTrue(saves)
        self.assertEqual(planters.clean_state(json.loads(json.dumps(garden))), garden)


class Memory(unittest.TestCase):
    def test_solver_beats_guessing_and_respects_chances(self):
        rng, won = random.Random(4), 0
        for _ in range(200):
            kinds = list(range(8)) * 2
            rng.shuffle(kinds)
            flips = []

            def flip(i):
                flips.append(i)
                return [kinds[i] * 30] * 192
            won += len(memory.play(16, 10, flip, lambda: None))
            self.assertLessEqual(len(flips), 20)
        self.assertGreater(won / 200, 4)

    def test_finishes_a_board_given_enough_turns(self):
        kinds = [0, 1, 2, 3, 3, 2, 1, 0]
        self.assertEqual(len(memory.play(8, 50, lambda i: [kinds[i] * 60] * 9, lambda: None)), 4)

    def test_unwanted_pairs_are_left_for_last(self):
        kinds = [0, 1, 2, 0, 1, 2]
        got = memory.play(6, 50, lambda i: [kinds[i] * 60] * 9, lambda: None, lambda i: kinds[i] == 0)
        self.assertEqual({kinds[i] for i in got[:-1]}, {1, 2})

    def test_stops_when_the_board_closes(self):
        left = [5]

        def flip(i):
            left[0] -= 1
            return None if left[0] < 0 else [i * 10] * 9
        memory.play(16, 50, flip, lambda: None)
        self.assertEqual(left[0], -1)

    def test_engine_clicks_the_tiles(self):
        g, cfg = FakeGame(), config()
        cfg["collect"] = [core.new_row("collect", enabled=True, name="Match", route="Wealth Clock",
                                       board="Yes")]
        g.shown = lambda: [("mmtitle", 490, 160)] if g.hidden and len(g.clicks) < 12 else []
        e, logs = engine(g, cfg)
        e.errand("collect", e.cfg["collect"][0])
        self.assertTrue(any("pairs matched" in t for t in logs), logs)
        self.assertEqual(len(g.clicks), 12)


class Discord(unittest.TestCase):
    CFG = {"remote": True, "token": "SECRET", "channel": "5", "owner": "42"}

    def make(self, replies):
        done, sent, logs = [], [], []

        def call(cfg, query="", body=None):
            if body:
                sent.append(body["content"])
                return None
            got = replies.pop(0)
            if isinstance(got, Exception):
                raise got
            return got
        r = remote.Remote(lambda: self.CFG, lambda w, rest: done.append((w, rest)) or "ok",
                          logs.append, call)
        r.close()
        return r, done, sent, logs

    def test_only_the_owner_and_only_new_messages(self):
        def said(i, who, text, bot=False):
            return {"id": str(i), "author": {"id": who, "bot": bot}, "content": text}
        r, done, sent, _ = self.make([
            [said(9, "42", "stop")],
            [said(12, "42", "!Field Pine Tree"), said(11, "7", "stop"), said(10, "42", "x", True)]])
        r.poll()
        self.assertEqual(done, [])
        r.poll()
        self.assertEqual(done, [("field", "Pine Tree")])
        self.assertEqual((sent, r.after), (["ok"], "12"))

    def test_a_problem_is_logged_once(self):
        r, _, _, logs = self.make([RuntimeError("no")] * 3)
        for _ in range(3):
            r.poll()
        self.assertEqual(logs, ["no"])

    def test_commands(self):
        with tempfile.TemporaryDirectory() as d:
            app = Controller(d, io=FakeGame(), hotkeys=False)
            try:
                for f in app.store.cfg["fields"]:
                    f["enabled"] = False
                self.assertIn("Not started", app.command("start", ""))
                self.assertIn("not running", app.command("pause", ""))
                self.assertIn("Bags per hour", app.command("status", ""))
                self.assertIn("Pine Tree", app.command("field", "Nowhere"))
                self.assertIn("only in Pine Tree", app.command("field", "pine tree"))
                self.assertIn("Commands", app.command("dance", ""))
                app.set_plan("auto", True)
                with self.assertRaises(Refused):
                    app.set_plan("build", 7)
                app.set_cycle(0, "Tacky", "Bamboo")
                with self.assertRaises(Refused):
                    app.set_cycle(1, "Tacky", "Rose")
                app.set_level("Comforting", 40)
                json.dumps([app.state(), app.config()])
                preset = json.dumps(app.store.preset())
                self.assertNotIn("SECRET", preset)
            finally:
                app.close()
            again = core.Store(d)
            self.assertTrue(again.cfg["planner"]["auto"])
            self.assertEqual(again.garden["cycles"][0]["planter"], "Tacky")
            self.assertGreater(planters.level(again.garden, "Comforting", 1_000_000), 30)

    def test_preset_leaves_the_bot_out(self):
        with tempfile.TemporaryDirectory() as d:
            s = core.Store(d)
            s.cfg["reports"].update(token="SECRET", channel="123456", owner="987654", remote=True)
            text = json.dumps(s.preset())
            for private in ("SECRET", "123456", "987654"):
                self.assertNotIn(private, text)


class Looks(unittest.TestCase):
    def test_difference(self):
        g = FakeGame()
        a, same = g.frame(64), g.frame(64)
        g.z += 3
        self.assertEqual(vision.difference(a, same), 0)
        self.assertGreater(vision.difference(a, g.frame(64)), 1)
        self.assertIn("Tide Sweep", patterns.names())


if __name__ == "__main__":
    unittest.main()
