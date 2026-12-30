"""Following the built-in paths: turning the camera, finding the cannon, the hive and E
buttons, and stepping back into line where the picture says we drifted. Mixed into Engine.

Every check can only help. When it cannot tell, the path goes on as it would without it.
"""
import math

from . import core, atlas, landmarks
from .log import plain

SEARCH, AROUND, LEAVE = "Find the hive", "Always turn around", "Leave it as it is"
CAMERA = (SEARCH, AROUND, LEAVE)
TOP = (0.3, 0.0, 0.7, 0.3)      # where the game shows its E button
BUTTON = (238, 238, 242)        # the button's own colour
# A hive's colours by day, by night, gifted and unshaded.
HIVE = ("d28f0c c08200 916507 845c00 b97e03 aa7400 ffb325 694a00 e39d1f a28645").split()
SETTLE = 0.35                   # seconds to stand still before a picture
LINE_UP = 1.5                   # studs: closer than this is on the line
AGAIN = 20.0                    # seconds between looks while gathering
NEAR = [(1, 0), (-1, 0), (0, 1), (0, -1), (1, 1), (-1, -1), (1, -1), (-1, 1)]


class Astray(Exception):
    """Surely in the wrong place."""


class NoCannon(Exception):
    pass


def _near(colours, tolerance):
    span = range(-tolerance, tolerance + 1)
    return {(r + i) << 16 | (g + j) << 8 | (b + k) for r, g, b in colours
            for i in span for j in span for k in span
            if 0 <= r + i <= 255 and 0 <= g + j <= 255 and 0 <= b + k <= 255}


_HIVE = _near([tuple(int(c[i:i + 2], 16) for i in (0, 2, 4)) for c in HIVE], 4)
_BUTTON = _near([BUTTON], 5)


