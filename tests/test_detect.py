"""Paths, live detection, safe stop, and the web server. No Roblox, no real key presses."""
import http.client
import json
import math
import os
import sys
import tempfile
import threading
import time
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from diamondbee import app, core, movement, paths, patterns, tokens, win  # noqa: E402
from diamondbee.detect import pipeline, worker  # noqa: E402
from diamondbee.detect.detectors import (  # noqa: E402
    Detection, DetectorError, YoloDetector, decode)
from diamondbee.engine import ALL, Engine  # noqa: E402
from diamondbee.server import Server  # noqa: E402
from test_diamondbee import ROUTES, Eyes, FakeGame, config, straight  # noqa: E402

try:
    import numpy
except ImportError:
    numpy = None


def live(tokens, minutes=0.5, shape="Stand Still", **tune):
    g, cfg = FakeGame(0), config()
    cfg["detect"].update(enabled=True, **tune)
    cfg["fields"][0].update(pattern=shape, minutes=minutes)
    g.tokens = tokens
    eyes = Eyes(g, cfg)
    e = Engine(g, cfg, ROUTES, eyes=eyes)
    e._mark = g.now()
    return g, e, eyes


class Tokens(unittest.TestCase):
    def test_each_colour_has_its_own_fifteen(self):
        self.assertEqual(len({tokens.key(n) for n in tokens.EVERY}), len(tokens.EVERY))
        for hive, main in tokens.MAIN.items():
            cfg = core.clean({"settings": {"hive": hive}})
            names = [r["name"] for r in cfg["tokens"]]
            self.assertEqual((names, len(set(names))), (main, 15))
            self.assertLessEqual(set(names), set(tokens.EVERY))
            self.assertEqual(sorted(tokens.order(hive)), sorted(tokens.EVERY))
            self.assertEqual([r["name"] for r in cfg["duped"]], tokens.duped(hive))
            table = tokens.rules(cfg)
            for name in names:
                for label in (name, name.lower().replace(" ", "_"), name.replace(" ", "")):
                    self.assertEqual(tokens.rule_for(label, table)["name"], name)
        self.assertFalse([n for n in tokens.MAIN["Blue"] if n.startswith("Red") or "recision" in n])
        self.assertFalse([n for n in tokens.MAIN["Red"] if n.startswith("Blue")])

    def test_changing_the_colour_swaps_the_lists_and_keeps_yours(self):
        with tempfile.TemporaryDirectory() as d:
            c = app.Controller(d, io=FakeGame(), hotkeys=False)
            try:
                cfg = c.store.cfg
                rows = cfg["tokens"]
                rows.insert(0, rows.pop())                  # dragged to the top
                mine = [r["name"] for r in rows]
                c.set_value("settings", "hive", "Red")
                self.assertEqual([r["name"] for r in cfg["tokens"]], tokens.MAIN["Red"])
                self.assertEqual([r["name"] for r in cfg["duped"]], tokens.duped("Red"))
                again = core.clean(json.loads(json.dumps(cfg)))
                self.assertEqual([r["name"] for r in again["hive_tokens"]["Blue"]["tokens"]], mine)
                c.set_value("settings", "hive", "Red")      # the same colour changes nothing
                c.set_value("settings", "hive", "Blue")
                self.assertEqual([r["name"] for r in cfg["tokens"]], mine)
                self.assertEqual(list(cfg["hive_tokens"]), ["Red"])
            finally:
                c.close()

    def test_lists_saved_before_keep_their_order(self):
        old = core.defaults()
        del old["colour_tokens"], old["duped"]
        names = ("Focus", "Smiley", "My own", "Token Link", "Red Boost", "Rage")
        old["tokens"] = [dict(core.new_row("tokens", name=n, dwell=1.0 if n == "Rage" else 0.0), rgb="#112233", hive="Both")
                         for n in names]
        cfg = core.clean(old)
        now = [r["name"] for r in cfg["tokens"]]
        # Red Boost is not for a blue hive. Rage is not either, but it was changed by hand.
        self.assertEqual([n for n in now if n in names], ["Focus", "Smiley", "My own", "Token Link", "Rage"])
        self.assertEqual(len(now), 17)
        self.assertNotIn("Smile", now)
        self.assertEqual(len(cfg["duped"]), len(tokens.duped("Blue")))
        cfg["tokens"], cfg["duped"] = cfg["tokens"][:3], cfg["duped"][:2]
        again = core.clean(cfg)
        self.assertEqual((len(again["tokens"]), len(again["duped"])), (3, 2))

    def test_the_long_list_is_cut_to_the_main_ones(self):
        old = core.defaults()
        del old["colour_tokens"]
        old["every_token"] = True
        long = ["Focus", "Smiley", "Mythic Egg", "Treat", "Haste", "Tornado", "Glob", "Oil"]
        old["tokens"] = [core.new_row("tokens", name=n, enabled=n != "Tornado", dwell=2.0 if n == "Glob" else 0.0)
                         for n in long]
        old["duped"] = [core.new_row("duped", name=n) for n in ("Fetch", "Haste", "Smile", "Scratch")]
        cfg = core.clean(old)
        names = [r["name"] for r in cfg["tokens"]]
        self.assertEqual([n for n in names if n in long], ["Focus", "Smiley", "Haste", "Tornado", "Glob"])
        self.assertEqual(len(names), 17)            # the main 15 and the two that were changed by hand
        self.assertEqual([r["name"] for r in cfg["duped"]][:2], ["Haste", "Smile"])
        self.assertEqual([r["name"] for r in core.clean(cfg)["tokens"]], names)

    def test_duped_tokens_follow_their_own_order(self):
        cfg = config()
        cfg["tokens"] = [core.new_row("tokens", name=n, dwell=d) for n, d in
                         (("Smile", 0.0), ("Duped token", 1.5), ("Focus", 0.0))]
        cfg["duped"] = [core.new_row("duped", name="Haste"), core.new_row("duped", name="Focus"),
                        core.new_row("duped", name="Rage", enabled=False)]
        table = tokens.rules(cfg)
        order = ["Smile", "duped_haste", "Focus (duped)", "dupe", "focus", "Something new"]
        found = [tokens.rule_for(n, table) for n in order]
        ranks = [r["priority"] for r in found]
        self.assertEqual(ranks, sorted(ranks, reverse=True))
        self.assertEqual(len(set(ranks)), len(ranks))
        self.assertEqual([r["dwell"] for r in found], [0, 1.5, 1.5, 1.5, 0, 0])
        self.assertIsNone(tokens.rule_for("duped rage", table))
        self.assertEqual(tokens.rule_for("Duped Glob", table)["name"], "Duped token")
        cfg["tokens"][1]["enabled"] = False
        self.assertIsNone(tokens.rule_for("duped_haste", tokens.rules(cfg)))

    def test_goes_past_a_near_token_for_a_better_duped_one(self):
        cfg = config()
        cfg["tokens"] = [core.new_row("tokens", name="Duped token", dwell=1.5), core.new_row("tokens", name="Focus")]
        for first, second in (("Haste", "Rage"), ("Rage", "Haste")):
            cfg["duped"] = [core.new_row("duped", name=n) for n in (first, second)]
            g = FakeGame(0)
            e = Engine(g, cfg, ROUTES, eyes=Eyes(g, cfg))
            table = tokens.rules(cfg)
            e._look = lambda: ([(tokens.rule_for(n, table), x, 0.5) for n, x in
                                (("Duped Haste", 0.60), ("Duped Rage", 0.55), ("Focus", 0.51))], 1.0, (0, 0))
            e.tokens((99, 99))
            e.active += 0.15
            self.assertEqual([t[3]["base"] for t in e.tokens((99, 99))], [first, second, "Focus"])


