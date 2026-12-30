"""The macro itself. It reaches the game only through `io`, so the tests can run
whole nights against a simulated one."""
import copy
import math
import re
import threading
from collections import deque

from . import atlas, autopilot, comb, core, judge, landmarks, log as reading, memory, movement, paths, patterns, planters, progress, vision
from .extras import Extras
from .guide import Astray, Guide, NoCannon
from .reader import NoReader
from .hud import DEFEATED
from .senses import AGAIN, BLESSING, BUSY, Died, Senses
from .tent import Tent

STEP = 0.01          # longest sleep, so stop and pause react at once
LOOK = 0.12          # seconds between looks for tokens
LIVE = 0.02          # the same while live detection steers, so a lost target stops it at once
CLOSE = 0.35         # studs: near enough to a pattern point
REACH = 1.8          # studs: standing on a token
MOVES = paths.MOVES
SNAG_LOOK = 0.4      # seconds between checks that the view still changes on a route
SNAG_AFTER = 3       # this many still pictures in a row means stuck
SNAG_STILL = 1.0     # average colour change (0-255) that counts as still
DRIFT_LOOK = 1.0     # seconds between looks for the Supreme Saturator
DRIFT_MAX = 25.0     # studs: a bigger error is somebody else's
STALE = 40.0         # seconds: no token stays this long, so it is part of the field
BALLOON_MAX = 600.0  # seconds: the longest wait for a balloon
LOAD_MAX = 180.0     # seconds: the longest wait for the game to load


ALL = object()       # run(test=ALL) plays every path there is
SCAN = object()      # run(test=SCAN) reads the Quest and Inventory tabs
ENTER = object()     # run(test=ENTER) joins your server and claims a hive
ROLL = object()      # run(test=ROLL) keeps rolling the box that is open
SCROLLS = 120        # the most scrolls for one list


class Stopped(Exception):
    pass


REST = 30 * 60           # seconds a place that keeps failing is left alone
NOTHING = 30 * 60        # seconds without collecting anything before it starts over
LONGEST = 20.0           # minutes a field trip may grow to
SPRINKLERS = {"sprinkler2": 2, "sprinkler3": 3, "sprinkler4": 4}     # how many may stand at once


class Lost(Exception):
    """The game closed, or stopped responding."""


class Snagged(Exception):
    """Stuck on something during a route, and jumping did not help."""


def _wait_for(t, kind, done, now, bonus):
    """Seconds until a trip is due. Zero or less means now."""
    if t.get("minute", -1) >= 0:
        mark = (now - t["minute"] * 60) // 3600 * 3600 + t["minute"] * 60
        # Worth going for ten minutes after the mark, once.
        return mark - now if done < mark and now - mark < 600 else mark + 3600 - now
    every = t["every"] * 60 * (1 - bonus / 100 if kind == "bugs" else 1)
    return done + every - now


def due(cfg, last, now):
    """Errands as (seconds until due, kind, trip), soonest first."""
    out = []
    for kind in core.TRIPS:
        for t in cfg[kind]:
            if t["enabled"]:
                done = last.get(t["id"], 0)
                # A clock change must not postpone an errand for days.
                done = 0 if done > now else done
                bonus = cfg["settings"]["respawn_bonus"]
                out.append((_wait_for(t, kind, done, now, bonus), kind, t))
    return sorted(out, key=lambda d: d[0])