def shows_hive(frame):
    """True when enough of the bottom quarter is in solid runs of hive colour."""
    if not frame:
        return False
    px, w, found = memoryview(frame.data).cast("I"), frame.w, 0
    long = max(3, w // 96)
    for y in range(frame.h * 3 // 4, frame.h):
        run = 0
        for v in px[y * w:(y + 1) * w]:
            if v & 0xFFFFFF in _HIVE:
                run += 1
            else:
                found += run if run >= long else 0
                run = 0
        found += run if run >= long else 0
    return found >= 0.0022 * w * (frame.h - frame.h * 3 // 4)


def _runs(frame, x0, x1):
    """For every other row: the lengths of its runs in the button's colour, in steps of 6 points."""
    px, w = memoryview(frame.data).cast("I"), frame.w
    for y in range(0, frame.h, 2):
        run, out = 0, []
        for v in px[y * w + x0:y * w + x1:6]:
            if v & 0xFFFFFF in _BUTTON:
                run += 1
            elif run:
                out.append(run)
                run = 0
        yield out + [run]


def _rows(frame, x0, x1, least, most):
    rows = 0
    for runs in _runs(frame, x0, x1):
        rows = rows + 1 if any(least <= r <= most for r in runs) else 0
        if rows >= 2:
            return True
    return False


def shows_button(frame):
    """True when the light box of the game's E button is there. It is always left of the middle."""
    return bool(frame) and frame.w >= 60 and _rows(frame, 0, frame.w // 2, 6, 999)


def shows_view_hive(frame):
    """True when the small R box of "View Hive" is there, right of the middle. Only your own hive shows it."""
    return bool(frame) and frame.w >= 60 and _rows(frame, frame.w // 2, frame.w, 5, 8)


def gold(frame):
    """How much of the upper half is the gold of the hives. Facing them it was 0.28 to 0.52 on a real screen."""
    if not frame:
        return 0.0
    d, w, hits, seen = frame.data, frame.w, 0, 0
    for y in range(frame.h // 10, frame.h * 6 // 10, 3):
        for i in range(y * w * 4, (y + 1) * w * 4, 12):
            b, g, r = d[i], d[i + 1], d[i + 2]
            hits += r > 60 and 0.55 * r < g < 0.95 * r and b < 0.45 * g
            seen += 1
    return hits / max(1, seen)


def speed_from(tiles):
    """How much faster you really walk than was thought, from the measured way to the cannon. None when it fits, or is unclear.

    The hives stand at fixed places, so a way that ends between two of them means the walk speed is off by a little.
    """
    ratios = sorted(((PAST + atlas.HIVES * slot) / tiles for slot in range(1, 7)), key=lambda r: abs(r - 1))
    best, other = abs(ratios[0] - 1), abs(ratios[1] - 1)
    near_first = tiles < 1.5 * atlas.HIVES              # too short a way to tell
    return ratios[0] if 0.03 <= best <= 0.12 and other >= 2 * best and not near_first else None


PAST = 0.5      # tiles from one hive's width past the first to where the cannon's button shows


class Guide:
    # ---- what is on screen ----
    def _button(self):
        self.wait(0)                    # never judge a picture of another window
        look = getattr(self.io, "region", None)
        seen = shows_button(look(*TOP)) if look else False
        self._count()
        return seen

    def _label(self):
        """What the E button says, or "" when it cannot be read."""
        if not self.reader:
            return ""
        size = self.hud.size()
        top = (self.hud.offset() + 34) / size[1] if size and self.hud.known() else 0    # below "Honey" and "Pollen"
        return plain(" ".join(t for t, _, y in self._text(TOP) if y > top))

    def _view_hive(self):
        """True on your own hive's pad, whether there is anything to convert or not."""
        self.wait(0)
        look = getattr(self.io, "region", None)
        seen = shows_view_hive(look(*TOP)) if look else False
        self._count()
        return seen

    def hive_says(self):
        """What your hive offers: "ready", "making", "empty" (bag and balloon), or None away from it."""
        text = self._label()
        if "collectpollen" in text or "flowerfield" in text:
            return "empty"
        if "stopmaking" in text:
            return "making"
        if "makehoney" in text:
            return "ready"
        if not self._view_hive():
            return None
        if not self._button():
            return "empty"
        return "ready" if self.hud.make_honey() else "making"

    def _at_cannon(self):
        if not self._button():
            return False
        text = self._label()
        return "cannon" in text or not any(w in text for w in ("honey", "pollen", "hive"))

    def _at_hive(self):
        if self._view_hive():
            return True
        if not self._button():
            return False
        text = self._label()
        return not text or any(w in text for w in ("honey", "pollen", "hive", "convert"))

    def _at_claim(self):
        return self._button() and (not self.reader or "claim" in self._label())

    # ---- the camera ----
    def face(self):
        """After a reset, turn the camera the way the built-in paths expect, and zoom out."""
        self.mapped = True
        if self.set["camera"] == LEAVE:
            return
        for tries in range(3):
            tilted, sides = False, []
            for i in range(1, 5):
                self.wait(0.3)
                view = self.io.frame(480)
                sides.append(gold(view))
                if self.set["camera"] == AROUND or shows_hive(view):
                    self.turn(4)
                    if tilted:
                        self.quick("pgup")
                    self.quick("o", 5)
                    return
                self.turn(4)
                if i == 2:              # look lower the second time round
                    self.quick("pgdn")
                    tilted = True
            if tilted:
                self.quick("pgup")
            low, high = sorted(sides[:2])
            if high >= 0.15 and high > 1.5 * low:       # one side is clearly the golden one
                if sides[1] > sides[0]:
                    self.turn(4)
                self.quick("o", 5)
                return
            if tries < 2:
                self.log("Your hive was not in view. Resetting to look again.")
                self.reset()
        raise RuntimeError('Your hive could not be seen after a reset. In Settings, under Game, change '
                           '"Camera after a reset", then test one path')

    def quick(self, name, times=1):
        for _ in range(times):
            self.hold(name, True)
            self.wait(atlas.TAP)
            self.hold(name, False)
            self.wait(atlas.GAP)

    def turn(self, steps):
        """Turn the camera by steps of 45 degrees. Below zero is left."""
        self.quick("." if steps > 0 else ",", abs(steps))

    def _unturn(self):
        """Put the camera back as it was, for routes that were recorded without turning it."""
        if self.mapped:
            left = self.yaw % 8
            self.turn(8 - left if left > 4 else -left)
            self.quick("pgdn" if self.pitch > 0 else "pgup", abs(self.pitch))
            self.mapped, self.yaw, self.pitch = False, 0, 0

    def field_turns(self, f):
        """Your own number, or the usual one for this field."""
        if f["turns"]:
            n = f["turns"] % 8
            return n - 8 if n > 4 else n
        return atlas.TURNS.get(f["name"], 0) if atlas.built_in(self.routes.get(f["name"])) else 0

    def take_place(self, f):
        """Walk from where the route ended to the chosen part of the field, and count from there.

        Returns how far that was, so the trip home can start where the route ended.
        """
        self._origin()
        self.edge, self.push = (0.0, 0.0), 0.0
        n = core.STARTS.index(f["start"])
        if not n:
            return 0.0, 0.0
        angle = (n - 1) * math.pi / 4
        way = [round(math.copysign(1, v)) if abs(v) > 0.1 else 0 for v in (math.sin(angle), math.cos(angle))]
        far = atlas.half(f["name"])
        place = [w * max(0.0, size - f["distance"] * core.FLOWER) for w, size in zip(way, far)]
        self.go(*place)
        self.steer(0, 0)
        self.edge = tuple(w * size - at for w, size, at in zip(way, far, place))
        self.push = f["align"] * core.FLOWER
        self._origin()
        self.square_up()
        return tuple(place)

    def turn_edge(self, turns):
        """The camera turned, so the edge now lies another way."""
        a = turns * math.pi / 4
        x, z = self.edge
        self.edge = (x * math.cos(a) - z * math.sin(a), x * math.sin(a) + z * math.cos(a))

    def square_up(self):
        """Walk into the wall and back, so any drift is gone."""
        if not self.push:
            return
        x, z = self.edge
        size = math.hypot(x, z)
        if not size:
            return
        more = 1 + self.push / size
        self.go(x * more, z * more)
        self.steer(0, 0)
        self.pos = [x, z]               # the wall stopped us here
        self.go(0, 0)
        self.steer(0, 0)

    # ---- playing a built-in path ----
    def play_map(self, name):
        if name == atlas.JOIN:
            return self.claim()
        home, at_cannon = atlas.ends(name) == "hive", False
        if not home:
            self.face()
            sure = self.set["no_cannon"] and self.set["hive_slot"]      # the cannon's button may not show when it is locked
            if not self.slot and not sure and (self.find_hive or not self.set["hive_slot"]):
                at_cannon = self._learn_slot()
        slot = self.slot or self.set["hive_slot"]
        if not slot:
            raise RuntimeError("Your hive slot could not be found. Choose it in Settings, under Game")
        items = atlas.build(name, slot, self.set["bees"], self.speed())
        if at_cannon and atlas.by_cannon(name):
            items = items[2:]           # it stands at the cannon already
        elif at_cannon:
            self._back_to_hive()
        for kind, what in items:
            if kind == "walk":
                self.follow(what)
            elif kind == "cannon":
                self._find_cannon()
            else:
                self._check(what)
        if home:
            self._find_pad()

    def _sweep(self, key, back, tiles, there):
        """Hold a key until something shows, then step back if it was passed."""
        limit = self.active + tiles * atlas.TILE / max(1.0, self.speed())
        self.hold(key, True)
        while self.active < limit and not there():
            self.wait(0.03)
        self.hold(key, False)
        if self.active >= limit:
            return False
        for _ in range(9):
            self.wait(0.4)
            if there():
                return True
            self._cover(back, 1.5 * atlas.TILE)
        return False

    def _back_to_hive(self):
        phase, status = self.phase, self.status
        self.reset()
        self.at_spawn, self.phase, self.status = False, phase, status
        self.face()

    def _learn_slot(self):
        """Find out which hive is yours, and remember it until the macro stops.

        The six hives stand in a row, 9.2 tiles apart, and the red cannon is just past the first.
        So the way from your own hive to the cannon tells the slot. True when it now stands at the cannon.
        """
        saved = self.set["hive_slot"]
        for _ in range(2):
            if not self.reader:
                break
            tiles = self._to_cannon()
            if tiles:
                at = (tiles - PAST) / atlas.HIVES
                slot = min(6, max(1, round(at)))
                if saved and abs(at - slot) > 0.35 and abs(at - saved) < 0.65:
                    slot = saved            # halfway between two: yours is one of them
                self.slot = slot
                self.log("You are in hive slot %d. Remembered until the macro stops." % slot)
                if self.own and self.speed_fix == 1.0 and self.faster == (0.0, 1.0):
                    fix = speed_from(tiles)
                    if fix:
                        self.trust_speed(fix)
                return True
            self._back_to_hive()
        if saved:
            self.slot = saved
            self.log("Your hive slot could not be measured, so slot %d from Settings is used." % saved)
        return False

    def _to_cannon(self):
        """Walk along the hives to the cannon. Returns how far that was in tiles, or None."""
        self.status, before = "Finding your hive slot", self.status
        self._cover("w", 5 * atlas.TILE)
        start, far = self.walked, []

        def there():
            tiles = (self.walked - start) / atlas.TILE
            if tiles < 5 or not self._button() or "cannon" not in self._label():
                return False
            self.hold("space", False)
            far.append(tiles)
            return True

        self.hold("space", True)            # keeps jumping, which gets it onto the cannon's platform
        found = self._sweep("d", "a", 66, there)
        self.hold("space", False)
        self.status = before
        return far[0] if found else None

    def _find_cannon(self):
        self.status, before = "Looking for the cannon", self.status
        self.follow(atlas.approach())
        if not self._sweep("d", "a", 45, self._at_cannon):
            raise NoCannon()
        self.status = before

    def _find_pad(self):
        """Walk along the hives to your own."""
        if self._at_hive() or self._sweep("a", "d", 62, self._at_hive):
            return
        if self.stay:
            self.log("Your hive pad was not found, so this walk ended in the wrong place.")
            return
        self.log("Your hive pad was not found, so the macro reset instead.")
        if self.find_hive and not self.slot_doubt:
            self.slot, self.slot_doubt = None, True     # maybe the slot was wrong: measure once more
        self.reset()

    def claim(self):
        """After joining: take the hive you chose, or the first free one."""
        want = self.slot or self.set["hive_slot"]
        self.quick("o", 8)
        if want:
            self.follow(atlas.claim_walk(want))
            self.wait(0.5)
            if self._at_claim():
                return self._claimed(want)
            self.reset()
        self.follow(atlas.claim_walk(1))
        for slot in range(1, 7):
            if slot > 1:
                self._cover("a", 9.2 * atlas.TILE)
            self.wait(0.5)
            if self._at_claim():
                return self._claimed(slot)
        from .engine import Lost
        raise Lost("No free hive was found")

    def _claimed(self, slot):
        self.tap("e", 0.5)
        self.slot = self.set["hive_slot"] = slot
        self.event("slot", str(slot))
        self.log("Claimed hive slot %d." % slot)

    # ---- landmarks ----
    def _shot(self):
        self.steer(0, 0)
        self.wait(SETTLE)
        frame = self.io.frame(landmarks.WIDE)
        self._count()
        self.scale = self.set["view_studs"] / frame.h if frame else 1.0
        return landmarks.take(frame)

    def _check(self, key):
        """Are we where this path always passes? If not quite, walk there."""
        if not self.set["landmarks"]:
            return
        shot, first = self._shot(), None
        for _ in range(3):
            if not shot:
                return
            seen = self.marks.find(key, shot, self.scale)
            if seen[0] == "lost" and self.strict:
                raise Astray("This does not look like the way to " + key.partition(" (")[0].partition("#")[0])
            if seen[0] != "near":
                break
            off = max(abs(seen[1]), abs(seen[2]))
            first = off if first is None else first
            if off < LINE_UP:
                break
            self.pos = [seen[1], seen[2]]
            self.go(0, 0)
            shot = self._shot()
        if first and first >= LINE_UP:
            self.log("Lined up again: it was %.0f studs off." % first)
            self.stats["fixes"] = self.stats.get("fixes", 0) + 1
        if shot:
            self.shots.append((key, shot, self.scale))

    def learn(self, worked):
        """Keep the pictures of a trip that worked. Forget those of one that did not."""
        if worked and self.shots:
            for key, shot, scale in self.shots:
                self.marks.add(key, shot, scale)
            self.marks.save()
        self.shots = []

    def arrive(self, name):
        """The last check: the E button for a machine, the look of the ground for the rest."""
        route = self.routes[name]
        real = route["map"] if atlas.built_in(route) else name
        self.sought = None
        if atlas.plain_name(real) in atlas.SEEK and atlas.built_in(route):
            self.sought = self.seek(atlas.plain_name(real))
        elif atlas.built_in(route) and real != atlas.JOIN and atlas.ends(real) == "prompt":
            self._find_button(real)
        elif real != atlas.JOIN:
            self._check(real + "#end")

    def seek(self, name):
        """Walk around the edge of the field until the button with the right words shows.

        Nobody has published where it is, so nothing is pressed unless the words match.
        """
        self._origin()
        if not self.reader:
            self.log("%s needs text reading to find its button." % name)
            return False
        words, wide = [plain(w) for w in atlas.words(name)], atlas.half(atlas.SEEK[name])
        self.status = "Looking for " + name

        def there():
            return self._button() and any(w in self._label() for w in words)
        for much in (0.85, 1.0, 1.2):
            x, z = wide[0] * much, wide[1] * much
            for spot in ((-x, z), (x, z), (x, -z), (-x, -z), (-x, z)):
                if not self.go(*spot, look=there):
                    self.steer(0, 0)
                    self.wait(0.3)
                    if there():
                        self.log("Found the %s %.0f flowers to the %s and %.0f %s of the middle of %s Field." % (
                            name, abs(self.pos[0]) / core.FLOWER, "right" if self.pos[0] > 0 else "left",
                            abs(self.pos[1]) / core.FLOWER, "ahead" if self.pos[1] > 0 else "behind", atlas.SEEK[name]))
                        return True
        self.steer(0, 0)
        return False

    def pick_up(self, route):
        """Walk over what a Beesmas machine dropped."""
        made = self.routes.get(route)
        if not atlas.built_in(made):
            return
        found = atlas.loot_walk(atlas.plain_name(made["map"]), self.speed())
        if found:
            self.status = "Picking up"
            self.wait(found[0])
            self.follow(found[1])

    def _find_button(self, name):
        """Take small steps around until the E button shows."""
        if not self.set["landmarks"] or not hasattr(self.io, "region"):
            return
        words = [plain(w) for w in atlas.words(name)]

        def right():
            if not self._button():
                return False
            text = self._label()
            if text and not any(w in text for w in words) and any(
                    w in text for w in ("cannon", "makehoney", "collectpollen")):
                return False
            self.label = text
            return True
        self.wait(0.3)
        if right():
            return
        self._origin()
        for far in (5.0, 10.0):
            for x, z in NEAR:
                self.go(x * far, z * far)
                self.steer(0, 0)
                self.wait(0.15)
                if right():
                    self.log("Stepped over to the E button for %s." % name)
                    self.stats["fixes"] = self.stats.get("fixes", 0) + 1
                    return
        self.go(0, 0)
        self.steer(0, 0)
        if self.strict:
            raise Astray("No E button showed at " + name)
        self.log("No E button showed at %s. Pressing E anyway." % name)

    # ---- staying in line while gathering ----
    def centre(self):
        """Take the picture that marks the middle of this trip's pattern."""
        self.middle, self.lost_looks, self.look_at = None, 0, self.active + AGAIN
        self.middle_at = (0.0, 0.0)     # where that picture was taken
        if self.set["landmarks"]:
            self.middle = self._shot()

    def recentre(self):
        """Back in the middle after a lap: is it still the middle?"""
        if self.middle is None or self.active < self.look_at:
            return
        self.look_at = self.active + AGAIN
        shot = self._shot()
        if not shot:
            return
        score, x, y = landmarks.compare(shot, self.middle)
        if score < landmarks.GOOD:
            self.lost_looks = self.lost_looks + 1 if score < landmarks.POOR else 0
            return
        self.lost_looks = 0
        x, z = self.middle_at[0] + x * self.scale, self.middle_at[1] - y * self.scale
        off = max(abs(x), abs(z))
        if off >= LINE_UP:
            self.pos = [x, z]           # so the pattern walks back to its middle
            self.fixed = max(self.fixed, off)
            self.stats["fixes"] = self.stats.get("fixes", 0) + 1
        elif score > 0.8:
            self.middle, self.middle_at = shot, (x, z)      # follow slow changes of light