class LiveWalking(unittest.TestCase):
    def test_collects_with_every_speed_and_smoothing(self):
        for tune in ({}, {"speed": 40}, {"smoothing": 0.4}, {"confirm": 0}):
            with self.subTest(tune):
                g, e, _ = live([[9, 7, 0.0], [-11, 4, 0.0], [3, -12, 0.0]], **tune)
                e.gather(e.cfg["fields"][0])
                self.assertEqual(len(g.collected), 3)
                self.assertEqual(g.down, set())

    def test_works_with_token_seeker_and_no_colours(self):
        g, e, _ = live([[9, 7, 0.0]], shape=patterns.SEEKER)
        e.gather(e.cfg["fields"][0])
        self.assertEqual(len(g.collected), 1)

    def halts(self, change, within):
        """Start toward a far target, apply a change, and time how long keys stay down."""
        g, e, eyes = live([[0, 14, 9.0, 0.9]], confirm=0)
        seen = {}

        def hook(game):
            if "start" not in seen and game.phase_ready and "w" in game.down:
                seen["start"] = game.t
            if "start" in seen and "cut" not in seen and game.t > seen["start"] + 0.2:
                seen["cut"] = game.t
                change(game, eyes)
            if "cut" in seen and "stop" not in seen and "w" not in game.down:
                seen["stop"] = game.t
        g.phase_ready = False
        g.hooks.append(hook)
        real = e.wander
        e.wander = lambda *a: (setattr(g, "phase_ready", True), real(*a),
                               setattr(g, "phase_ready", False))
        e.gather(e.cfg["fields"][0])
        self.assertLess(seen["stop"] - seen["cut"], within)
        self.assertEqual(g.collected, [])

    def test_lost_target_stops_the_keys(self):
        # One detection frame (0.05) + its delay (0.05) + one engine step (0.02)
        self.halts(lambda g, eyes: g.tokens.clear(), 0.14)

    def test_low_confidence_stops_the_keys(self):
        self.halts(lambda g, eyes: g.tokens[0].__setitem__(3, 0.3), 0.14)

    def test_failed_detection_stops_the_keys(self):
        self.halts(lambda g, eyes: setattr(eyes, "blind", True), 0.05)

    def test_switching_off_stops_the_keys(self):
        self.halts(lambda g, eyes: setattr(eyes, "on", False), 0.05)

    def test_reaction_delay_ignores_flickers(self):
        g, e, _ = live([], confirm=300)
        g.hooks.append(lambda game: game.tokens.__setitem__(
            slice(None), [[9, 0, 1.0]] if game.t % 1 < 0.1 else []))
        e.gather(e.cfg["fields"][0])
        self.assertEqual(e.stats["tokens"], 0)

    def test_pattern_carries_on_without_detection(self):
        g, e, eyes = live([], shape="Diamond Rings")
        eyes.blind = True
        e.gather(e.cfg["fields"][0])
        self.assertGreater(max(p[0] for p in g.trace), 14)


