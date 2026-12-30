"""Runs the macro against a simulated game. No Roblox, no real key presses."""
import json
import math
import os
import re
import struct
import sys
import tempfile
import unittest
import zlib
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from diamondbee import core, guide, hud, patterns, report, routes, tokens, win  # noqa: E402
from diamondbee.detect import pipeline  # noqa: E402
from diamondbee.engine import Engine, Lost  # noqa: E402

SPEED = 28.0
PARTS = 6
MOVES = {"w": (0, 1), "s": (0, -1), "d": (1, 0), "a": (-1, 0)}


def solid(w, h, rgb):
    return bytearray(bytes((rgb[2], rgb[1], rgb[0], 255)) * (w * h))


SIZE = (1280, 720)


def bar_colour(percent):
    """The backpack bar's colour, on the line between the two nearest known ones."""
    for (p0, c0), (p1, c1) in zip(hud.BAG, hud.BAG[1:]):
        if percent <= p1:
            part = (percent - p0) / (p1 - p0)
            return tuple(round(a + (b - a) * part) for a, b in zip(hud.rgb(c0), hud.rgb(c1)))


def button_frame(shown):
    """The top of the window, with or without the game's E button."""
    data = solid(400, 60, (40, 90, 40))
    for y in range(20, 28) if shown else ():
        data[(y * 400 + 150) * 4:(y * 400 + 250) * 4] = bytes((242, 238, 238, 255)) * 100
    return win.Frame(400, 60, bytes(data))