class Engine(Extras, Guide, Senses, Tent):
    def __init__(self, io, cfg, routes, last=None, custom=None, log=None, event=None,
                 save_last=None, eyes=None, speed=None, garden=None, save_garden=None,
                 reader=None, save_scan=None, quests=None, marks=None):
        self.io, self.cfg, self.routes = io, copy.deepcopy(cfg), copy.deepcopy(routes)
        self.set = self.cfg["settings"]
        # Asked again every frame, so a new walk speed counts from the next one.
        self._begin_senses(speed or (lambda: paths.read_speed(self.cfg)))
        self.asking, self.grown = False, None    # we opened a question box; growth seen on a planter
        self.last = last if last is not None else {}
        self.custom = custom or {}
        self.log = log or (lambda text: None)
        self.event = event or (lambda kind, text: None)
        self.save_last = save_last or (lambda: None)
        self.anchored, self.drift_at, self.fixed = False, 0.0, 0.0
        self.sightings = []         # tokens in view as [x, z, first seen, last seen, name]
        self.plan = self.cfg["planner"]
        self.garden = garden if garden is not None else planters.blank_state()
        self.save_garden = save_garden or (lambda: None)
        self.reader, self.save_scan = reader, save_scan or (lambda found: None)
        self.marks = marks or landmarks.Marks()  # how the checkpoints look
        self.shots, self.strict = [], False      # pictures of this trip; may it still turn back?
        self.mapped, self.yaw, self.pitch = False, 0, 0      # camera turns since the last reset
        self.middle, self.lost_looks, self.look_at, self.scale = None, 0, 0.0, 1.0
        self.sought = None               # whether a button without a known place was found
        self.edge, self.push, self.square_every = (0.0, 0.0), 0.0, 0     # lining up on a field's edge
        self.scanned_at = None
        self.quests = copy.deepcopy(quests)      # what the last scan found
        self.got, self.used = {}, {}             # when each token was reached; visits per machine
        self.hopped_at = self.robo_at = None
        self.robo_runs = 0
        self.order, self.here = None, ""         # an alt's field from the main account; this field
        self.grown_at = 0.0          # running time already counted as planter growth
        self.locked = False          # shift lock is on because we pressed it
        self.stay = False            # testing a walk home: never reset
        self.slot = None             # your hive slot once it was found; forgotten when the macro stops
        self.find_hive, self.slot_doubt = False, False   # a real run finds it by itself; one second look at most
        self.brewing, self.cook_at, self.cant_cook = None, 0.0, set()    # the plan's Blender work
        self.plan_field = ""
        self.own = None              # Auto Progression is on: your own settings, to choose from again
        self.look_hive = True        # count the bees once
        self.tent_off, self.tent_at, self.tent_tries = False, 0.0, 0
        self.help_folder = None      # where pictures of what went wrong are kept
        self.goal, self.trips_failed = "", {}    # where it is walking to; what went wrong there, times
        self.speed_fix, self.good_at = 1.0, 0.0  # your real walk speed against the one in Settings; last thing collected
        self.snags, self.balloon_at, self.told = 0, None, {}
        self.sideways = ("d", "a")   # keys used by the last sidestep
        self.pictures = None         # a folder to keep pictures of the Coconut Crab in
        self.eyes = eyes             # live detection: see detect/pipeline.py
        self.tracker = movement.Tracker()
        self.trail = deque(maxlen=400)   # (time, x, z), to match a picture to where it was taken
        self.target = ""             # what it is walking to, for the window
        self._stop, self._pause = threading.Event(), threading.Event()
        self.status, self.phase = "Ready", None
        self.held, self.clicking = set(), False
        self.lifts = []              # keys tapped by a buff timer, waiting to go up
        self.active = 0.0            # seconds of real running, without pauses
        self._mark = None
        self.pos = [0.0, 0.0]        # studs from where the route ended
        self.walked = 0.0            # studs covered in total
        self.at_spawn = False
        self.boost_used, self.skip = {}, []
        self.next_field = 0
        self.flat_trips = 0
        self.bag = None
        self.stats = {"trips": 0, "converts": 0, "tokens": 0, "errands": 0, "rejoins": 0,
                      "gather_s": 0.0, "bags": 0.0, "fields": {}}

    # ---- controls, safe to call from the window's thread ----
    def stop(self):
        self._stop.set()

    def toggle_pause(self):
        (self._pause.clear if self._pause.is_set() else self._pause.set)()

    @property
    def paused(self):
        return self._pause.is_set()

    # ---- time ----
    def _count(self):
        """Add the time since the last look, and the ground covered in it."""
        now = self.io.now()
        if self._mark is not None:
            dt = now - self._mark
            self.active += dt
            x = sum(MOVES[k][0] for k in self.held if k in MOVES)
            z = sum(MOVES[k][1] for k in self.held if k in MOVES)
            if x or z:
                far = max(0.0, self.speed()) * dt / math.hypot(x, z)
                self.walked += far * math.hypot(x, z)
                self.pos[0] += x * far
                self.pos[1] += z * far
        self._mark = now
        self.trail.append((now, self.pos[0], self.pos[1]))

    def _gate(self):
        """Hold everything while paused or while another window is in front."""
        if self._stop.is_set():
            raise Stopped()
        if not self._pause.is_set() and self.io.ready():
            return
        held, clicking, before = set(self.held), self.clicking, self.status
        self._count()
        self._release()
        gone = 0.0
        while self._pause.is_set() or not self.io.ready():
            if self._stop.is_set():
                raise Stopped()
            if self._pause.is_set():
                self.status = "Paused"
            elif self.io.exists():
                self.status, gone = "Waiting for Roblox to be in front", 0.0
            else:
                self.status, gone = "Roblox is closed", gone + 0.05
                if gone > 3:
                    raise Lost("Roblox closed")
            self.io.sleep(0.05)
        self.status, self._mark = before, self.io.now()
        for k in held:
            self._key(k, True)
        if clicking:
            self._click(True)

    def wait(self, seconds):
        end = self.active + seconds
        while True:
            self._gate()
            self._count()
            self._timers()
            self._sense(end - self.active)
            self._count()               # looking took a moment too
            left = end - self.active
            if left <= 1e-6:
                return
            self.io.sleep(min(left, STEP))

    def _timers(self):
        while self.lifts and self.lifts[0][0] <= self.active:
            self.io.key(self.lifts.pop(0)[1], False)
        if self.lifts or not self.phase:
            return
        for b in self.cfg["boosts"]:
            used = self.boost_used.get(b["id"])
            if not (b["enabled"] and b[self.phase] and (used is None or self.active - used >= b["every"])):
                continue
            if b["limit"] and self.pressed.get(b["id"], 0) >= b["limit"]:
                b["enabled"] = False
                self.log("%s reached its limit of %d uses." % (b["name"], b["limit"]))
                continue
            if self._skip_item(b):
                self.boost_used[b["id"]] = self.active - b["every"] + 30      # look again soon
                continue
            self.boost_used[b["id"]] = self.active
            self.io.key(b["slot"], True)
            self.lifts.append((self.active + 0.06, b["slot"]))
            self.log("Used " + b["name"])
            self._item_used(b)
            return

    # ---- keys ----
    def _key(self, name, down):
        self.io.key(name, down)
        if down:
            self.yaw += {".": 1, ",": -1}.get(name, 0)
            self.pitch += {"pgup": 1, "pgdn": -1}.get(name, 0)
        (self.held.add if down else self.held.discard)(name)

    def hold(self, name, down):
        if (name in self.held) != down:
            self._count()
            self._key(name, down)

    def _click(self, down):
        if down and not self.locked:     # moving the mouse in shift lock turns the camera
            self.io.aim()
        self.io.mouse(down)
        self.clicking = down

    def tap(self, name, gap=0.15):
        self.hold(name, True)
        self.wait(0.06)
        self.hold(name, False)
        self.wait(gap)

    def _release(self):
        """Let go of everything, even if one key fails."""
        for name in list(self.held) + [k for _, k in self.lifts]:
            try:
                self.io.key(name, False)
            except OSError:
                pass
        self.held.clear()
        self.lifts.clear()
        if self.clicking:
            self.clicking = False
            try:
                self.io.mouse(False)
            except OSError:
                pass

    # ---- walking ----
    def steer(self, dx, dz):
        """Change only the keys that differ, so walking never stutters."""
        want = {k for k, on in (("d", dx > 0), ("a", dx < 0), ("w", dz > 0), ("s", dz < 0)) if on}
        for k in MOVES:
            if k not in want:
                self.hold(k, False)
        for k in want:
            self.hold(k, True)

    def _step(self, x, z, longest, percent=100):
        """Walk toward a point for a moment. True once there."""
        dx, dz = x - self.pos[0], z - self.pos[1]
        dx, dz = (0 if abs(v) < CLOSE else v for v in (dx, dz))
        if not dx and not dz:
            return True
        walk, left = movement.pulse(self.active, percent)
        if not walk:
            self.steer(0, 0)
            self.wait(min(longest, left))
            return False
        longest = min(longest, left)
        self.steer(dx, dz)
        speed = max(0.1, self.speed()) / (math.sqrt(2) if dx and dz else 1)
        self.wait(min(longest, min(abs(v) for v in (dx, dz) if v) / speed))
        return False

    def go(self, x, z, look=None):
        """Walk to a point. look() may interrupt by returning True."""
        dist = math.hypot(x - self.pos[0], z - self.pos[1])
        limit = self.active + 1 + 2 * dist / max(0.1, self.speed())
        while self.active < limit:
            if look and look():
                return False
            if self._step(x, z, LIVE if look and self._live() else LOOK):
                break
        return True

    def play(self, name):
        """Walk a route, recorded or built in."""
        if atlas.built_in(self.routes[name]):
            return self.play_map(self.routes[name]["map"])
        self.follow(paths.from_route(name, self.routes[name]))

    def _unstick(self, tries, side):
        """Jump, then sidestep and jump. Returns the studs sidestepped in total."""
        if tries >= 4:
            raise Snagged("Stuck on the way, even after jumping")
        self.log("Stuck. Trying to get free (%d of 3)." % tries)
        if tries > 1:
            held, step = [k for k in self.held if k in MOVES], 0.4 * self.speed()
            if not side:
                self.sideways = ("d", "a") if {"w", "s"} & set(held) else ("w", "s")
            to = step if tries == 2 else -step
            self._sidestep(to - side)
            side = to
        self.hold("space", True)
        self.wait(0.06)
        self.hold("space", False)
        return side

    def _cover(self, key, studs):
        """Hold one key for a distance, at whatever speed the buffs give along the way."""
        self.hold(key, True)
        while studs > 1e-6:
            before, speed = self.active, max(1.0, self.speed())
            self.wait(min(0.1, studs / speed))
            studs -= (self.active - before) * speed
        self.hold(key, False)

    def _sidestep(self, studs):
        held = [k for k in self.held if k in MOVES]
        for k in held:
            self.hold(k, False)
        key = self.sideways[0] if studs > 0 else self.sideways[1]
        self._cover(key, abs(studs))
        for k in held:
            self.hold(k, True)

    def follow(self, path, laps=1):
        """Walk any path by distance, using the speed at that moment for every frame."""
        walk, stuck = paths.Walk(path, laps), 0.0
        seen, look_at, still, tries, side, free = None, 0.0, 0, 0, 0.0, 0
        watch = path.kind == "keys"
        if walk.done:
            self.log('"%s" has nothing in it, so it was skipped.' % path.name)
            return
        for key, down in walk.begin():
            self.hold(key, down)
        while not walk.done:
            speed, before, walked = self.speed(), self.active, self.walked
            self.wait(max(1e-5, min(paths.FRAME, walk.left(speed))))
            spent = self.active - before
            stuck = stuck + spent if walk.left(speed) == math.inf else 0.0
            if stuck > paths.SPEED_WAIT:
                raise RuntimeError("Your walk speed is zero, so the path cannot continue")
            # Use the ground really covered, in case the speed changed within the frame.
            if spent > 0 and self.walked > walked:
                speed = (self.walked - walked) / spent
            # While the view stands still the route waits, so it cannot end while stuck.
            for key, down in walk.advance(spent, speed) if not still else ():
                self.hold(key, down)
            if not watch or self.active < look_at:
                continue
            look_at = self.active + SNAG_LOOK
            before, seen = seen, self.io.frame(64)
            if not any(k in MOVES for k in self.held) or not (before and seen):
                still = 0
                continue
            same = vision.difference(seen, before) < SNAG_STILL
            still, free = (still + 1, 0) if same else (0, free + 1)
            if still == 1:
                walk.back(SNAG_LOOK * self.speed())     # that ground was not covered
            if still >= SNAG_AFTER:
                tries += 1
                side, still, seen = self._unstick(tries, side), 0, None
            elif free >= 3:
                if side:
                    self._sidestep(-side)
                side, tries = 0.0, 0
        for key in list(self.held):
            self.hold(key, False)
        if side:
            self._sidestep(-side)

    # ---- tokens ----
    def _live(self):
        """True while live detection is switched on. It can change during a run."""
        return bool(self.eyes and self.eyes.on)

    def _origin(self):
        """Count studs from here."""
        self.pos = [0.0, 0.0]
        self.trail.clear()
        self.sightings = []
        self.tracker.clear()

    def _pos_at(self, when):
        """Where the character was when a picture was taken."""
        for t, x, z in reversed(self.trail):
            if t <= when:
                return x, z
        return self.trail[0][1:] if self.trail else tuple(self.pos)

    def _look(self):
        """([(rule, x, y)], width / height, position) from the detector's newest look."""
        look = self.eyes.look(self.io.now())
        self._count()
        return (look.items, look.aspect, self._pos_at(look.t)) if look else ([], 1, self.pos)

    def tokens(self, leash):
        """Tokens in reach as (score, x, z, rule), best first."""
        if not self._live():
            return []
        items, aspect, (px, pz) = self._look()
        self.skip = [s for s in self.skip if s[2] > self.active]
        out = []
        studs = self.set["view_studs"]
        wide = studs * aspect
        for rule, sx, sy in items:
            dx, dz = (sx - 0.5) * wide, (0.5 - sy) * studs
            x, z = px + dx, pz + dz
            if abs(x) > leash[0] or abs(z) > leash[1]:
                continue
            if any(math.hypot(x - sx, z - sz) < 4 for sx, sz, _ in self.skip):
                continue
            age = self._age(rule["name"], x, z)
            if age > STALE:
                continue
            near = math.hypot(x - self.pos[0], z - self.pos[1])
            # The order of the list decides. Of two alike, a near one or one that has been there long goes first.
            out.append((rule["priority"] * 1000 - near + 0.3 * min(age, 10), x, z, rule))
        # Only targets that have stayed in view for the reaction delay count.
        out = self.tracker.steady(out, self.active, self.eyes.tune["confirm"] / 1000)
        return sorted(out, key=lambda t: -t[0])

    def _age(self, name, x, z):
        """Seconds that a token has been seen at this place."""
        self.sightings = [s for s in self.sightings if self.active - s[3] < 5]
        for s in self.sightings:
            if s[4] == name and math.hypot(s[0] - x, s[1] - z) < 3:
                s[0], s[1], s[3] = x, z, self.active
                return self.active - s[2]
        self.sightings.append([x, z, self.active, self.active, name])
        return 0.0

    def _stand(self, x, z, rule, leash, done):
        """Stay on a token until it is used up, or for as long as its settings say."""
        stay, seen, gone = self.active + rule["dwell"], 0, 0
        while self.active < stay and not done():
            self.wait(min(0.25, max(0.01, stay - self.active)))
            if any(t[3]["name"] == rule["name"] and math.hypot(t[1] - x, t[2] - z) < 5
                   for t in self.tokens(leash)):
                seen, gone = seen + 1, 0
            elif seen >= 2:             # it was still there while we stood on it, and now it is not
                gone += 1
                if gone >= 2:
                    return

    def chase(self, target, leash, done):
        """Walk to a token, correcting on the way, then stand on it if asked."""
        _, x, z, rule = target
        lost, percent = None, self.eyes.tune["speed"]
        follow = movement.Follower(x, z, self.active)
        end = self.active + 4 * 100 / percent
        self.target = rule["name"]
        while self.active < end and not done():
            if math.hypot(x - self.pos[0], z - self.pos[1]) <= REACH:
                self.steer(0, 0)
                self._stand(x, z, rule, leash, done)
                self.stats["tokens"] += 1
                self._tell(rule)
                break
            if lost is None:
                self._step(x, z, LIVE, percent)
            else:
                self.wait(LIVE)
            if not self._live():
                self.steer(0, 0)         # detection was switched off mid-walk
                break
            seen = self.tokens(leash)
            same = [t for t in seen if t[3]["name"] == rule["name"]
                    and math.hypot(t[1] - x, t[2] - z) < 6]
            if same:
                _, x, z, _ = min(same, key=lambda t: math.hypot(t[1] - x, t[2] - z))
                x, z = follow.update(x, z, self.active, self.eyes.tune["smoothing"])
                lost = None
            else:
                # Safe stop: no target in the newest look means no keys held, now.
                self.steer(0, 0)
                if lost is None:
                    lost = self.active
                if (not rule["dwell"] and math.hypot(x - self.pos[0], z - self.pos[1]) < 4):
                    self.stats["tokens"] += 1      # it vanished as we reached it
                    self._tell(rule)
                    break
                if self.active - lost >= self.eyes.tune["patience"]:
                    break
            if seen and seen[0][3]["priority"] > rule["priority"]:
                _, x, z, rule = seen[0]
                self.target, lost = rule["name"], None
                follow = movement.Follower(x, z, self.active)
        self.target = ""
        # Whatever happened, do not go straight back to the same spot.
        self.skip.append((x, z, self.active + 5))

    def _tell(self, rule):
        self.got[reading.plain(rule["base"])] = self.active
        if rule.get("alert") and self.active - self.told.get(rule["name"], -60) >= 60:
            self.told[rule["name"]] = self.active
            self.event("alert", "Reached: " + rule["name"])

    def _fix_drift(self):
        """Use the Supreme Saturator we placed at (0, 0) to correct where we think we are."""
        if not self.anchored or self.active < self.drift_at:
            return
        self.drift_at = self.active + DRIFT_LOOK
        found, size = self.hud.saturator(), self.hud.size()
        self._count()
        if not found or not size:
            return
        tall = self.set["view_studs"]
        wide = tall * size[0] / size[1]
        spots = [((0.5 - x) * wide, (y - 0.5) * tall) for x, y in found]
        x, z = min(spots, key=lambda p: math.hypot(p[0] - self.pos[0], p[1] - self.pos[1]))
        off = math.hypot(x - self.pos[0], z - self.pos[1])
        if off < DRIFT_MAX:
            # Half the error each time, so one bad look cannot throw it.
            self.pos[0] += (x - self.pos[0]) / 2
            self.pos[1] += (z - self.pos[1]) / 2
            self.fixed = max(self.fixed, off)

    def _row_for(self, name):
        """Settings for a field that may not be on the list: the first field's, if not."""
        rows = self.cfg["fields"]
        row = next((f for f in rows if f["name"] == name), None)
        if row:
            return row
        like = next((f for f in rows if f["enabled"]), rows[0] if rows else core.new_row("fields"))
        return dict(like, name=name, way="Walk", back="Reset")

    def wander(self, shape, width, length, reps, chase, done, radius=0):
        """Follow a shape until done(), leaving it for tokens and coming back.

        Dying ends it as well. The caller sees that in self.dead.
        """
        self.sheltered += 1
        try:
            self._wander(shape, width, length, reps, chase, lambda: self.dead or done(), radius)
        finally:
            self.sheltered -= 1

    def _wander(self, shape, width, length, reps, chase, done, radius):
        shape = patterns.resolve(shape, self.set["tool"], self.set["hive"])
        lap = patterns.points(shape, width, length, reps, self.custom)
        leash = (width / 2 + 4, length / 2 + 4)
        if radius:
            far = max(math.hypot(x, z) for x, z in lap)
            if far > radius:
                lap = [(x * radius / far, z * radius / far) for x, z in lap]
            leash = tuple(min(v, radius / math.sqrt(2)) for v in leash)
        chase = chase or shape == patterns.SEEKER
        found = []

        def look():
            if done():
                return True
            self._fix_drift()
            if chase:
                found[:] = self.tokens(leash)[:1]
            return bool(found)

        i, middle, squared = 0, self.middle is not None, 0
        while not done():
            before = self.active
            if middle and i and i % len(lap) == 0:
                self.recentre()         # every lap ends in the middle
            if self.push and i and i % (len(lap) * self.square_every) == 0 and i != squared:
                squared = i
                self.go(0, 0)
                self.square_up()
            if self.go(*lap[i % len(lap)], look=look):
                i += 1
                if len(lap) == 1:
                    self.steer(0, 0)
            elif found:
                self.chase(found.pop(), leash, done)
            if self.active - before < 0.01:
                self.wait(0.1)
        self.steer(0, 0)

    # ---- backpack ----
    def read_bag(self):
        self.bag = self.hud.bag()
        return self.bag

    # ---- the parts of a trip ----
    def reset(self):
        self.status, self.phase, self.dead = "Resetting to the hive", None, False
        # A reset shows the same message as dying, so do not look for it for a while.
        self.next_look["death"] = self.active + self.set["reset_wait"] + 12
        self.steer(0, 0)
        self._unturn()
        self.tap("esc", 0.4)
        for _ in range(3):
            if not self._view_hive():
                break
            # Roblox's menu dims this. Still bright means it did not open, and R would open the hive instead.
            self.tap("esc", 0.6)
        self.tap("r", 0.4)
        self.tap("enter", 0)
        self.wait(self.set["reset_wait"])
        self.at_spawn, self.skip = True, []

    def way(self, name):
        """The cannon version of a built-in path, if that is how trips should go."""
        fly = name + atlas.FLYING[0]
        if self.set["trips_by"] == "Cannon" and atlas.built_in(self.routes.get(name)) and fly in self.routes:
            return fly
        return name

    def travel(self, name, via=None, learn=True):
        """Walk a route from the hive, or a linking route from where we already are.

        learn=False leaves it to the caller to say whether the trip worked.
        """
        if via:
            self.phase, self.status = "travelling", "Walking on to " + name
            self.play(via)
            self._origin()
            self.skip = []
            return
        cannons = 0
        self.strict = True
        self.goal = re.sub(r" \((Cannon|Glider|Planter)\)", "", name)
        while True:
            if not self.at_spawn:
                self.reset()
            self.at_spawn, self.phase, self.shots = False, "travelling", []
            self.status = "Walking to " + name
            try:
                self.play(name)
                self.arrive(name)
                break
            except Astray as err:
                self.strict = False         # once is enough: the picture may be what is wrong
                self.log("%s. Starting that walk again." % err)
            except NoCannon:
                cannons += 1
                base = next((name[:-len(t)] for t in atlas.FLYING if name.endswith(t)), name)
                self.log("The cannon was not found, try %d of 3." % cannons)
                if cannons == 3:
                    if self.routes.get(base) == self.routes[name] or base not in self.routes:
                        raise Snagged("The red cannon could not be found")
                    self.log("Walking to %s instead." % base)
                    name = base
        self._origin()
        self.skip, self.snags = [], 0
        if learn:
            self.learn(True)
        return name

    def convert(self):
        """At the hive: make honey if the bag or the balloon has something, and wait until it is done."""
        self.status = "Looking at your backpack"
        fill, says = self.read_bag(), self.hive_says() if self.hud.ready else None
        if says == "empty":
            return
        if fill is not None and fill <= 3:
            if says and self._balloon_due():            # only the balloon has something
                if says == "ready":
                    self.tap("e")
                self._balloon()
            return
        self.status, self.phase = "Making honey", "converting"
        if says != "making":                            # E would stop it
            self.tap("e")
        start, first, retried, gone = self.active, fill, False, 0
        while self.active - start < self.set["convert_max"]:
            self.wait(1)
            fill = self.read_bag()
            gone = 0 if self._button() else gone + 1
            if fill is None:
                # Without the bar, the button says enough: it goes away when all is converted.
                if self.hud.ready and gone >= 5:
                    break
                continue
            if fill <= 3:
                self.stats["converts"] += 1
                self._balloon()
                break
            if not retried and self.active - start > 15 and first is not None and fill >= first:
                retried = True
                self.log("The bag is not emptying. Pressing E again.")
                self.tap("e")
        else:
            self.log("Stopped converting: it took longer than your limit.")
        self.phase = None

    def _balloon_due(self):
        want = self.set["balloon"]
        return self.hud.ready and want != core.BALLOON[0] and not (
            want == core.BALLOON[1] and self.balloon_at is not None and self.active - self.balloon_at < BLESSING)

    def _balloon(self):
        """Stay until the hive balloon is empty too, when that is due."""
        if not self._balloon_due():
            return
        self.status = "Emptying the balloon"
        start, gone = self.active, 0
        while self.active - start < BALLOON_MAX and gone < 3:
            self.wait(1)
            if self.hud.balloon_done():
                break
            if self.hud.make_honey():           # it stopped by itself
                self.tap("e")
                continue
            gone = 0 if self._button() else gone + 1
        self.balloon_at = self.active
        if self.active - start > 5:
            self.log("Balloon emptied in %.0f s." % (self.active - start))

    def gather(self, f):
        name = self.here = f["name"]
        self.event("relay", name)
        there = self.travel(core.route_there(f), learn=False)
        turns, tilt = self.field_turns(f), f["tilt"]
        place = self.take_place(f)
        self.square_every = f["align_every"]
        for _ in range(abs(turns)):
            self.tap("." if turns > 0 else ",", 0.1)
        self.turn_edge(turns)
        self._origin()
        if f["sprinkler"]:
            self.tap(self.set["sprinkler_slot"], 0.6)
            self._place_more()
            self.anchored = bool(self.hud.saturator())
        self.quick("pgup" if tilt > 0 else "pgdn", abs(tilt))
        self.centre()
        self.drift_at, self.fixed = self.active, 0.0
        self.status, self.phase = "Gathering in " + name, "gathering"
        if self.set["use_tool"]:
            self._click(True)
        if f["lock"]:
            self.locked = True
            self.tap("shift", 0.3)
            if self.hud.locked() is False:      # still press it again at the end, to undo this press
                self.log("Shift lock did not turn on. Turn on Shift Lock Switch in Roblox's settings.")
        start, check = self.active, [0.0]
        fills, away = [], []
        limit = f["minutes"] * 60 or math.inf

        def done():
            if away or self.active - start >= limit:
                return True
            if self.active >= check[0]:
                check[0] = self.active + 1
                fill = self.read_bag()
                if fill is not None:
                    fills.append(fill)
                if self._called_away():
                    away.append(True)
                    return True
            if self.lost_looks >= 3 and len(fills) > 30 and fills[-1] - fills[-30] < 1:
                self.log("The field is out of view and the bag stopped filling. Going home.")
                away.append(True)
                return True
            # Two readings in a row, so one flash on screen cannot end a trip.
            return len(fills) > 1 and min(fills[-2:]) >= f["bag"]

        width, length, radius = (f[k] * core.FLOWER for k in ("width", "length", "radius"))
        self.wander(f["pattern"], width, length, f["reps"], f["chase"], done, radius)
        self.anchored, self.middle, self.push = False, None, 0.0
        self.quick("pgdn" if tilt > 0 else "pgup", abs(tilt))
        self.learn(len(fills) < 2 or max(fills) - fills[0] >= 3)     # it filled the bag, so it was the field
        if self.locked:
            self.tap("shift", 0.1)
            self.locked = False
        if self.fixed > 4:
            self.log("Corrected drift of up to %.0f studs." % self.fixed)
        if self.clicking:
            self._click(False)
        spent = self.active - start
        best = max(fills or [0])
        s = self.stats
        s["trips"] += 1
        s["gather_s"] += spent
        s["bags"] += best / 100
        s["fields"][name] = s["fields"].get(name, 0) + spent
        self.log("%s: %.1f min, bag %d%%" % (name, spent / 60, best))
        self._fit_bag(f, fills, spent)
        if self.own and self.dead:
            self.went_wrong("you died there", 3)

        self.phase = "travelling"
        # A way back fits only the way there it was made with.
        back = self.routes.get(name + core.HOME)
        home = back is not None and atlas.built_in(back) == atlas.built_in(self.routes[there]) \
            and self.lost_looks < 3
        if f["back"] == "Walk" and not home:
            self.log("Resetting to the hive: there is no way back that starts where your route ends.")
        if self.dead:
            self.reset()                # already back at the hive, but facing any way
        elif home and (f["back"] == "Walk" or (f["back"] == "Smart" and best > 3)):
            self.go(0, 0)
            self.steer(0, 0)
            for _ in range(abs(turns)):
                self.tap("," if turns > 0 else ".", 0.1)
            if any(place):
                self.pos = list(place)
                self.go(0, 0)
                self.steer(0, 0)
            self.status = "Walking back from " + name
            self.play(name + core.HOME)
        else:
            self.reset()
        self.phase = None
        self.convert()
        self._check_alive(fills)

    def _called_away(self):
        """True when something marked "Leave gathering for this" is due."""
        if self.order and self.order != self.here:
            return True
        if any(s <= 0 and t["interrupt"] for s, _, t in self.due()):
            return True
        if not (self.plan["auto"] and self.plan["interrupt"]):
            return False
        self._grow()
        return planters.ready(self.garden) is not None

    # ---- planters chosen by the nectar goals ----
    def _grow(self):
        planters.grow(self.garden, self.active - self.grown_at)
        self.grown_at = self.active

    def tend(self):
        """Harvest or plant one planter. False when there is nothing to do."""
        if not self.plan["auto"]:
            return False
        self._grow()
        i = planters.ready(self.garden)
        if i is not None:
            self._harvest_cycle(i)
            return True
        if None not in self.garden["cycles"] or self.active < self.no_plant:
            return False
        self.read_nectar()
        routes = {n: r for n, r in self.routes.items() if self.avoid.get(n, 0) <= self.active}
        slot = self.garden["cycles"].index(None)
        if self.plan["manual"]:
            slot, c = planters.turn(self.plan, self.garden) or (0, None)
            if c and c["field"] not in routes:
                return False
        else:
            c = planters.choose(self.plan, self.garden, routes, self.io.clock())
        if not c:
            return False
        # The built-in planter spots are out of the way of the pattern. Your own route wins.
        spot = c["field"] + " (Planter)"
        if atlas.built_in(self.routes.get(c["field"])) or not atlas.built_in(self.routes.get(spot)):
            c["route"] = spot if spot in self.routes else c["field"]
        self.travel(self.way(c.get("route", c["field"])))
        self.status, self.phase = "Planting in " + c["field"], None
        for _ in range(3):
            self.tap(self.plan["owned"][c["planter"]]["slot"], 1)
            said = self._planted()
            if said != "standing":
                break
        self._grow()                     # so the walk here is not counted as its growth
        if said != "done":
            why = {"three": "you already have three planters down",
                   "already": "there is a planter there already",
                   "standing": "something is in the way"}[said]
            self.log("Could not plant in %s: %s." % (c["field"], why))
            if said == "three":
                self.no_plant = self.active + 1800
            else:
                self.avoid[c["field"]] = self.active + 3600
            self.reset()
            return True
        self.garden["cycles"][slot] = c
        if self.plan["manual"]:
            self.garden["next"][slot] += 1
        self.save_garden()
        self.log("Planted %s in %s for %.1f hours." % (c["planter"], c["field"], c["hours"]))
        self.reset()
        return True

    def _harvest_cycle(self, i):
        c = self.garden["cycles"][i]
        spot, key = c.get("route", c["field"]), "planter %d" % i
        self.travel(spot if spot in self.routes else c["field"])
        self.status, self.phase = "Harvesting in " + c["field"], None
        self._grow()
        said = self._harvest(planters.early(c))
        if said == "growing":
            done = min(98.0, self.grown) / 100 if self.grown is not None else 0.95
            c["grown"] = min(c["grown"], done * planters.full_hours(c["planter"], c["field"]))
            c["hours"] = max(c["hours"], min(c["grown"] + 0.25, planters.full_hours(c["planter"], c["field"])))
            self.log("The planter in %s is not fully grown yet, so it was left there." % c["field"])
        elif said == "missing" and self.failed.get(key, 0) < 1:
            self.failed[key] = 1
            self.log("No planter answered in %s. Trying once more." % c["field"])
        else:
            self.failed.pop(key, None)
            if said == "missing":
                self.garden["cycles"][i] = None
                self.log("There is no planter in %s any more. Taking it off the list." % c["field"])
            else:
                planters.harvested(self.garden, i, self.io.clock())
                self.wander("Honey Rows", 20, 20, 3, True, self._lasting(self.plan["loot"]))
                self.stats["errands"] += 1
                self.log("Harvested the %s planter in %s." % (c["planter"], c["field"]))
        self.save_garden()
        self.reset()
        self.convert()

    def _lasting(self, seconds):
        end = self.active + seconds
        return lambda: self.active >= end

    def _press(self, x, y):
        """Click a spot in the game window."""
        self.io.point(x, y)
        self.wait(0.12)
        for down in (True, False):
            self.io.mouse(down)
            self.clicking = down
            self.wait(0.06)

    def _say_yes(self):
        """Press Yes in the game's question box. False if none came up."""
        self.asking = True
        try:
            end = self.active + 2
            while self.active < end:
                self.wait(0.4)
                spot = self.hud.yes()
                if spot:
                    self._press(*spot)
                    self.wait(0.4)
                    return True
            return not self.hud.ready and self._press_text("Yes")
        finally:
            self.asking = False

    def _memory(self, t):
        """Play the open Memory Match board. False if there is none."""
        self.status = "Playing " + t["name"]
        self.wait(2)
        tiles = self.hud.board()
        if not tiles:
            return False
        names, skip = {}, [reading.plain(w) for w in judge.words(t["avoid"])]

        def flip(i):
            if not self.hud.board():
                return None             # no chances left: the board has closed
            self._press(*tiles[i])
            self.wait(0.9)
            names[i] = self.hud.prize(tiles[i])
            return self.io.patch(*tiles[i]) or []

        def unwanted(i):
            return any(w and w in reading.plain(names.get(i, "")) for w in skip)
        won = memory.play(len(tiles), core.CHANCES, flip, lambda: self.wait(1.6), unwanted)
        self.log("%s: %d pairs matched%s" % (t["name"], len(won), "".join(
            ", " + names[i] for i in won if names.get(i))))
        return True

    # ---- reading the Quest and Inventory tabs ----
    def _view(self):
        """The text now in the list, and the height of the picture."""
        self.wait(0.35)                 # let the scrolling settle
        frame = self.io.region(*self.list)
        if not frame:
            raise Lost("Roblox closed")
        return self.reader.read_all(frame), frame.h

    def _wheel(self, notches):
        """Scroll with the mouse over the list. One notch at a time, as a hand would."""
        for _ in range(abs(notches)):
            self.wait(0.03)
            self.io.wheel(1 if notches > 0 else -1)

    def _read_list(self, tab, name, parse):
        """Open a tab and read it from top to bottom. Returns (found, stray, notes, lines)."""
        self.status = "Reading " + name
        place = self.hud.tab(tab)
        self.list = place["list"]
        for tries in range(3):
            if not self.hud.tab(tab)["open"]:
                self._press(*place["at"])
                self.wait(0.7)
            view, height = self._view()
            if parse(self._joined([view], height).lines())[0]:
                break
        else:
            # Never scroll here: over the open game the wheel would zoom the camera.
            return [], [], ["No %s could be read. Press What it sees in Settings to check." % name]
        x0, y0, x1, y1 = self.list
        self.io.point((x0 + 3 * x1) / 4, (y0 + y1) / 2)

        for _ in range(SCROLLS):        # the game remembers where the list was left
            self._wheel(5)
            before, (view, height) = view, self._view()
            if not self._joined([before, view], height).at:
                break

        long, notches, far, still = reading.Scroll(height), 1, 0.0, 0
        long.add(view)
        for _ in range(SCROLLS):
            self._wheel(-notches)
            view, height = self._view()
            moved = long.add(view)
            if abs(moved) < 4:
                still += 1
                if still == 2:          # tried twice, in case the game missed a scroll
                    break
                continue
            still = 0
            if not long.gaps:           # then scroll about half a view at a time
                far = max(far, moved / notches)
                notches = max(1, min(10, int(0.5 * height / far))) if far > 0 else 1
        found, stray = parse(long.lines())
        notes = []
        if still < 2:
            notes.append("The end of your %s was not reached." % name)
        if long.gaps:
            notes.append("Some %s may have been skipped while scrolling." % name)
        self._press(*place["at"])       # close it again
        self.wait(0.3)
        return found, stray, notes

    @staticmethod
    def _joined(views, height):
        out = reading.Scroll(height)
        for v in views:
            out.add(v)
        return out

    def scan(self):
        """Read every quest and item. Returns what was found."""
        self.phase = None
        quests, stray, notes = self._read_list("quests", "quests", reading.quests)
        items, more, also = self._read_list("items", "items", reading.items)
        found = {"at": self.io.clock(), "quests": quests, "items": items,
                 "stray": stray + more, "notes": notes + also}
        self.quests = copy.deepcopy(found)
        self.save_scan(found)
        self.scanned_at = self.active
        for note in found["notes"]:
            self.log(note)
        self.log("Read %d quests and %d items." % (len(quests), len(items)))
        if self.own:
            least = progress.least_bees(found)
            if least > self.set["bees"]:
                self.log("Your quests open at %d bees, so you have at least that many." % least)
                self.has_bees(least)
            self.say_plan()
        return found

    def count_bees(self):
        """Look at the hive from its pad and count the bees. Keeps the number you typed when it is not sure."""
        self.status = "Looking at your hive"
        self.quick("o", 5)
        before, found, turned = self.pitch, None, 0
        for side in range(4):
            last = None
            for _ in range(3):              # bees fly past, so look a few times
                self.wait(0.6)
                n = comb.look(self.io.frame(comb.WIDE))
                if n and n == last:
                    found = n
                    break
                last = n or last
            if found:
                break
            if side == 1:                   # the same two sides again, looking a little lower
                self.quick("pgdn")
            self.turn(4)
            turned += 4
        if self.pitch != before:
            self.quick("pgup")
        if turned % 8:
            self.turn(4)
        if found:
            self.log("Your hive has %d bees." % found)
            self.has_bees(found)
        else:
            self.log("The bees in your hive could not be counted for sure, so your own number counts: %d." % self.set["bees"])

    def has_bees(self, count):
        """Another number of bees: keep it, and choose the fields and planters again."""
        if count == self.set["bees"]:
            return
        self.event("bees", str(count))
        self.own["settings"]["bees"] = self.set["bees"] = count
        fresh = autopilot.apply(self.own, self.routes)[0]
        for key in ("fields", "collect", "planner"):
            self.cfg[key] = fresh[key]
        self.plan = self.cfg["planner"]

    def say_plan(self):
        steps = progress.ahead(self.cfg)[2]
        if steps:
            self.log("Next: %s." % steps[0].name)
        for text in autopilot.apply(self.own, self.routes)[1]:
            self.log(text)

    # ---- Auto Progression: fitting your gear, and going on when something fails ----
    def usable(self):
        """The routes, without places that keep failing."""
        return {n: r for n, r in self.routes.items() if self.avoid.get(n, 0) <= self.active}

    def _open_fields(self):
        fields = [f for f in self.cfg["fields"] if f["enabled"]]
        if not self.own:
            return fields
        fine = [f for f in fields if self.avoid.get(f["name"], 0) <= self.active]
        if fine or not fields:
            return fine
        # The best field is out for now: take the next best.
        return [f for f in autopilot.apply(self.own, self.usable())[0]["fields"]
                if f["enabled"] and self.avoid.get(f["name"], 0) <= self.active]

    def went_wrong(self, why, times):
        """Something failed on the way to self.goal. After `times`, leave that place alone for a while."""
        self.trust_speed(False)
        count = self.trips_failed[self.goal] = self.trips_failed.get(self.goal, 0) + 1
        if self.goal and count >= times:
            self.trips_failed[self.goal] = 0
            self.avoid[self.goal] = self.active + REST
            self.log("%s: %s %d times, so it is left alone for %d min." % (self.goal, why, times, REST / 60))
            self.event("problem", "%s: %s %d times" % (self.goal, why, times))

    def trust_speed(self, fix):
        """Use a walk speed that was measured, or (False) go back to the one in Settings."""
        if fix:
            self.speed_fix = fix
            self.log("Your walk speed looks like %.1f, not %.1f, so this run uses that." % (self._walk() * fix, self._walk()))
        elif self.speed_fix != 1.0:
            self.speed_fix = 1.0
            self.log("Going back to the walk speed in Settings.")

    def _place_more(self):
        """The better sprinklers may stand more than once: jump and place each of the others."""
        best = progress.best_gear(self.own["progress_done"])["Sprinkler"] if self.own else ""
        for _ in range(SPRINKLERS.get(best, 1) - 1):
            self.hold("space", True)
            self.wait(0.2)
            self.hold("space", False)
            self.tap(self.set["sprinkler_slot"], 0.9)

    def _fit_bag(self, f, fills, spent):
        """Stay longer next time when time ran out with room left in the backpack."""
        gained = max(fills) - fills[0] if fills else 0
        if not self.own or not f["minutes"] or gained < 5 or max(fills) >= f["bag"] or spent < f["minutes"] * 57:
            return
        need = spent / 60 * (f["bag"] - fills[0]) / gained + 0.5
        longer = round(min(LONGEST, need), 1)
        if longer > f["minutes"]:
            self.log("Your backpack was only %d%% full after %.0f min, so the next trip here takes up to %.0f min."
                     % (max(fills), f["minutes"], longer))
            f["minutes"] = longer

    def _still_good(self):
        """Stop a run that has collected nothing for a long time, after one fresh start."""
        done = self.stats["converts"], self.stats["errands"], self.stats["trips"] if not self.flat_trips else -1
        if done != getattr(self, "_done_before", None):
            self._done_before, self.good_at, self._restarted = done, self.active, False
        elif self.active - self.good_at > NOTHING:
            if self._restarted:
                raise RuntimeError("Nothing was collected for an hour, even after starting over")
            self.log("Nothing was collected for half an hour. Starting over from the hive.")
            self.trust_speed(False)
            self.good_at, self._restarted = self.active, True
            return False
        return True

    def _scan_due(self):
        plan = self.cfg["progress"]
        asked = self.cfg["quests"]["enabled"] or plan["farm"] or plan["craft"]
        every = (self.set["scan_every"] or (30 if asked else 0)) * 60
        return bool(every and self.reader and (self.scanned_at is None
                                               or self.active - self.scanned_at >= every))

    def _check_alive(self, fills):
        if fills and max(fills) - min(fills) < 1 and max(fills) < 3:
            self.flat_trips += 1
            self.log("No pollen was collected on that trip.")
            if self.flat_trips >= 2:
                self.flat_trips = 0
                raise Lost("Two trips in a row collected nothing")
        else:
            self.flat_trips = 0

    def errand(self, kind, t, via=None):
        if kind == "crafts" and self.used.get(t["id"], 0) >= t["limit"]:
            t["enabled"] = False
            self.log("%s reached its limit of %d visits." % (t["name"], t["limit"]))
            if via:
                self.reset()            # we are still at the last trip's spot
            return
        if kind == "bosses" and t["wait_for"] and not via:
            self.wait_for_buff(t)
        if kind == "bosses" and reading.plain(t["boss"]) == "coconutcrab":
            self.heal_up()
        for last in (False, True):
            try:
                self.travel(t["route"] if via else self.way(t["route"]), via)
                self.status, self.phase = t["name"], None
                result = self._do(kind, t)
            except (Snagged, Died):
                self._later(t, AGAIN, kind)     # not at once, or it would try for ever
                raise
            if result[0] != "again" or last:
                break
            self.log("%s: %s. Trying once more." % (t["name"], result[2]))
            via = None
        if self.dead:
            result = "later", AGAIN, "your character died"
        if result[0] != "done":
            self._later(t, result[1], kind)
            self.log("%s: %s. Next try in %d min." % (t["name"], result[2], max(1, round(result[1] / 60))))
            self.reset()
            self.convert()
            return
        self.last[t["id"]] = self.io.clock()
        self.save_last()
        self.failed.pop(t["id"], None)
        self.stats["errands"] += 1
        self.log("Finished: " + t["name"])
        for left, kind, other in self.due():
            link = "%s > %s" % (t["route"], other["route"])
            if left <= 0 and link in self.routes:
                self.go(0, 0)                       # the linking route starts here
                self.steer(0, 0)
                self.errand(kind, other, link)      # straight on, without going home
                return
        # The bag was empty when this errand began, so a reset costs next to nothing.
        self.reset()
        self.convert()

    def _do(self, kind, t):
        """What a trip is for, once there. ("done",), or ("again" or "later", seconds, why)."""
        size, lasting = ("Honey Rows", 20, 20, 3, True), self._lasting
        if kind == "collect":
            if self.sought is False:
                return "later", t["every"] * 60, "its button was not found"
            said, left = self._take()
            if said == "missing":
                return "again", AGAIN, "nothing answered to E"
            if said == "cooldown":
                return "later", (left or min(AGAIN, t["every"] * 15)) + 5, "still on cooldown"
            if said in ("full", "none"):
                return "later", t["every"] * 60, "you already have the most passes" \
                    if said == "full" else "you have no pass"
            if t["confirm"]:
                self._say_yes()
            if t["board"] == "Yes" and not self._memory(t):
                return "again", AGAIN, "the board did not open"
            self.wait(t["hold"])
            self.pick_up(t["route"])
            if self.sought:                 # it called the Snowbear into the field
                self.go(0, 0)
                self.steer(0, 0)
                self.fight("Snowbear", 300, 15)
            if "booster" in t["name"].lower() and self.hud.ready:
                self.boosted = self.hud.boosted() or {}
                self.log("Boosted: " + (", ".join(self.boosted) or "no field was seen"))
            if t["amulet"]:
                self.pick_amulet()
        elif kind == "crafts":
            return self.machine(t) or ("done",)
        elif kind == "bosses":
            said = self.fight(t["boss"], t["fight"], t["loot"])
            if said == "unseen" and self.hud.ready and t["minute"] < 0:
                return "later", min(1800, t["every"] * 60), "it was not there"
            if said in ("fled", "over") and reading.plain(t["boss"]) == "coconutcrab":
                return "later", 1800, "the crab is still alive"
            if said == "won" and t["amulet"]:
                self.pick_amulet()
        elif kind == "planters":
            said = self._harvest()
            if said == "growing":
                part = 1 - (self.grown if self.grown is not None else 90) / 100
                return "later", max(300, part * t["every"] * 60), "it is still growing"
            if said == "missing":
                return "again", AGAIN, "no planter answered"
            self.wander(*size, done=lasting(t["loot"]))
            if self.dead:
                return ("done",)
            self.go(0, 0)
            self.steer(0, 0)
            self.tap(t["slot"], 2)
            said = self._planted()
            if said != "done":
                self.log("%s was harvested, but not planted again (%s)." % (t["name"], {
                    "three": "three are down already", "already": "one is there already",
                    "standing": "something is in the way"}[said]))
        elif not self._hunt(t):
            return "later", min(300, t["every"] * 60), "not seen to be defeated"
        else:
            self.wander(*size, done=lasting(t["loot"]))
        return ("done",)

    def _hunt(self, t):
        """Fight a bug until the game says it is defeated. False if that never came, the first time."""
        start, check, beaten = self.active, [0.0], []

        def over():
            if beaten:
                return True
            if self.hud.ready and self.active >= check[0]:
                check[0] = self.active + 0.5
                if self._beaten(t["name"]):
                    beaten.append(True)
                    return True
                if self.hud.health():       # still fighting: up to twice as long
                    return self.active - start >= 2 * t["fight"]
            return self.active - start >= t["fight"]
        if self.set["use_tool"]:
            self._click(True)
        self.wander("Orbit", 16, 16, 1, False, over)
        if self.clicking:
            self._click(False)
        if beaten:
            self.stats["kills"] = self.stats.get("kills", 0) + 1
        # A bug of your own naming has no message that it knows, so its time is all there is.
        return bool(beaten) or self.dead or not self.hud.ready \
            or t["name"].lower().strip() not in DEFEATED or not self._missed(t)

    def due(self):
        return due(self.cfg, self.last, self.io.clock())

    def _waits(self, trips):
        """The same for trips that may be switched off, for quests."""
        now, bonus = self.io.clock(), self.set["respawn_bonus"]
        return [(_wait_for(t, kind, min(now, self.last.get(t["id"], 0)), now, bonus), kind, t)
                for kind, t in trips]

    # ---- recovering ----
    def rejoin(self, why):
        self.at_spawn = False
        self._release()
        self.phase = None
        if not self.set["rejoin"]:
            raise RuntimeError(why + ". Turn on rejoining if you want it to recover.")
        if not self._join(5, lambda n, reason: self.event(
                "problem", "%s. Rejoining, try %d of 5." % (reason, n)), why):
            raise RuntimeError("Could not rejoin after 5 tries")
        self.stats["rejoins"] += 1
        self.log("Back in the game")

    def _join(self, tries, tell, why=""):
        """Join your server and claim a hive. False if it never worked."""
        for n in range(1, tries + 1):
            tell(n, why)
            try:
                if self.enter(core.server_url(self.set["private_server"])):
                    return True
                why = "Roblox did not open"
            except Lost as err:
                why = str(err)
        self.log("Joining failed: " + why)
        return False

    def join(self):
        """Go into the game before a run, or because you pressed Join."""
        where = "your private server" if self.set["private_server"] else "a public server"
        if not self._join(3, lambda n, why: self.log(
                (why + ". " if why else "") + "Joining %s, try %d of 3" % (where, n))):
            raise RuntimeError("Could not join after 3 tries. Check the link, and that a hive is free")
        return "Joined " + where

    def _claim_if_none(self):
        """At the start of a run: take a hive when the reset did not end on one."""
        if not self.set["auto_claim"] or not self.hud.known():
            return
        for _ in range(4):
            if self._button() or self._view_hive():
                return                  # the hive's own button: there is one already
            self.wait(0.5)
        self.log("You have no hive yet. Looking for a free one.")
        try:
            self.play(core.JOIN)
        except Lost as err:
            self.log("%s. Carrying on as if you have one." % err)
        self.reset()

    def enter(self, url):
        """Join a server and claim a hive. False if the game did not open."""
        self.status, self.phase, self.at_spawn = "Joining the game", None, False
        self.slot = None                # another server, so maybe another hive
        self._release()
        self.io.open_url(url)
        self._idle(10)
        waited = 10
        while not self.io.exists() and waited < 120:
            self._idle(1)
            waited += 1
        if not self.io.exists():
            return False
        self.io.focus()
        self._load()
        self._mark = self.io.now()
        self.status = "Claiming a hive"
        self.play(core.JOIN)
        self.reset()
        return True

    def _load(self):
        """Wait until the loading screen has come and gone."""
        start, seen = self.io.now(), False
        while self.io.now() - start < LOAD_MAX:
            self._idle(1)
            now, waited = self.hud.loading(), self.io.now() - start
            if self.hud.disconnected():
                raise Lost("Roblox could not join")
            seen = seen or now == "loading"
            # With no screen to go by, or none that was recognised, allow a fixed time.
            if now == "loaded" or (seen and now == "") or (not seen and waited >= 45):
                break
        self._idle(3)

    def _idle(self, seconds):
        """Wait while the game is not there to be ready."""
        end = self.io.now() + seconds
        while self.io.now() < end:
            if self._stop.is_set():
                raise Stopped()
            self.io.sleep(0.05)

    # ---- running ----
    def _cycle(self):
        """Do the next thing. False means there was nothing to do."""
        if self._scan_due():
            try:
                self.scan()
            except NoReader as err:         # not worth ending a night's run for
                self.set["scan_every"], self.cfg["quests"]["enabled"] = 0, False
                self.cfg["progress"].update(farm=False, craft=False)
                self.log("Quests and items were not read: %s" % err)
            return True
        if self.tend():
            return True
        due = self.due()
        if due and due[0][0] <= 0:
            self.errand(*due[0][1:])
            return True
        hop, robo = self.cfg["hop"], self.cfg["robo"]
        if hop["enabled"] and (self.hopped_at is None
                               or self.active - self.hopped_at >= hop["every"] * 60):
            self.hop()
            return True
        if robo["enabled"] and self.robo_runs < robo["limit"] and (
                self.robo_at is None or self.active - self.robo_at >= robo["every"] * 60):
            self.robo()
            return True
        if self.order:
            if self.order in self.routes:
                self.gather(self._row_for(self.order))
                return True
            self.log("The main account is in %s, but there is no route there." % self.order)
            self.order = None
        if self.own and self.ticket_step():
            return True
        if self.quest_step() or self.plan_step():
            return True
        fields = self._open_fields()
        if fields:
            f = fields[self.next_field % len(fields)]
            boosted = [b for b in fields if b["name"] in self.boosted] if self.set["go_boosted"] else []
            if boosted and f not in boosted:
                f = boosted[0]          # the others keep their turn
                self.log("%s is boosted, so it goes first." % f["name"])
            else:
                self.next_field += 1
            self.gather(f)
            return True
        return False

    def _main(self):
        limit, self.find_hive = self.set["run_limit"] * 3600, True
        lost, first, fresh = None, True, True
        if self.set["auto_join"] and not self.io.exists():
            self.join()
            fresh = False               # it claimed a hive already
        while not limit or self.active < limit:
            try:
                if lost:
                    self.rejoin(lost)
                    lost = None
                if first:
                    # Position is unknown, so begin at the hive with an empty bag.
                    first = False
                    self.status = "Looking where you are"
                    if fresh and self.hud.ready and self.hive_says():
                        self.log("You are at your hive.")       # no reset needed to see what there is
                        self.quick("o", 5)
                    else:
                        self.reset()
                        if fresh:
                            self._claim_if_none()
                    fresh = False
                    self.convert()
                    if self.own and self.look_hive:
                        self.look_hive = False
                        self.count_bees()
                        if self.cfg["progress"]["redeem"]:
                            self.redeem_codes()
                if self.own and not self._still_good():
                    first = True
                    continue
                if not self._cycle():
                    self.status = "Waiting for the next trip"
                    self.wait(1)
            except Lost as err:
                lost = str(err)
            except NoReader as err:
                # Reading stops, the rest of the run goes on.
                self._release()
                self.log("Text could not be read, so quests, machines and bosses are off: %s" % err)
                self.reader, first = None, True
                self.cfg["quests"]["enabled"] = self.cfg["hop"]["enabled"] = False
                self.cfg["robo"]["enabled"] = False
                for t in self.cfg["crafts"] + self.cfg["bosses"]:
                    t["enabled"] = False
            except Died:
                self._release()
                first = True
            except Snagged as err:
                self._release()
                self.snags += 1
                if self.own:
                    self.went_wrong("the way there failed", 2)
                if self.snags >= (6 if self.own else 3):
                    raise RuntimeError("Got stuck on every way it tried." if self.own else
                                       "Got stuck on a route three times in a row. Record it again.")
                self.log("%s. Resetting." % err)
                first = True
        return "Reached the time limit"

    def _test(self, name):
        if name is ENTER:
            return self.join()
        if name is ROLL:
            return self.roll()
        if name is SCAN:
            found = self.scan()
            return "Read %d quests and %d items" % (len(found["quests"]), len(found["items"]))
        if name is not ALL and name.endswith(core.HOME):
            # It starts in the field, so walk it from where the player stands. Never reset.
            self.stay, self.phase, self.status = True, "travelling", "Walking from " + name.replace(" > ", " to the ").replace("Hive", "hive")
            self.play(name)
            return 'Finished testing "%s"' % name
        if name is not ALL:
            self.travel(name)
            return 'Finished testing "%s"' % name
        # Your own routes only: walking every built-in one would take hours.
        found, empty = paths.load_all(self.routes, self.custom)
        for n in empty:
            self.log('"%s" has nothing in it, so it was skipped.' % n)
        # Walks back start where the walk there ended, so they are played as a pair.
        there = [n for n, p in found.items() if p.kind == "keys" and not n.endswith(core.HOME)]
        for n, p in found.items():
            if p.kind == "keys" and n.endswith(core.HOME) and n[:-len(core.HOME)] not in there:
                self.log('"%s" was skipped: it does not start at the hive.' % n)
        for i, n in enumerate(there, 1):
            self.log("Path %d of %d: %s" % (i, len(there), n))
            self.travel(n)
            if n + core.HOME in found:
                self.status = "Walking back from " + n
                self.follow(found[n + core.HOME])
        shapes = [p for p in found.values() if p.kind == "points"]
        for i, path in enumerate(shapes, 1):
            self.status = "Walking the %s pattern (%d of %d)" % (path.name, i, len(shapes))
            self._origin()
            self.follow(path)
        return "Finished testing every path"

    def run(self, test=None):
        """Run until stopped. Always lets go of every key."""
        ok, why = True, "Stopped"
        try:
            self.io.focus()
            self._mark = self.io.now()
            if not test:
                self.event("start", "Run started")
            why = self._test(test) if test else self._main()
        except Stopped:
            pass
        except Exception as err:      # shown to the user; a crash must not hold keys down
            ok, why = False, str(err) or type(err).__name__
        finally:
            if self.locked and self.io.ready():
                try:
                    self.io.key("shift", True)
                    self.io.key("shift", False)
                except OSError:
                    pass
            self.locked = False
            self._release()
            if self.plan["auto"] and not test:
                self._grow()
                self.save_garden()
            self.phase, self.target = None, ""
            self.status = why
        self.log(why)
        if not test:
            self.event("end" if ok else "error", why)