class Movement(unittest.TestCase):
    def test_pulse(self):
        self.assertEqual(movement.pulse(5, 100), (True, math.inf))
        on = sum(movement.pulse(i / 1000, 25)[0] for i in range(1200))
        self.assertAlmostEqual(on / 1200, 0.25, delta=0.02)

    def test_follower(self):
        f = movement.Follower(0, 0, 0)
        self.assertEqual(f.update(10, 0, 0.1, 0), (10, 0))
        f = movement.Follower(0, 0, 0)
        self.assertAlmostEqual(f.update(10, 0, 0.1, 0.1)[0], 6.32, delta=0.01)


class Paths(unittest.TestCase):
    def play(self, path, speed=lambda t: 28.0, laps=1, game=None):
        g = game or FakeGame(0)
        g.hooks.append(lambda game: setattr(game, "speed", max(0, speed(game.t))))
        e = Engine(g, config(), {}, speed=lambda: speed(g.t))
        e._mark = 0.0
        e.follow(path, laps)
        self.assertEqual(g.down, set())
        return g, e

    def test_a_walk_home_is_tested_from_where_you_stand(self):
        back = "Pine Tree" + core.HOME
        mine = {"seconds": 1.0, "speed": 28.0, "events": [[0.0, "a", 1], [1.0, "a", 0]]}
        for route in (mine, {"map": back}):
            for pad in (True, False):
                g, logs, resets, found = FakeGame(), [], [], []
                e = Engine(g, config(hive_slot=3), {back: route}, log=logs.append)
                e.reset = lambda: resets.append(1)
                e.face = lambda: resets.append(1)
                e._at_hive = lambda: pad
                e.run(test=back)
                self.assertEqual(resets, [])
                self.assertNotIn("r", [k[1] if isinstance(k, tuple) else k for k in getattr(g, "keys", [])])
                self.assertEqual(logs[-1], 'Finished testing "%s"' % back)
                self.assertEqual(any("wrong place" in t for t in logs), "map" in route and not pad)

    def test_route_ends_in_the_same_place_while_speed_changes(self):
        route = {"events": [[0, "w", True], [1, "d", True], [2, "w", False], [3, "d", False]],
                 "speed": 28.0, "seconds": 3.0}
        path = paths.from_route("x", route)
        want = (28 / math.sqrt(2) + 28, 28 + 28 / math.sqrt(2))
        for speed in (lambda t: 28.0, lambda t: 50.0, lambda t: 20 + 15 * math.sin(t * 5),
                      lambda t: 0.0 if 1 < t < 3 else 28.0):
            g, _ = self.play(path, speed)
            self.assertAlmostEqual(g.x, want[0], delta=1)
            self.assertAlmostEqual(g.z, want[1], delta=1)

    def test_standing_still_is_timed_not_measured(self):
        path = paths.from_route("x", {"events": [[0, "e", True], [0.1, "e", False]],
                                      "speed": 28.0, "seconds": 2.0})
        g, _ = self.play(path, lambda t: 56.0)
        self.assertAlmostEqual(g.t, 2.0, delta=0.05)

    def test_every_shape_loops_back_to_the_middle(self):
        found, _ = paths.load_all({})
        # Stationary is one point, so there is nothing to walk.
        self.assertEqual(set(found), set(patterns.SHAPES) | set(patterns.NATRO) - {"Stationary"})
        for name, path in found.items():
            with self.subTest(name):
                g, _ = self.play(path, lambda t: 40.0 if t % 2 < 1 else 20.0, laps=3)
                self.assertLess(math.hypot(g.x, g.z), 1.5)
                wide = max(abs(p[0]) for p in g.trace)
                self.assertLess(wide, 17.5)
                if name in patterns.SHAPES:
                    self.assertAlmostEqual(wide, 16, delta=1.5)

    def test_empty_paths(self):
        found, empty = paths.load_all({"a": {"events": [], "speed": 28, "seconds": 0},
                                       "b": straight("w", 10)}, sources=("routes",))
        self.assertEqual((list(found), empty), (["b"], ["a"]))
        g, _ = self.play(paths.from_points("none", []), laps=None)
        self.assertEqual(g.t, 0)
        self.play(paths.from_points("dot", [(0, 0)]), laps=None)

    def test_speed_stuck_at_zero_gives_up(self):
        for bad in (0.0, -5.0):
            with self.assertRaises(RuntimeError):
                self.play(paths.from_route("x", straight("w", 50)), lambda t: bad)

    def test_test_all(self):
        g, logs = FakeGame(0), []
        e = Engine(g, config(), ROUTES, log=logs.append)
        e.run(test=ALL)
        self.assertEqual(e.status, "Finished testing every path")
        self.assertEqual(sum("Path " in line for line in logs), 2)
        self.assertTrue(any(core.JOIN in line for line in logs), "skipped without saying so")
        self.assertEqual(g.down, set())