class FakeGame:
    """Hive at (0, 0). The field is a square centred on (0, 100)."""

    def __init__(self, fill_per_s=5.0):
        self.t, self.x, self.z, self.bag = 0.0, 0.0, 0.0, 0.0
        self.down, self.clicking, self.converting = set(), False, False
        self.fill, self.presses, self.recent, self.urls = fill_per_s, [], [], []
        self.open, self.front, self.speed = True, True, SPEED
        self.tokens, self.collected, self.spawn_bags, self.hooks = [], [], [], []
        self.trace, self.clicks, self.mouse_at = [], [], None
        self.drawn = {}
        self.pics, self.hidden = [], 0.0        # pictures on screen as (name or needle, x, y)

    def now(self):
        return self.t

    def clock(self):
        return 1_000_000 + self.t

    def exists(self):
        return self.open

    def ready(self):
        return self.open and self.front

    def focus(self):
        pass

    def aim(self):
        pass

    def open_url(self, url):
        self.urls.append(url)
        self.open = True
        self.x = self.z = self.bag = 0.0

    def sleep(self, s):
        self.t += s
        for hook in list(self.hooks):
            hook(self)
        x = sum(MOVES[k][0] for k in self.down if k in MOVES)
        z = sum(MOVES[k][1] for k in self.down if k in MOVES)
        if x or z:
            d = self.speed * s / math.hypot(x, z)
            self.x, self.z = self.x + x * d, self.z + z * d
            self.converting = False
        self.trace.append((self.x, self.z - 100))
        in_field = abs(self.x) <= 30 and abs(self.z - 100) <= 30
        if self.clicking and in_field:
            self.bag = min(100, self.bag + self.fill * s)
        if self.converting:
            self.bag = max(0, self.bag - 20 * s)
        for tok in list(self.tokens):
            if math.hypot(self.x - tok[0], self.z - 100 - tok[1]) < 2.5:
                tok[2] -= s
                if tok[2] <= 0:
                    self.tokens.remove(tok)
                    self.collected.append(tok)

    def key(self, name, down):
        assert self.ready() or not down, "pressed %s while Roblox was not in front" % name
        if down:
            self.presses.append((round(self.t, 2), name))
            self.recent = (self.recent + [name])[-3:]
            self.down.add(name)
            if self.recent == ["esc", "r", "enter"]:
                self.spawn_bags.append(self.bag)
                self.x = self.z = self.bag = 0.0
            if name == "e":
                self.hidden = self.t + 5        # whatever it was, the button goes away
                if math.hypot(self.x, self.z) < 8:
                    self.converting = True
        else:
            self.down.discard(name)

    def mouse(self, down):
        self.clicking = down
        if down and self.mouse_at:
            self.clicks.append(self.mouse_at)
            self.mouse_at = None

    def point(self, fx, fy):
        self.mouse_at = (fx, fy)

    def patch(self, fx, fy, share=0.03):
        return [int(fx * 100) % 7 * 30] * 192

    def size(self):
        return SIZE if self.open else None

    def shown(self):
        """What the game's interface shows now, besides the backpack bar."""
        return self.pics

    def crop(self, x, y, w, h):
        """The interface, drawn the way the game does, on plain green."""
        shown = [("toppollen", SIZE[0] // 2 + 5, 14)] + list(self.shown())
        bar = SIZE[0] // 2 + 59, SIZE[0] // 2 + 279
        there = y <= 6 < y + h and x < bar[1] and bar[0] < x + w
        key = (x, y, w, h, round(self.bag, 1) if there else None, *shown)
        if key in self.drawn:
            return self.drawn[key]
        if len(self.drawn) > 60:
            self.drawn.clear()
        data = solid(w, h, (40, 90, 40))

        def put(px, py, c):
            if x <= px < x + w and y <= py < y + h:
                i = ((py - y) * w + px - x) * 4
                data[i:i + 3] = bytes((c[2], c[1], c[0]))
        colour = bar_colour(self.bag) if there else None
        for px in range(*bar) if there else ():
            put(px, 6, colour)
        for what, left, top in shown:
            n = hud.IMAGES[what] if isinstance(what, str) else what
            for dx, dy, c in n.points:
                put(left + dx, top + dy, c)
        self.drawn[key] = win.Frame(w, h, bytes(data))
        return self.drawn[key]

    def e_shows(self):
        return self.t >= self.hidden

    def region(self, x0, y0, x1, y1):
        return button_frame((x0, y0, x1, y1) == guide.TOP and self.e_shows())

    def frame(self, out_w=None):
        if out_w == 64:         # the ground sliding past, for telling walking from standing
            shift = int(self.x * 3 + self.z * 5)
            return win.Frame(64, 36, b"".join(bytes([(i * 7 + shift) % 256]) * 4
                                              for i in range(64 * 36)))
        return win.Frame(320, 180, bytes(solid(320, 180, (60, 140, 60))))

class Eyes:
    """Live detection of a simulated game, with a real one's delay and frame rate."""

    def __init__(self, game, cfg, delay=0.05, fps=20, label="Smiley"):
        self.g, self.cfg, self.on, self.blind = game, cfg, True, False
        self.label = label
        cfg["detect"].update(enabled=True, model="stand-in.onnx")
        self.delay, self.gap, self.looks, self.next = delay, 1 / fps, [], 0
        game.hooks.append(self.see)

    tune = property(lambda self: self.cfg["detect"])

    def see(self, g):
        if g.t >= self.next:
            self.next = g.t + self.gap
            found = [(self.label, 0.9 if len(t) < 4 else t[3], 0.5 + (t[0] - g.x) / 70 * 9 / 16,
                      0.5 - (t[1] - g.z + 100) / 70, 0.03, 0.05) for t in g.tokens]
            self.looks = self.looks[-20:] + [(g.t, found)]

    def look(self, now):
        old = [look for look in self.looks if look[0] <= now - self.delay]
        if self.blind or not old:
            return None
        return pipeline.Look(old[-1][0], 16 / 9, pipeline.targets(old[-1][1], self.cfg))


def e_uses(game):
    """How often a far trip was begun: the character left the hive."""
    return len(game.spawn_bags)


def straight(key, studs, speed=SPEED):
    s = studs / speed
    return {"events": [[0.0, key, True], [s, key, False]], "speed": speed, "seconds": s}


ROUTES = {"Pine Tree": straight("w", 100), "Pine Tree > Hive": straight("s", 100),
          "Wealth Clock": straight("a", 50), core.JOIN: straight("w", 5)}


def config(**settings):
    cfg = core.defaults()
    cfg["tokens"] = []
    cfg["settings"]["balloon"] = "Never"
    cfg["settings"].update(settings)
    return core.clean(cfg)


def run(game, cfg, hours=0.5, routes_=ROUTES, **kw):
    events, logs = [], []
    cfg["settings"]["run_limit"] = hours
    e = Engine(game, cfg, routes_, log=logs.append, event=lambda k, t: events.append((k, t)), **kw)
    e.run()
    return e, events, logs


class Whole(unittest.TestCase):
    def tearDown(self):
        pass

    def finish(self, game, e):
        self.assertEqual(game.down, set(), "keys left held")
        self.assertFalse(game.clicking)

    def every_pattern(self, part):
        for shape in patterns.names()[part::PARTS]:
            with self.subTest(shape):
                g, cfg = FakeGame(), config()
                cfg["fields"][0]["pattern"] = shape
                e, events, logs = run(g, cfg)
                self.assertEqual(e.status, "Reached the time limit", logs)
                self.assertGreater(e.stats["trips"], 10)
                self.assertGreaterEqual(e.stats["converts"], e.stats["trips"] - 1)
                self.assertGreater(e.stats["bags"] / e.stats["trips"], 0.9)
                # Nothing is thrown away by a reset, apart from crumbs.
                self.assertLess(max(g.spawn_bags), 4)
                self.finish(g, e)

    def test_walks_the_shape_it_was_given(self):
        for shape in patterns.SHAPES:
            with self.subTest(shape):
                g, cfg = FakeGame(0), config()
                cfg["fields"][0].update(pattern=shape, width=10.0, length=6.0, minutes=2.0)
                e = Engine(g, cfg, ROUTES)
                e._mark, e.at_spawn = g.now(), True
                e.travel("Pine Tree")
                g.trace.clear()
                end = e.active + 60
                e.wander(shape, 40.0, 24.0, 3, False, lambda: e.active > end)
                self.assertAlmostEqual(max(p[0] for p in g.trace), 20, delta=1.5)
                self.assertAlmostEqual(max(p[1] for p in g.trace), 12, delta=1.5)
                self.assertLess(math.hypot(e.pos[0] - g.x, e.pos[1] - (g.z - 100)), 1.5)

    def test_chases_tokens_and_stands_on_duped_ones(self):
        for shape in ("Diamond Rings", patterns.SEEKER):
            with self.subTest(shape):
                g, cfg = FakeGame(1), config()
                cfg["tokens"] = [core.new_row("tokens", name="Dupe", dwell=1.5)]
                cfg["fields"][0].update(pattern=shape, minutes=1.0)
                g.tokens = [[9, 7, 1.0], [-11, 4, 1.0], [3, -12, 1.0]]
                e = Engine(g, cfg, ROUTES, eyes=Eyes(g, cfg, label=cfg["tokens"][0]["name"]))
                e._mark = g.now()
                e.gather(e.cfg["fields"][0])
                self.assertEqual(len(g.collected), 3)
                self.assertGreaterEqual(e.stats["tokens"], 3)

    def test_ignores_tokens_when_told_to(self):
        g, cfg = FakeGame(1), config()
        cfg["tokens"] = [core.new_row("tokens")]
        cfg["fields"][0].update(pattern="Stand Still", minutes=0.5, chase=False)
        g.tokens = [[9, 7, 0.1]]
        e = Engine(g, cfg, ROUTES, eyes=Eyes(g, cfg, label=cfg["tokens"][0]["name"]))
        e._mark = g.now()
        e.gather(e.cfg["fields"][0])
        self.assertEqual(g.collected, [])

    def test_token_that_never_goes_away_does_not_trap_it(self):
        g, cfg = FakeGame(), config()
        cfg["tokens"] = [core.new_row("tokens")]
        g.tokens = [[6, 6, 1e9]]
        e, _, _ = run(g, cfg, 0.2)
        self.assertGreater(e.stats["trips"], 3)
        self.assertGreater(max(p[1] for p in g.trace), 14)

    def test_pause_and_focus_loss_do_not_move_the_plan(self):
        g, cfg = FakeGame(), config()
        e = Engine(g, cfg, ROUTES)
        e._mark, e.at_spawn = 0.0, True

        def hook(game):
            if 1.0 < game.t < 1.02 and not e.paused:
                e.toggle_pause()
            if game.t > 5 and e.paused:
                e.toggle_pause()
            game.front = not 6 < game.t < 9
            if e.paused and game.t > 1.2 or not game.front and game.t > 6.1:
                assert not game.down, "held keys while paused"
        g.hooks.append(hook)
        e.travel("Pine Tree")
        self.assertAlmostEqual(g.z, 100, delta=1.5)

    def test_stop_is_quick_and_lets_go(self):
        g, cfg = FakeGame(), config()
        e = Engine(g, cfg, ROUTES)
        g.hooks.append(lambda game: game.t > 40 and e.stop())
        e.run()
        self.assertLess(g.t, 40.1)
        self.assertEqual(e.status, "Stopped")
        self.finish(g, e)

    def test_errand_runs_on_time(self):
        g, cfg = FakeGame(), config()
        clock = next(t for t in cfg["collect"] if t["name"] == "Wealth Clock")
        clock.update(enabled=True, every=10.0)
        last = {}
        e, _, logs = run(g, cfg, 1.0, last=last)
        self.assertIn(e.stats["errands"], (5, 6))
        self.assertIn(clock["id"], last)

    def test_planter_and_bug(self):
        g, cfg = FakeGame(), config()
        cfg["planters"][0].update(enabled=True, route="Pine Tree", every=1000.0, slot="6")
        cfg["bugs"][0].update(enabled=True, route="Pine Tree", every=1000.0)
        cfg["fields"][0]["enabled"] = False
        g.shown = lambda: [("ladybug", 1100, 600)] if e_uses(g) > 1 and g.clicking else []
        e, _, logs = run(g, cfg, 0.1)
        self.assertEqual((e.stats["errands"], e.stats["kills"]), (2, 1), logs)
        self.assertIn("6", [k for _, k in g.presses])
        self.finish(g, e)

    def test_boost_timing(self):
        g, cfg = FakeGame(0.5), config()
        cfg["boosts"] = [core.new_row("boosts", enabled=True, slot="4", every=60),
                         core.new_row("boosts", enabled=True, slot="5", every=1,
                                      gathering=False, converting=False)]
        run(g, cfg, 0.25)
        times = [t for t, k in g.presses if k == "4"]
        self.assertGreater(len(times), 5)
        self.assertTrue(all(b - a >= 59.98 for a, b in zip(times, times[1:])))
        self.assertNotIn("5", [k for _, k in g.presses])

    def test_speed_change_stretches_routes(self):
        g, cfg = FakeGame(), config(move_speed=35.0)
        g.speed = 35.0
        e = Engine(g, cfg, ROUTES)
        e._mark, e.at_spawn = 0.0, True
        e.travel("Pine Tree")
        self.assertAlmostEqual(g.z, 100, delta=1.5)

    def test_rejoins_when_closed(self):
        g, cfg = FakeGame(), config(rejoin=True)
        fired = []

        def crash(game):
            if game.t > 100 and not fired:
                fired.append(1)
                game.open = False
                game.down.clear()
                game.clicking = False
        g.hooks.append(crash)
        e, events, logs = run(g, cfg)
        self.assertEqual(e.stats["rejoins"], 1, logs)
        self.assertEqual(g.urls, ["roblox://placeId=1537690962"])
        self.assertGreater(e.stats["trips"], 8)
        self.assertIn("problem", [k for k, _ in events])

    def test_start_joins_when_roblox_is_closed(self):
        g, cfg = FakeGame(), config()
        g.open = False
        e, _, logs = run(g, cfg, 0.1)
        self.assertEqual(len(g.urls), 1, logs)
        self.assertGreater(e.stats["trips"], 0)
        self.assertEqual(e.stats["rejoins"], 0)

    def test_joining_gives_up_after_three_tries(self):
        g, cfg = FakeGame(), config()
        g.open = False
        g.open_url = g.urls.append
        e, events, _ = run(g, cfg)
        self.assertEqual(len(g.urls), 3)
        self.assertIn("Could not join", events[-1][1])
        self.assertEqual(g.down, set())

    def test_gives_up_clearly_without_rejoin(self):
        g, cfg = FakeGame(0), config()
        e, events, _ = run(g, cfg)
        self.assertEqual(events[-1][0], "error")
        self.assertIn("collected nothing", events[-1][1])
        self.finish(g, e)

    def test_failed_input_still_ends_cleanly(self):
        g, cfg = FakeGame(), config()
        real = g.key

        def key(name, down):
            if g.t > 60 and down:
                raise OSError("refused")
            real(name, down)
        g.key = key
        e, events, _ = run(g, cfg)
        self.assertEqual(events[-1], ("error", "refused"))
        self.finish(g, e)


# In parts, so they can run at the same time.
for _i in range(PARTS):
    setattr(Whole, "test_every_pattern_gathers_and_comes_home_%d" % (_i + 1),
            lambda self, part=_i: self.every_pattern(part))


class Pieces(unittest.TestCase):
    def test_bag(self):
        g = FakeGame()
        for want in (0, 25, 50, 95, 100):
            g.bag = want
            self.assertAlmostEqual(hud.Hud(g).bag(), want, delta=2)
        self.assertIsNone(hud.bag_percent((40, 90, 40)))

    def test_patterns_stay_inside(self):
        for name in patterns.names():
            for reps in (1, 3, 12):
                pts = patterns.points(name, 40, 20, reps)
                self.assertEqual(pts[-1], (0, 0))
                self.assertTrue(all(abs(x) <= 20.01 and abs(z) <= 10.01 for x, z in pts), name)

    def test_custom_pattern(self):
        with tempfile.TemporaryDirectory() as d:
            for name, text in (("Mine", "[[1,1],[-1,-1]]"), ("Bad", "[[5,1]]"), ("Broken", "{")):
                with open(os.path.join(d, name + ".json"), "w") as fh:
                    fh.write(text)
            custom = patterns.load_custom(d)
        self.assertEqual(list(custom), ["Mine"])
        self.assertEqual(patterns.points("Mine", 10, 10, 1, custom)[0], (5, 5))

    def test_recording_tidy(self):
        r = routes.tidy([[2.0, "w", True], [3.0, "d", True], [4.0, "w", False]], 28.0, 5.0)
        self.assertEqual(r["events"], [[0, "w", True], [1, "d", True], [2, "w", False],
                                       [3, "d", False]])
        self.assertIsNone(routes.tidy([], 28.0, 5.0))
        self.assertEqual(core.clean_routes({"a": r}), {"a": r})

    def test_bad_settings_fall_back(self):
        cfg = core.clean({"settings": {"move_speed": "fast", "hive": "Red"},
                          "fields": [{"name": "Rose", "bag": 999}, 5], "bag": {"x0": 1}, "spots": 3})
        self.assertEqual((cfg["settings"]["move_speed"], cfg["settings"]["hive"]), (28.0, "Red"))
        self.assertEqual((cfg["fields"][0]["name"], cfg["fields"][0]["bag"]), ("Rose", 95))
        self.assertEqual(len(cfg["fields"]), 1)
        self.assertFalse({"bag", "spots"} & set(cfg))
        for bad in (float("nan"), float("inf")):
            with self.assertRaises((ValueError, OverflowError)):
                core.check(core.SETTINGS[1], bad)
        self.assertEqual(core.clean(json.loads(json.dumps(core.defaults())))["settings"],
                         core.defaults()["settings"])

    def test_bad_routes_are_dropped(self):
        ok = straight("w", 10)
        bad = {"a": {"events": [[0, "delete", True]], "speed": 28, "seconds": 1},
               "b": {"events": [[2, "w", True], [1, "w", False]], "speed": 28, "seconds": 3},
               "c": {"events": [[0, "w", True]], "speed": 0, "seconds": 1}, "d": 5, "ok": ok}
        self.assertEqual(list(core.clean_routes(bad)), ["ok"])

    def test_store_survives_a_damaged_file(self):
        with tempfile.TemporaryDirectory() as d:
            with open(os.path.join(d, "config.json"), "w") as fh:
                fh.write("{oops")
            s = core.Store(d)
            self.assertTrue(s.notes)
            self.assertTrue(os.path.exists(os.path.join(d, "config.json.damaged")))
            s.save()
            self.assertEqual(core.Store(d).notes, [])

    def test_old_priority_numbers_become_the_order(self):
        old = core.defaults()
        old["tokens"] = [dict(core.new_row("tokens", name=n), priority=p) for n, p in (("a", 2), ("b", 9), ("c", 9), ("d", 5))]
        cfg = core.clean(old)
        self.assertEqual([t["name"] for t in cfg["tokens"]], ["b", "c", "d", "a"])
        self.assertNotIn("priority", cfg["tokens"][0])
        cfg["tokens"].reverse()                     # an order you dragged is kept
        self.assertEqual([t["name"] for t in core.clean(cfg)["tokens"]], ["a", "d", "c", "b"])

    def test_the_top_token_is_fetched_first(self):
        for order in ((0, 1), (1, 0)):
            g, cfg = FakeGame(), config()
            rows = [core.new_row("tokens", name="far"), core.new_row("tokens", name="near")]
            cfg["tokens"] = [rows[i] for i in order]
            e = Engine(g, cfg, ROUTES, eyes=Eyes(g, cfg))
            table = tokens.rules(cfg)
            e._look = lambda: ([(table["far"], 0.9, 0.5), (table["near"], 0.55, 0.5)], 1.0, (0, 0))
            e.tokens((99, 99))
            e.active += 0.15        # past the reaction delay
            self.assertEqual(e.tokens((99, 99))[0][3]["name"], cfg["tokens"][0]["name"])

    def test_sizes_saved_in_studs_become_flowers_once(self):
        old = core.defaults()
        del old["sizes"]
        old["fields"] = [dict(core.new_row("fields"), width=32.0, length=20, radius=12.0)]
        once = core.clean(old)
        for cfg in (once, core.clean(once), core.clean(json.loads(json.dumps(once)))):
            f = cfg["fields"][0]
            self.assertEqual((f["width"], f["length"], f["radius"]), (8.0, 5.0, 3.0))

    def test_one_flower_is_four_studs_of_walking(self):
        g, cfg = FakeGame(), config()
        e, asked = Engine(g, cfg, ROUTES), []
        e._mark, e.at_spawn = 0.0, True
        e.wander = lambda shape, width, length, *rest: asked.append((width, length, rest[-1]))
        e.gather(dict(cfg["fields"][0], width=1, length=5, radius=2))
        self.assertEqual(asked, [(4.0, 20.0, 8.0)])

    def test_preset_leaves_secrets_out(self):
        with tempfile.TemporaryDirectory() as d:
            s = core.Store(os.path.join(d, "data"))
            s.cfg["reports"].update(url="https://discord.com/api/webhooks/1/SECRET", ping="42")
            s.cfg["settings"]["private_server"] = "https://www.roblox.com/x?SECRET"
            s.routes = {"Rose": straight("w", 10)}
            path = os.path.join(d, "p.json")
            s.export(path)
            with open(path) as fh:
                self.assertNotIn("SECRET", fh.read())
            s.routes = {}
            s.import_(path)
            self.assertIn("Rose", s.routes)
            self.assertIn("SECRET", s.cfg["reports"]["url"])

    def test_problems(self):
        cfg = config()
        self.assertEqual(core.problems(cfg, ROUTES), [])
        self.assertEqual(len(core.problems(cfg, {})), 2)
        cfg["fields"][0]["back"] = "Reset"
        self.assertEqual(len(core.problems(cfg, {})), 1)
        cfg["fields"][0].update(pattern=patterns.SEEKER)
        self.assertTrue(any("Token Seeker" in p for p in core.problems(cfg, ROUTES)))
        self.assertGreater(len(core.problems(core.defaults(), {})), 1)

    def test_server_links(self):
        base = "https://www.roblox.com/"
        self.assertEqual(core.server_url(base + "games/1537690962/x?privateServerLinkCode=12-ab"),
                         "roblox://placeId=1537690962&linkCode=12-ab")
        self.assertIn("share_links", core.server_url(base + "share?code=abc&type=Server"))
        for bad in ("https://evil.com/?privateServerLinkCode=1", "file:///c:/x",
                    "https://notroblox.com/?code=1&type=Server", base + "?code=a b&type=Server"):
            with self.assertRaises(ValueError):
                core.server_url(bad)

    def test_report(self):
        self.assertTrue(report.valid("https://discord.com/api/webhooks/123/abc-DEF_1"))
        self.assertFalse(report.valid("https://discord.com.evil.com/api/webhooks/123/abc"))
        body = report.build("error", "x", ping="42")
        self.assertEqual(body["allowed_mentions"]["users"], ["42"])
        self.assertNotIn("content", report.build("report", "x", ping="42"))
        url = "https://discord.com/api/webhooks/123/SECRET"
        with mock.patch("urllib.request.urlopen", side_effect=OSError(url)):
            with self.assertRaises(RuntimeError) as got:
                report.post(url, body)
        self.assertNotIn("SECRET", str(got.exception))
        with mock.patch("urllib.request.urlopen") as sent:
            report.post(url, body, b"PNGDATA")
        req = sent.call_args[0][0]
        mark = re.search("boundary=(.+)", req.get_header("Content-type")).group(1).encode()
        self.assertEqual(req.data.count(b"--" + mark), 3)

    def test_png(self):
        png = win.Frame(2, 1, bytes((1, 2, 3, 255, 4, 5, 6, 255))).png()
        self.assertEqual(struct.unpack(">II", png[16:24]), (2, 1))
        size = struct.unpack(">I", png[33:37])[0]
        self.assertEqual(zlib.decompress(png[41:41 + size]), bytes((0, 3, 2, 1, 6, 5, 4)))

    def test_screen_copy(self):
        frame = win.capture(0, 0, 200, 100, 50, 25)
        self.assertEqual((frame.w, frame.h, len(frame.data)), (50, 25, 5000))


if __name__ == "__main__":
    unittest.main()
