"""Built-in paths, camera turns, landmark checks and lining up, in a small simulated map."""
import json
import math
import os
import random
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.dirname(HERE)]
from diamondbee import atlas, core, guide, landmarks, patterns, win  # noqa: E402
from diamondbee.app import Controller, Refused  # noqa: E402
from diamondbee.engine import ENTER, Engine  # noqa: E402
from diamondbee.reader import Line  # noqa: E402
from test_diamondbee import FakeGame, config, straight  # noqa: E402

PARTS = 5
random.seed(7)
GROUND = [[tuple(random.randrange(30, 220) for _ in range(3)) for _ in range(97)] for _ in range(89)]


class World(FakeGame):
    """Studs from the pad of hive slot 1. Walking follows the camera. `yaw` 0 looks at the
    hives, the way the paths expect; the hive's own colours show only when it is 4."""

    def __init__(self, slot=3, yaw=4, reads=True, lights=1.0):
        super().__init__()
        self.slot, self.yaw, self.start_yaw, self.lights = slot, yaw, yaw, lights
        self.pads = [(-9.2 * 4 * (s - 1), 0) for s in range(1, 7)]
        self.buttons = [(*self.pads[slot - 1], 5, "Make Honey"), (44, 24, 5, "Use Red Cannon")]
        self.reads, self.zoom, self.resets, self.taps = reads, 0, 0, []
        self.x, self.z = self.pads[slot - 1]
        self.see_hive, self.slips = True, []

    def close(self):
        pass

    def key(self, name, down):
        if down:
            self.yaw += {".": 1, ",": -1}.get(name, 0)
            self.zoom += name == "o"
            if name in "e.,":
                self.taps.append((name, self.button()))
        super().key(name, down)
        if down and self.recent == ["esc", "r", "enter"]:
            self.x, self.z = self.pads[self.slot - 1]
            self.resets += 1

    def sleep(self, s):
        self.t += s
        for hook in list(self.hooks):
            hook(self)
        ahead = ("w" in self.down) - ("s" in self.down)
        right = ("d" in self.down) - ("a" in self.down)
        if ahead or right:
            d = self.speed * s / math.hypot(ahead, right)
            a = self.yaw * math.pi / 4
            self.x += d * (right * math.cos(a) + ahead * math.sin(a))
            self.z += d * (ahead * math.cos(a) - right * math.sin(a))
        if self.clicking:
            self.bag = min(100, self.bag + self.fill * s)
        elif "e" in self.down:
            self.bag = 0

    def button(self):
        return next((t for x, z, r, t in self.buttons if math.hypot(self.x - x, self.z - z) <= r), "")

    def region(self, x0, y0, x1, y1):
        data = bytearray(bytes((40, 90, 40, 0)) * (400 * 60))
        if self.button():
            for y in range(20, 28):
                data[(y * 400 + 150) * 4:(y * 400 + 250) * 4] = bytes((242, 238, 238, 0)) * 100
        return win.Frame(400, 60, bytes(data))

    def read(self, frame, grow=1):
        return [Line(self.button(), 100, 30, 80, 10)] if self.button() and self.reads else []

    def frame(self, out_w=None):
        w = out_w or 320
        h = w * 9 // 16
        if w == 480:
            data = bytearray(bytes((40, 90, 40, 0)) * (w * h))
            if self.see_hive and self.yaw % 8 == 4 and self.z < 10:
                for y in range(h - 20, h - 8):
                    data[(y * w + 200) * 4:(y * w + 240) * 4] = bytes((0x0c, 0x8f, 0xd2, 0)) * 40
            return win.Frame(w, h, bytes(data))
        a, out, step = self.yaw * math.pi / 4, bytearray(), 70 / h
        c, s = math.cos(a), math.sin(a)
        for y in range(h):
            for x in range(w):
                right, ahead = (x - w / 2) * step, (h / 2 - y) * step
                gx, gz = self.x + right * c + ahead * s, self.z + ahead * c - right * s
                r, g, b = GROUND[int(gz // 5) % 89][int(gx // 5) % 97]
                out += bytes((int(b * self.lights), int(g * self.lights), int(r * self.lights), 0))
        return win.Frame(w, h, bytes(out))


def setup(world, own=None, marks=None, **settings):
    logs, events = [], []
    cfg = config(**dict({"hive_slot": world.slot, "move_speed": 28.0, "reset_wait": 3.0}, **settings))
    e = Engine(world, cfg, atlas.book(own), log=logs.append, event=lambda *a: events.append(a),
               reader=world if world.reads else None, marks=marks)
    e._mark = world.now()
    return e, logs, events


def turned(name, slot=3, bees=25):
    """How far the camera has turned at the end, in steps of 45 degrees."""
    n = 0
    for kind, what in atlas.build(name, slot, bees, 28.0):
        for s in what.steps if kind == "walk" else ():
            n += sum({".": 1, ",": -1}.get(k, 0) for k, down in s.events if down)
    return n % 8


class Converted(unittest.TestCase):
    def test_every_place_is_there(self):
        for f in core.GAME_FIELDS:
            for tail in ("", " (Cannon)", " (Glider)", " > Hive", " (Planter)"):
                self.assertIn(f + tail, atlas.NAMES)
        cfg = core.defaults()
        for kind in ("collect", "bugs", "bosses"):
            for t in cfg[kind]:
                self.assertIn(t["route"], atlas.NAMES)
        self.assertEqual(len(patterns.NATRO), 15)
        self.assertTrue(set(patterns.NATRO) <= set(patterns.names()))

    def test_every_path_starts_and_ends_with_no_key_down(self):
        for name in atlas.PATHS:
            for slot in range(1, 7):
                for bees, speed in ((8, 20.0), (25, 28.0), (50, 36.0)):
                    held = set()
                    for kind, what in atlas.build(name, slot, bees, speed):
                        self.assertFalse(held, name)      # also before every cannon and check
                        for s in what.steps if kind == "walk" else ():
                            self.assertGreaterEqual(s.length, 0, name)
                            for k, down in s.events:
                                self.assertIn(k, win.KEYS)
                                (held.add if down else held.discard)(k)
                    self.assertFalse(held, name)

    def test_walks_home_undo_the_camera(self):
        """Every way to a field must leave the camera as its walk home expects."""
        for f in core.GAME_FIELDS:
            for bees in (8, 25, 50):
                ends = {turned(f, bees=bees), turned(f + " (Cannon)", bees=bees) if f + " (Cannon)" in atlas.PATHS
                        else turned(f, bees=bees)}
                self.assertEqual(len(ends), 1, f)
                self.assertEqual((ends.pop() + turned(f + " > Hive", bees=bees)) % 8, 0, f)

    def test_your_own_recording_wins(self):
        book = atlas.book({"Rose": straight("w", 10)})
        self.assertFalse(atlas.built_in(book["Rose"]))
        self.assertTrue(atlas.built_in(book["Bamboo"]))


def play_part(part):
    def test(self):
        for name in sorted(atlas.PATHS)[part::PARTS]:
            w = World(slot=2)
            w.fill = 0
            e, logs, _ = setup(w, landmarks=False)
            want = sum(s.length for kind, what in atlas.build(name, 2, 25, 28.0) if kind == "walk"
                       for s in what.steps if s.by_distance)
            home, near = name.endswith(core.HOME), []
            if home:
                # There are no walls here, so put it by the pads where the real walk ends.
                e._find_pad = lambda: near.append(True)
                e.play(name)
            else:
                e.travel(name)
            self.assertGreaterEqual(e.walked, want - 1, name)
            self.assertFalse(w.down, name)
            self.assertFalse([t for t in logs if "not found" in t], name)
    return test


class PlaysEveryPath(unittest.TestCase):
    pass


for _i in range(PARTS):
    setattr(PlaysEveryPath, "test_part_%d" % (_i + 1), play_part(_i))


class Camera(unittest.TestCase):
    def test_turns_to_the_hives_from_either_side(self):
        for yaw in (0, 4):
            w = World(yaw=yaw)
            e, _, _ = setup(w)
            e.reset()
            e.face()
            self.assertEqual(w.yaw % 8, 0)
            self.assertGreaterEqual(w.zoom, 5)
            self.assertEqual(e.pitch, 0)

    def test_says_so_when_the_hive_is_never_seen(self):
        w = World()
        w.see_hive = False
        e, _, _ = setup(w)
        e.at_spawn = True
        with self.assertRaisesRegex(RuntimeError, "Camera after a reset"):
            e.travel("Bamboo")
        self.assertFalse(w.down)

    def test_puts_the_camera_back_before_a_recorded_route(self):
        w = World(yaw=4)
        e, _, _ = setup(w, {"Rose": straight("w", 30)}, landmarks=False)
        e.travel("Tunnel Bear")
        e.travel("Rose")
        self.assertEqual((w.yaw % 8, e.pitch), (4, 0))

    def test_field_turn_is_undone(self):
        e, _, _ = setup(World(), {"Spider": straight("w", 30)})
        row = core.new_row("fields", name="Pine Tree")
        self.assertEqual(e.field_turns(row), -2)
        self.assertEqual(e.field_turns(dict(row, turns=3)), 3)
        self.assertEqual(e.field_turns(dict(row, name="Spider")), 0)


class Slot(unittest.TestCase):
    def test_finds_every_slot_at_every_speed_and_remembers_it(self):
        for slot in range(1, 7):
            for speed in (28.0, 32.0, 28.0 * 1.6):
                w = World(slot=slot)
                w.speed = speed
                e, logs, events = setup(w, landmarks=False, hive_slot=7 - slot, move_speed=speed)
                e.find_hive = True
                e.travel("Rose (Cannon)")
                self.assertEqual(e.slot, slot, logs)
                self.assertEqual(w.resets, 1)               # straight on from the cannon
                self.assertIn(("e", "Use Red Cannon"), w.taps)
                e.travel("Rose")
                self.assertEqual(sum("You are in hive slot" in t for t in logs), 1)
                self.assertEqual(events, [])                # only remembered, not saved

    def test_a_walk_after_finding_it_starts_at_the_hive_and_comes_home(self):
        for slot in (2, 5):
            ends = []
            for find in (False, True):
                w = World(slot=slot)
                e, _, _ = setup(w, landmarks=False, hive_slot=0 if find else slot)
                e.travel("Pine Tree")
                ends.append((w.x, w.z))
                e.play("Pine Tree > Hive")
                self.assertEqual(w.button(), "Make Honey")
            self.assertLess(math.dist(*ends), 3)
            self.assertEqual(e.slot, slot)

    def test_a_platform_that_needs_a_jump(self):
        for slot in (1, 4, 6):
            w = World(slot=slot)

            def ledge(game):
                if game.x > 21 and "space" not in game.down and not game.passed:
                    game.x = 21
                game.passed = game.passed or game.x > 22
            w.passed = False
            w.hooks.append(ledge)
            e, _, _ = setup(w, landmarks=False)
            e.find_hive = True
            e.travel("Rose (Cannon)")
            self.assertEqual(e.slot, slot)

    def test_without_a_cannon_it_uses_the_one_from_settings(self):
        w = World(slot=3)
        w.buttons = w.buttons[:1]
        e, logs, _ = setup(w, landmarks=False)
        e.find_hive = True
        e.travel("Pine Tree")
        self.assertEqual(e.slot, 3)
        self.assertTrue(any("slot 3 from Settings" in t for t in logs))
        e, logs, _ = setup(w, landmarks=False, hive_slot=0)
        with self.assertRaisesRegex(RuntimeError, "could not be found"):
            e.travel("Pine Tree")


class Prompts(unittest.TestCase):
    def test_finds_the_cannon_from_every_slot(self):
        for slot in range(1, 7):
            for reads in (True, False):
                w = World(slot=slot, reads=reads)
                e, _, _ = setup(w, landmarks=False)
                e.travel("Rose (Cannon)")
                self.assertIn(("e", "Use Red Cannon"), w.taps)
                self.assertEqual(w.resets, 1)

    def test_walks_when_there_is_no_cannon(self):
        w = World()
        w.buttons = w.buttons[:1]
        e, logs, _ = setup(w, landmarks=False)
        self.assertEqual(e.travel("Rose (Cannon)"), "Rose")
        self.assertTrue(any("Walking to Rose instead" in t for t in logs))
        self.assertEqual(w.resets, 4)

    def test_steps_over_to_the_e_button(self):
        w = World()
        e, _, _ = setup(w)
        e.travel("Black Bear")
        x, z = w.x, w.z
        w = World()
        w.buttons.append((x + 8, z + 3, 5, "Talk to Black Bear"))
        e, logs, _ = setup(w)
        e.travel("Black Bear")
        self.assertEqual(w.button(), "Talk to Black Bear")
        self.assertTrue(any("Stepped over" in t for t in logs))
        self.assertEqual(w.resets, 1)

    def test_no_button_tries_once_more_then_goes_on(self):
        w = World()
        e, logs, _ = setup(w)
        e.travel("Black Bear")
        self.assertEqual(w.resets, 2)
        self.assertTrue(any("Pressing E anyway" in t for t in logs))

    def test_finds_the_pad_or_resets(self):
        for slot in (2, 6):
            w = World(slot=slot, yaw=0)
            w.x, w.z = 30, 0
            e, _, _ = setup(w)
            e._find_pad()
            self.assertEqual((w.button(), w.resets), ("Make Honey", 0))
        w = World()
        w.x, w.z, w.buttons = 30, 0, []
        e, _, _ = setup(w)
        e._find_pad()
        self.assertEqual(w.resets, 1)

    def test_claims_the_chosen_hive_or_another(self):
        for free in (4, 2):
            w = World(slot=4, yaw=0)
            w.pads = [(0, 0)] * 6           # everybody appears in the middle
            w.x = w.z = 0
            e, _, _ = setup(w)
            for keys, tiles in atlas.CLAIM[free if free == 4 else 1]:
                x = ("d" in keys) - ("a" in keys)
                z = ("w" in keys) - ("s" in keys)
                w.x += x * tiles * 4 / math.hypot(x, z)
                w.z += z * tiles * 4 / math.hypot(x, z)
            w.buttons = [(w.x - (9.2 * 4 if free == 2 else 0), w.z, 5, "Claim Hive")]
            w.x = w.z = 0
            e, _, events = setup(w)
            e.play(core.JOIN)
            self.assertIn(("slot", str(free)), events)
            self.assertIn(("e", "Claim Hive"), w.taps)


    def test_every_beesmas_stop_has_a_path_and_a_row(self):
        rows = {r["route"]: r for r in core.defaults()["collect"]}
        for name, minutes in core.BEESMAS.items():
            self.assertIn(name, atlas.NAMES)
            self.assertEqual((rows[name]["every"], rows[name]["enabled"]), (minutes, False))
            self.assertTrue(atlas.build(name, 3, 25, 28.0))
        self.assertTrue(set(atlas.LOOT) <= set(core.BEESMAS))

    def test_beesmas_rows_are_added_once(self):
        old = core.defaults()
        del old["beesmas"]
        old["collect"] = [core.new_row("collect", name="Mine", route="Stockings", every=77.0)]
        cfg = core.clean(old)
        self.assertEqual(len(cfg["collect"]), len(core.BEESMAS))
        self.assertEqual(cfg["collect"][0]["every"], 77.0)
        del cfg["collect"][3:]
        self.assertEqual(len(core.clean(cfg)["collect"]), 3)

    def test_walks_over_what_beesmas_machines_drop(self):
        for name in atlas.LOOT:
            with self.subTest(name):
                w = World()
                e, _, _ = setup(w)
                e.travel(name)
                x, z, w.trace = w.x, w.z, []
                far = [0.0]
                w.hooks.append(lambda g: far.__setitem__(0, max(far[0], math.hypot(g.x - x, g.z - z))))
                e.pick_up(name)
                self.assertTrue(12 < far[0] < 60, far)
                self.assertEqual(w.down, set())

    def summon(self, spot, text="Summon a level 3 Snowbear"):
        w = World()
        e, _, _ = setup(w)
        e.travel("Spider")
        w2 = World()
        if spot:
            w2.buttons.append((w.x + spot[0], w.z + spot[1], 6, text))
        e, logs, _ = setup(w2)
        fought = []
        e.fight = lambda name, *a: fought.append(name)
        row = core.new_row("collect", name="Snowbear Summoner", route="Snowbear Summoner", every=90.0)
        e.errand("collect", row)
        return w2, e, logs, fought

    def test_finds_the_snowbear_summoner_wherever_it_is(self):
        for spot in ((36, 10), (-31, 0), (5, 43), (-20, -36)):
            with self.subTest(spot):
                w, e, logs, fought = self.summon(spot)
                self.assertIn(("e", "Summon a level 3 Snowbear"), w.taps, logs)
                self.assertEqual(fought, ["Snowbear"])

    def test_never_presses_another_button_there(self):
        for spot, text in (((36, 10), "Talk to Somebody"), (None, "")):
            w, e, logs, fought = self.summon(spot, text)
            self.assertNotIn("Talk to Somebody", [t for _, t in w.taps])
            self.assertEqual(fought, [])
            self.assertTrue(any("not found" in line for line in logs), logs)

    def no_hive(self, **kw):
        """A world where you own nothing yet: slot 4's pad says Claim Hive."""
        w = World(slot=4, yaw=0)
        w.pads, w.x, w.z = [(0, 0)] * 6, 0, 0
        x = z = 0
        for keys, tiles in atlas.CLAIM[4]:
            right, ahead = ("d" in keys) - ("a" in keys), ("w" in keys) - ("s" in keys)
            x += right * tiles * 4 / math.hypot(right, ahead)
            z += ahead * tiles * 4 / math.hypot(right, ahead)
        w.buttons = [(x, z, 5, "Claim Hive")]
        return (w, *setup(w, **kw))

    def test_start_claims_a_hive_only_when_you_have_none(self):
        w, e, logs, events = self.no_hive()
        e._claim_if_none()
        self.assertIn(("slot", "4"), events)
        w, e, logs, events = self.no_hive(auto_claim=False)
        e._claim_if_none()
        self.assertEqual((events, w.taps), ([], []))
        w, e, logs, events = self.no_hive()
        w.buttons = [(0, 0, 5, "Make Honey")]
        e._claim_if_none()
        self.assertEqual((events, w.taps), ([], []))

    def test_join_button_opens_the_link_and_claims(self):
        link = "https://www.roblox.com/games/1537690962/x?privateServerLinkCode=12-ab"
        for already_open in (False, True):
            w, e, logs, events = self.no_hive(private_server=link, hive_slot=4)
            w.open = already_open
            e.run(ENTER)
            self.assertEqual(w.urls, ["roblox://placeId=1537690962&linkCode=12-ab"])
            self.assertIn(("slot", "4"), events)
            self.assertEqual(e.status, "Joined your private server", logs)
            self.assertFalse(any("12-ab" in line for line in logs))


class Lining(unittest.TestCase):
    def shot(self, x, z, lights=1.0, yaw=0):
        w = World(yaw=yaw, lights=lights)
        w.x, w.z = 300 + x, 300 + z
        return landmarks.take(w.frame(96))

    def test_measures_how_far_off_it_is(self):
        scale, here = 70 / 54, self.shot(0, 0)
        for x, z in ((0, 0), (4, 0), (-6, 3), (9, -7), (-2, 8)):
            score, right, down = landmarks.compare(self.shot(x, z), here)
            self.assertGreater(score, 0.6, (x, z))
            self.assertAlmostEqual(right * scale, x, delta=1.2)
            self.assertAlmostEqual(-down * scale, z, delta=1.2)
        # It gets dark, which is not a different place. Another place is.
        self.assertGreater(landmarks.compare(self.shot(4, 0, 0.5), here)[0], 0.6)
        self.assertLess(landmarks.compare(self.shot(150, 90), here)[0], 0.4)

    def test_learns_only_what_agrees(self):
        m, scale = landmarks.Marks(), 70 / 54
        m.add("A#1", self.shot(150, 0), scale)          # one odd trip
        self.assertEqual(m.find("A#1", self.shot(0, 0), scale), ("unsure",))
        m.add("A#1", self.shot(0, 0), scale)
        self.assertEqual(m.find("A#1", self.shot(0, 0), scale), ("unsure",))
        m.add("A#1", self.shot(2, 0), scale)
        kind, right, ahead = m.find("A#1", self.shot(7, -4), scale)
        self.assertEqual(kind, "near")
        self.assertAlmostEqual(right, 6, delta=1.3)     # the right spot is between the two
        self.assertAlmostEqual(ahead, -4, delta=1.3)
        m.add("A#1", self.shot(1, 1), scale)
        self.assertEqual(m.find("A#1", self.shot(90, 200), scale), ("lost",))
        self.assertEqual(m.known("A"), 1)
        again = landmarks.unpack(json.loads(json.dumps(landmarks.pack(m.table))))
        self.assertEqual(landmarks.Marks(again).find("A#1", self.shot(7, -4), scale)[0], "near")
        m.forget("A")
        self.assertEqual(m.known("A"), 0)

    def test_bad_picture_files_are_dropped(self):
        self.assertEqual(landmarks.unpack({"A": [5, {"w": 73}], "B": "x"}), {})
        with self.assertRaises(ValueError):
            landmarks.unpack([])

    def trips(self, name, slip):
        """Three good trips, then one that is pushed aside half way. Returns the last error in studs."""
        marks, spots = landmarks.Marks(), []
        for trip in range(4):
            w = World()
            if trip == 3:
                state = {"moved": 0.0}

                def push(g, state=state):
                    if g.t > 14 and state["moved"] < 1:
                        g.x, g.z, state["moved"] = g.x + slip[0], g.z + slip[1], 1
                w.hooks.append(push)
            e, logs, _ = setup(w, marks=marks)
            e.travel(name)
            spots.append((w.x, w.z))
        return math.hypot(spots[3][0] - spots[0][0], spots[3][1] - spots[0][1]), logs, w

    def test_a_push_on_the_way_is_corrected(self):
        off, logs, _ = self.trips("Mushroom", (7, -5))
        self.assertLess(off, 2.5)
        self.assertTrue(any("Lined up again" in t for t in logs), logs)

    def test_a_big_push_starts_the_walk_again(self):
        off, logs, w = self.trips("Mushroom", (150, 90))
        self.assertLess(off, 2.5)
        self.assertEqual(w.resets, 2)

    def test_pattern_walks_back_to_its_middle(self):
        ends = {}
        for on in (True, False):
            w = World()
            e, _, _ = setup(w, landmarks=on)
            w.x, w.z, state = 300, 300, [False]

            def push(g, state=state):
                if g.t > 30 and not state[0]:
                    g.x, state[0] = g.x + 9, True
            w.hooks.append(push)
            e.centre()
            end = e.active + 100
            e.wander("Squares", 24, 24, 3, False, lambda: e.active >= end)
            e.go(0, 0)
            ends[on] = math.hypot(w.x - 300, w.z - 300)
        self.assertGreater(ends[False], 7)
        self.assertLess(ends[True], 2.5)

    def test_pictures_of_an_empty_trip_are_forgotten(self):
        e, _, _ = setup(World())
        e.shots = [("A#1", self.shot(0, 0), 1.3)]
        e.learn(False)
        self.assertEqual((e.shots, e.marks.table), ([], {}))


class WholeTrip(unittest.TestCase):
    def test_gathers_and_comes_home_with_nothing_recorded(self):
        w = World(slot=1)
        cfg_fields = {"minutes": 1.0, "back": "Walk", "sprinkler": False, "chase": False}
        e, logs, _ = setup(w)
        row = dict(e.cfg["fields"][0], name="Pine Tree", **cfg_fields)
        e.gather(row)
        self.assertEqual(e.stats["trips"], 1)
        self.assertFalse(w.down)
        self.assertEqual(w.button(), "Make Honey")

    def test_a_long_run_with_nothing_recorded(self):
        for way in ("Walk", "Cannon"):
            w = World(slot=5)
            e, logs, _ = setup(w, run_limit=0.25)
            e.cfg["fields"] = [dict(e.cfg["fields"][0], name=n, minutes=1.0, way=way, chase=False)
                               for n in ("Bamboo", "Rose", "Coconut")]
            e.run()
            self.assertEqual(e.status, "Reached the time limit", logs)
            self.assertGreaterEqual(e.stats["trips"], 5)
            self.assertEqual(len([k for k in e.marks.table if k.endswith("#end")]), 3)
            self.assertFalse(w.down)

    def test_own_way_there_does_not_use_the_built_in_way_back(self):
        w = World()
        e, logs, _ = setup(w, {"Pine Tree": straight("w", 60)})
        e.gather(dict(e.cfg["fields"][0], name="Pine Tree", minutes=0.5, back="Walk", chase=False))
        self.assertTrue(any("no way back" in t for t in logs))
        self.assertEqual(w.resets, 2)

    def test_planter_spot_is_remembered(self):
        for own, want in ((None, "Rose (Planter)"), ({"Rose": straight("w", 60)}, None)):
            w = World()
            e, _, _ = setup(w, own)
            went = []
            e.travel = lambda name, *a, **k: went.append(name)
            e.plan.update(auto=True, owned={"Petal": {"slot": "5", "fields_off": []}})
            e.plan["goals"] = [[n, 100 if n == core.planters.NECTAR_OF["Rose"] else 0] for n, _ in e.plan["goals"]]
            e.plan["fields_off"] = [f for f in core.planters.NECTAR_OF if f != "Rose"]
            self.assertTrue(e.tend())
            self.assertEqual(went, [want or "Rose"])
            c = e.garden["cycles"][0]
            c["grown"] = c["hours"]
            e.garden = core.planters.clean_state(json.loads(json.dumps(e.garden)))
            e.tend()
            self.assertEqual(went[:2], [want or "Rose"] * 2)


class App(unittest.TestCase):
    def test_nothing_needs_recording(self):
        with tempfile.TemporaryDirectory() as d:
            c = Controller(d, io=World(), hotkeys=False)
            try:
                cfg = c.store.cfg
                for kind in ("collect", "bugs"):
                    for t in cfg[kind]:
                        t["enabled"] = True
                found = core.problems(cfg, c.routes)
                self.assertEqual(found, [])         # the slot is found on the first trip
                c.set_value("settings", "hive_slot", 3)
                self.assertEqual(core.problems(cfg, c.routes), [])
                rows = {r["name"]: r for r in c.config()["routes"]}
                self.assertEqual((rows["Bamboo"]["built"], rows["Bamboo"]["seconds"]), (True, None))
                c.store.marks.table["Bamboo#end"] = [{"shot": Lining().shot(0, 0), "at": [0, 0], "group": 1}]
                self.assertEqual(c.store.marks.known("Bamboo"), 1)
                c.forget_marks("Bamboo (Glider)")       # the same as (Cannon), which has none
                self.assertEqual(c.store.marks.known("Bamboo"), 1)
                c.forget_marks("Bamboo")
                self.assertEqual(c.store.marks.known("Bamboo"), 0)
                self.assertTrue(guide.CAMERA[0])
            finally:
                c.close()


if __name__ == "__main__":
    unittest.main()