class Detectors(unittest.TestCase):
    def test_missing_model_says_so(self):
        for name in ("", "gone.onnx", "../../x.onnx"):
            with self.assertRaises(DetectorError):
                YoloDetector({"model": name, "model_dir": "nowhere", "device": "Auto"})

    @unittest.skipUnless(numpy, "the AI add-on is not installed")
    def test_decode_layouts(self):
        np, want = numpy, (100, 50, 20, 10)
        v8 = np.zeros((1, 6, 8400), np.float32)
        v8[0, :4, 7], v8[0, 5, 7] = want, 0.9
        v8[0, :4, 8], v8[0, 5, 8] = (101, 50, 20, 10), 0.8      # the same thing again
        v8[0, :4, 9], v8[0, 4, 9] = (300, 50, 20, 10), 0.3      # too unsure
        v5 = np.zeros((1, 25200, 7), np.float32)
        v5[0, 3] = (*want, 0.95, 0.1, 0.95)
        v10 = np.zeros((1, 300, 6), np.float32)
        v10[0, 0] = (90, 45, 110, 55, 0.9, 1)
        for out in (v8, v5, v10):
            boxes = decode(np, out, 2, 0.5, 0.45)
            self.assertEqual(len(boxes), 1)
            self.assertEqual([round(v) for v in boxes[0][:4]], list(want))
            self.assertAlmostEqual(boxes[0][4], 0.9, delta=0.01)
            self.assertEqual(boxes[0][5], 1)
        with self.assertRaises(DetectorError):
            decode(np, np.zeros((1, 3)), 2, 0.5, 0.45)

    def test_targets(self):
        cfg = config()
        cfg["tokens"] = [core.new_row("tokens", name="Focus", enabled=False),
                         core.new_row("tokens", name="Smiley"), core.new_row("tokens", name="Oil")]
        cfg["duped"] = []
        found = [("smiley", .9, .5, .5, .1, .2), ("Focus", .9, .1, .1, .1, .1),
                 ("Bear", .9, .2, .2, .1, .1), ("smiley", .4, .5, .5, .1, .1)]
        got = pipeline.targets(found, cfg)
        self.assertEqual([(r["name"], r["priority"]) for r, _, _ in got], [("Smiley", 9), ("Bear", 7)])
        cfg["detect"].update(target="smiley", point="Bottom")
        self.assertEqual([round(y, 3) for _, _, y in pipeline.targets(found, cfg)], [0.6])

    def test_training_example(self):
        with tempfile.TemporaryDirectory() as d:
            frame = win.Frame(4, 2, bytes(32))
            for _ in range(2):
                path = worker.save_example(d, frame, [
                    Detection("Smiley", .9, .5, .5, .1, .2)])
                time.sleep(0.005)
            self.assertTrue(os.path.exists(path))
            with open(os.path.join(d, "classes.txt")) as fh:
                self.assertEqual(fh.read(), "Smiley")
            self.assertEqual(len(os.listdir(os.path.join(d, "labels"))), 2)


def until(check, seconds=8):
    end = time.time() + seconds
    while time.time() < end:
        if check():
            return True
        time.sleep(0.02)
    return False


class Blank:
    """A model that loads and sees nothing."""
    size, labels = 640, ["Smiley"]

    def __init__(self, opts):
        pass

    def find(self, frame, confidence, overlap):
        return []


def blank_run(pipe, opts, exe):
    """The real worker without a model file. Runs in the detection process."""
    worker.YoloDetector = Blank
    real_run(pipe, opts, exe)


real_run = worker.run


class RealWorker(unittest.TestCase):
    """The real detection process, looking for a program that is not running."""

    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.cfg, self.logs = config(), []
        self.cfg["tokens"] = [core.new_row("tokens", name="Smiley")]
        self.cfg["detect"]["enabled"] = True
        self.p = pipeline.Pipeline(self.cfg, self.dir.name, self.logs.append, "no-such-game.exe")
        swap = mock.patch.object(worker, "run", blank_run)
        swap.start()
        self.addCleanup(swap.stop)

    def tearDown(self):
        self.p.stop()
        self.dir.cleanup()

    def test_waits_for_the_game_then_stops(self):
        self.p.apply(self.cfg)
        self.assertTrue(until(lambda: self.p.status()["state"] == "waiting"), self.p.status())
        self.assertIsNone(self.p.look(time.perf_counter()))
        process = self.p.process
        self.cfg["detect"]["enabled"] = False
        self.p.apply(self.cfg)
        self.assertEqual((self.p.on, self.p.status()["state"]), (False, "off"))
        self.assertFalse(process.is_alive())

    def test_killed_worker_is_reported(self):
        self.p.apply(self.cfg)
        self.assertTrue(until(lambda: self.p.ready))
        self.p.process.terminate()
        self.assertTrue(until(lambda: self.p.status()["state"] == "error"))
        self.assertIsNone(self.p.look(time.perf_counter()))
        self.p.restart()
        self.assertTrue(until(lambda: self.p.status()["state"] == "waiting"))

    def test_bad_model_is_reported(self):
        with open(os.path.join(self.dir.name, "bad.onnx"), "wb") as fh:
            fh.write(b"not a model")
        worker.run = real_run
        self.cfg["detect"].update(model="bad.onnx")
        self.p.apply(self.cfg)
        self.assertTrue(until(lambda: self.p.error, 20))
        self.assertTrue(self.logs)

    def test_stale_look_is_not_used(self):
        self.p.latest = {"t": 100.0, "game": True, "w": 16, "h": 9, "found": []}
        self.assertIsNotNone(self.p.look(100.1))
        self.assertIsNone(self.p.look(100.6))


class Web(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.game = FakeGame()
        self.game.rect = lambda: None
        self.app = app.Controller(self.dir.name, io=self.game, hotkeys=False)
        self.server = Server(self.app)
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.cookie = {"Cookie": "diamondbee=" + self.server.key}

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()
        self.app.close()
        self.dir.cleanup()

    def ask(self, method, path, body=None, headers=None):
        c = http.client.HTTPConnection("127.0.0.1", self.server.server_port, timeout=10)
        head = dict(self.cookie, **{"X-Diamond-Bee": "1"}) if headers is None else headers
        c.request(method, path, json.dumps(body) if body is not None else None, head)
        r = c.getresponse()
        data = r.read()
        c.close()
        return r, json.loads(data) if data and "json" in (r.getheader("Content-Type") or "") else data

    def test_strangers_are_kept_out(self):
        self.assertEqual(self.ask("GET", "/api/config", headers={})[0].status, 403)
        self.assertEqual(self.ask("GET", "/?key=wrong", headers={})[0].status, 403)
        self.assertEqual(self.ask("GET", "/api/state",
                                  headers=dict(self.cookie, Host="evil.com"))[0].status, 403)
        self.assertEqual(self.ask("POST", "/api/do/start", {}, self.cookie)[0].status, 403)
        self.assertEqual(self.ask("GET", "/?key=" + self.server.key, headers={})[0].status, 302)
        for path in ("/../data/config.json", "/..%2fREADME.md", "/%2e%2e/diamondbee/core.py"):
            self.assertIn(self.ask("GET", path)[0].status, (403, 404))

    def test_settings_and_lists(self):
        def put(**b):
            return self.ask("POST", "/api/set", b)
        r, body = put(group="settings", key="move_speed", value="31.5")
        self.assertEqual((r.status, body["result"]), (200, 31.5))
        r, body = put(group="settings", key="move_speed", value="fast")
        self.assertEqual((r.status, body["error"]), (400, "Enter a number"))
        self.assertEqual(core.Store(self.dir.name).cfg["settings"]["move_speed"], 31.5)
        first = self.app.store.cfg["fields"][0]["id"]
        rid = self.ask("POST", "/api/list", {"list": "fields", "op": "copy", "id": first})[1]["result"]
        self.ask("POST", "/api/list", {"list": "fields", "op": "up", "id": rid})
        self.assertEqual([f["id"] for f in self.app.store.cfg["fields"]], [rid, first])
        self.ask("POST", "/api/list", {"list": "fields", "op": "delete", "id": rid})
        self.assertEqual(len(self.app.store.cfg["fields"]), 1)
        for path, b in (("/api/do/format", {}), ("/api/set", {}), ("/api/list", {"list": "x", "op": "add"})):
            self.assertEqual(self.ask("POST", path, b)[0].status, 400)

    def test_start_explains_what_is_missing(self):
        for f in self.app.store.cfg["fields"]:
            f["enabled"] = False
        self.ask("POST", "/api/do/start", {})
        state = self.ask("GET", "/api/state")[1]
        self.assertFalse(state["busy"])
        self.assertTrue(state["notice"]["lines"])

    def test_run_pause_stop_and_live_speed(self):
        self.app.store.routes = dict(ROUTES)
        real = self.game.sleep
        self.game.sleep = lambda s: (real(s), time.sleep(0.0005))
        self.ask("POST", "/api/do/start", {})
        self.assertTrue(until(lambda: self.ask("GET", "/api/state")[1]["kind"] == "running"))
        self.ask("POST", "/api/set", {"group": "settings", "key": "move_speed", "value": 33})
        self.assertEqual(self.app.engine.speed(), 33)
        self.ask("POST", "/api/do/pause", {})
        self.assertTrue(self.ask("GET", "/api/state")[1]["paused"])
        self.ask("POST", "/api/do/stop", {})
        self.assertTrue(until(lambda: not self.app.busy()))
        self.assertEqual(self.game.down, set())

    def test_preset_round_trip(self):
        self.app.store.routes = {"Rose": straight("w", 10)}
        preset = self.ask("GET", "/api/preset")[1]
        self.app.store.routes = {}
        self.assertEqual(self.ask("POST", "/api/import", {"preset": preset})[0].status, 200)
        self.assertIn("Rose", self.app.store.routes)
        self.assertEqual(self.ask("POST", "/api/import", {"preset": {}})[0].status, 400)


class Pictures(unittest.TestCase):
    def test_bmp(self):
        data = b"".join(bytes((i, 0, 0, 255)) for i in range(16))
        self.assertEqual(len(win.Frame(4, 4, data).bmp()), 54 + 64)


if __name__ == "__main__":
    unittest.main()
