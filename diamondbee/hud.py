"""Reading the game's own interface: backpack, buffs, messages, question boxes and menus.

The game draws these at a fixed size in fixed places, so nothing has to be pointed at first.
Positions, colours and the small pictures come from Natro Macro (GPL-3.0): see natro/CREDITS.md.
It only looks at the screen. Every answer can be None, meaning "could not tell".
"""
import base64
import json
import os
import random
import zlib

from . import arena

HERE = os.path.dirname(os.path.abspath(__file__))
SMALLEST = (800, 520)           # the game rearranges its menus below about this size
MOST = 300                      # points of a picture that are compared
SAID = 420                      # messages stack up in this square at the bottom right

# Percent, and the colour of the backpack bar at that point, from green to red.
BAG = [(0, 0x41FF80), (10, 0x42FE85), (15, 0x44FB84), (20, 0x47F782), (25, 0x4BF280), (30, 0x4FEC7D),
       (35, 0x55E57A), (40, 0x5BDC76), (45, 0x62D272), (50, 0x69C86D), (55, 0x72BC68), (60, 0x7BAF62),
       (65, 0x85A05C), (70, 0x909155), (75, 0x9C804E), (80, 0xA96E46), (85, 0xB65D3F), (90, 0xC44A37),
       (95, 0xD3342E), (100, 0xF70017)]
EMPTY = 0x80                    # measured on a real screen: 118 at most, and every fuller colour is brighter
# Buffs shown by a strip of one colour along the bottom of their square.
STACKED = {"Focus": 0x22FF06, "Bomb Combo": 0x272727, "Balloon Aura": 0xFAFD38, "Clock Buff": 0xE2AC35,
           "Precision": 0x8F4EB4, "Inspire": 0xF4EF14, "Reindeer Fetch": 0xCC2C2C}
# How the number on the haste icon looks: every other point of its lower right part, light (#) and dark (o).
# Taken from pictures of the real game at 2560 wide. 7 and 10 come from the same numbers on a boost icon.
STACKS = {
    2: "......o..o../.ooooo..o#o./.o...o..o#o./...#o.o.#o../.o##o.o.o.../...o.o#...o./.oo.ooooooo.",
    3: "......o..o../.oooo..oo.../.o...o....../...#o...o#../.o##o..oo#o./...o.o.##.../.oo.oo.oo...",
    4: "............/.oooo..o#.../.o...oo#o.../...#oo.oo.o./.o##oo####o./...o.o..o.../.oo.oo..oo..",
    5: "......###.../.ooooo#ooo../.o...o###.../...#ooooo#o./.o##o...o#../...o.o.##o../.oo.ooooo...",
    6: ".......o..../.oooo.o#o.../.o...o.oo.../...#oo###.../.o##oo#oo#o./...o.o.##.../.oo.oo.oo...",
    7: "......####o./.oooo.ooo#o./.o...o.o.o../...#oo.#o.../.o##o..o..../...o.o.o..../.oo.oo.oo...",
    8: "......o..o../.ooooo.oo#../.o...o.##.../...#oo#oo#../.o##oo#oo#o./...o.o.##.../.oo.oo.oo...",
    9: "......o..o../.ooooo#oo#../.o...o#oo#o./...#o.o..#../.o##o..o.o../...o.o....../.oo.oo......",
    10: "...o.oo...o./.ooo#o..o.o./o#o.#o.o.o../#o..#o#o.o../....#o.o..../o.o.#oo###o./.oo.oo.ooo..",
}
CELL = 38                       # points from one buff icon to the next, from the left edge
PLAIN = {"Jelly Bean Sharing": 0xF9CCFF, "Baby Love": 0x8DE4F3, "Science Enhancement": 0xF4A90D}
NECTAR = {"Comforting": 0x7E9EB3, "Motivating": 0x937DB3, "Satisfying": 0xB398A7,
          "Refreshing": 0x78B375, "Invigorating": 0xB35951}
BEARS = ("brown", "black", "panda", "polar", "gummy", "science", "mother")
FIELDS = {"Bamboo": "bamboo", "Blue Flower": "blueflower", "Cactus": "cactus", "Clover": "clover",
          "Coconut": "coconut", "Dandelion": "dandelion", "Mountain Top": "mountaintop",
          "Mushroom": "mushroom", "Pepper Patch": "pepper", "Pine Tree": "pinetree",
          "Pineapple Patch": "pineapple", "Pumpkin": "pumpkin", "Rose": "rose", "Spider": "spider",
          "Strawberry": "strawberry", "Stump": "stump", "Sunflower": "sunflower"}
# What the game says when something is over, by the name of the mob.
DEFEATED = {"ladybug": "ladybug", "rhino beetle": "rhino", "spider": "spider", "mantis": "mantis",
            "werewolf": "werewolf", "scorpion": "scorpion", "tunnel bear": "tunnelbeardead",
            "mondo chick": "chickdead", "commando chick": "chickdead", "coconut crab": "crab",
            "king beetle": "king"}
TABS = {"items": (30, "itemmenu"), "quests": (85, "questlog")}
PRIZES = {"microconverter": "Micro-Converter", "blueextract": "Blue Extract", "cyantrim": "Sticker",
          "fielddice": "Field Dice", "jellybean": "Jelly Beans", "magicbean": "Magic Bean",
          "redextract": "Red Extract", "royaljelly": "Royal Jelly", "starjelly": "Star Jelly",
          "sunflowerseed": "Sunflower Seed", "tropicaldrink": "Tropical Drink", "mooncharm": "Moon Charm",
          "cloudvial": "Cloud Vial", "softwax": "Soft Wax", "hardwax": "Hard Wax",
          "swirledwax": "Swirled Wax", "nightbell": "Night Bell", "supersmoothie": "Super Smoothie",
          "smoothdice": "Smooth Dice", "silveregg": "Silver Egg", "goldegg": "Gold Egg",
          "diamondegg": "Diamond Egg"}


def rgb(number):
    return number >> 16, number >> 8 & 255, number & 255


class Needle:
    """A small picture to look for. See-through points are left out."""

    def __init__(self, w, h, points):
        self.w, self.h = w, h
        random.Random(1).shuffle(points)        # spread out, so a wrong place is dropped at once
        self.points = points[:MOST]

    @classmethod
    def solid(cls, w, h, colour):
        c = rgb(colour) if isinstance(colour, int) else colour
        return cls(w, h, [(x, y, c) for y in range(h) for x in range(w)])


def _load():
    with open(os.path.join(HERE, "natro", "images.json"), encoding="utf-8") as fh:
        raw = json.load(fh)
    out = {}
    for name, (w, h, data) in raw.items():
        p = zlib.decompress(base64.b64decode(data))
        out[name] = Needle(w, h, [(x, y, tuple(p[i:i + 3])) for y in range(h) for x in range(w)
                                  for i in [(y * w + x) * 4] if p[i + 3]])
    return out


IMAGES = _load()
PASSES = {}         # translate tables: which values of one channel are near enough


def _near(value, tolerance):
    key = value, tolerance
    if key not in PASSES:
        PASSES[key] = bytes(abs(v - value) <= tolerance for v in range(256))
    return PASSES[key]


def _mask(frame, colour, tolerance):
    """One byte per point of the frame, 1 where it has this colour, as one big number."""
    if not hasattr(frame, "masks"):
        frame.masks, frame.planes = {}, (frame.data[2::4], frame.data[1::4], frame.data[0::4])
    key = colour, tolerance
    if key not in frame.masks:
        n = None
        for plane, value in zip(frame.planes, colour):
            m = int.from_bytes(plane.translate(_near(value, tolerance)), "little")
            n = m if n is None else n & m
            if not n:
                break
        frame.masks[key] = n
    return frame.masks[key]


def find(frame, needle, tolerance=0, box=None, most=5000):
    """Every place a needle is, as [(x, y)] of its top left, row by row.

    All places are compared at the same time: one shift and one AND for each point of the needle.
    """
    if not frame or needle.w > frame.w or needle.h > frame.h or not needle.points:
        return []
    left = None
    for x, y, colour in needle.points:
        m = _mask(frame, colour, tolerance) >> 8 * (y * frame.w + x)
        left = m if left is None else left & m
        if not left:
            return []
    x0, y0, x1, y1 = box or (0, 0, frame.w, frame.h)
    raw, out, at = left.to_bytes(frame.w * frame.h, "little"), [], -1
    while True:
        at = raw.find(1, at + 1)
        if at < 0 or len(out) >= most:
            return out
        y, x = divmod(at, frame.w)
        if x0 <= x and x + needle.w <= min(x1, frame.w) and y0 <= y and y + needle.h <= min(y1, frame.h):
            out.append((x, y))


def bag_percent(colour):
    """How full the backpack is, from the colour of its bar. None when it is no bar colour."""
    if colour[0] >= 0xE0 and colour[1] <= 0x24 and 0x10 <= colour[2] <= 0x27:
        return 100.0
    best = None
    for (p0, c0), (p1, c1) in zip(BAG, BAG[1:]):
        a, b = rgb(c0), rgb(c1)
        d = [v - u for u, v in zip(a, b)]
        t = sum((c - u) * k for c, u, k in zip(colour, a, d)) / sum(k * k for k in d)
        t = min(1.0, max(0.0, t))
        off = max(abs(c - u - k * t) for c, u, k in zip(colour, a, d))
        if best is None or off < best[0]:
            best = off, p0 + (p1 - p0) * t
    return best[1] if best[0] <= 12 else None


def bars(frame, full=0x1FE744, lost=0x6B131A, tall=4):
    """Bars in two colours, as percent left. Used for the health of mobs."""
    return [b[0] for b in bar_places(frame, full, lost, tall)]


def bar_places(frame, full=0x1FE744, lost=0x6B131A, tall=4):
    """The same with where each is: (percent, x of its middle, y, width)."""
    if not frame:
        return []
    good, bad = (set(find(frame, Needle.solid(1, tall, c))) for c in (full, lost))
    out, seen = [], set()
    for x, y in sorted(good | bad, key=lambda p: (p[1], p[0])):
        if (x, y) in seen or (x - 1, y) in good or (x - 1, y) in bad:
            continue
        a = b = 0
        while (x + a + b, y) in good or (x + a + b, y) in bad:
            if (x + a + b, y) in good:
                a += 1
            else:
                b += 1
        for i in range(a + b):          # the same bar again, a row lower
            seen.update((x + i, y + j) for j in range(1, 40))
        if a + b >= 8:
            out.append((100.0 * a / (a + b), x + (a + b) / 2, y, a + b))
    return out


class Hud:
    """Reads one game window through io.size() and io.crop(). Without those it knows nothing."""

    def __init__(self, io):
        self.io, self.shift, self.shift_for, self.look_at = io, None, None, 0.0
        self.stacks, self.read_stacks = 0, {}   # haste seen last; numbers already read, by picture

    # ---- the window ----
    def size(self):
        get = getattr(self.io, "size", None)
        return get() if get else None

    @property
    def ready(self):
        return bool(self.size())

    def crop(self, x, y, w, h):
        """Part of the window at its real size. Its corner is kept in .at"""
        size = self.size()
        if not size:
            return None
        x0, y0 = max(0, int(x)), max(0, int(y))
        w, h = min(size[0], int(x + w)) - x0, min(size[1], int(y + h)) - y0
        frame = self.io.crop(x0, y0, w, h) if w > 0 and h > 0 else None
        if frame:
            frame.at = x0, y0
        return frame

    def _seen(self, name, x, y, w, h, tolerance):
        """Where a picture is in the window, or None."""
        frame = self.crop(x, y, w, h)
        hit = find(frame, IMAGES[name], tolerance)
        return (hit[0][0] + frame.at[0], hit[0][1] + frame.at[1]) if hit else None

    def part(self, x, y):
        """Window points as a fraction of the window, for the mouse."""
        w, h = self.size()
        return x / w, y / h

    def box(self, x, y, w, h):
        """A rectangle of the window in fractions, for reading text."""
        full = self.size()
        if not full:
            return None
        return (max(0.0, x / full[0]), max(0.0, y / full[1]),
                min(1.0, (x + w) / full[0]), min(1.0, (y + h) / full[1]))

    def known(self):
        """True when the game's top bar was recognised, which every fixed place depends on."""
        self.offset()
        return self.shift is not None

    def offset(self):
        """How far the interface sits below its usual place."""
        size = self.size()
        if not size:
            return 0
        if self.shift is None or self.shift_for != size:
            if self.shift_for == size and self.io.now() < self.look_at:
                return 0
            self.shift, self.shift_for, self.look_at = None, size, self.io.now() + 5
            frame = self.crop(size[0] // 2, 0, 60, 100)
            for x, y in find(frame, IMAGES["toppollen"], 20):
                if not find(frame, Needle.solid(41, 10, 0x121517), 20, (x, y, x + 41, y + 10)):
                    self.shift = y - 14
                    break
        return self.shift or 0

    def small(self):
        size = self.size()
        return bool(size) and (size[0] < SMALLEST[0] or size[1] < SMALLEST[1])

    # ---- backpack and honey ----
    def bag(self):
        size = self.size()
        frame = self.crop(size[0] // 2 + 62, self.offset() + 6, 1, 1) if size else None
        if not frame:
            return None
        colour = frame.px(0, 0)
        found = bag_percent(colour)
        # An empty bar has no colour of its own: it is a dark, see-through grey.
        return 0.0 if found is None and max(colour) <= EMPTY and self.known() else found

    def honey_box(self):
        size = self.size()
        return self.box(size[0] // 2 - 241, self.offset(), 140, 36) if size else None

    # ---- buffs ----
    def _strip(self):
        size = self.size()
        return self.crop(0, self.offset() + 30, size[0], 50) if size else None

    @staticmethod
    def _digits(frame, box, most):
        """The number written on a buff: single digits stand for themselves, and a 1 for x10."""
        if most <= 10:
            for n in range(9, 0, -1):
                if find(frame, IMAGES["digit/%d" % n], 0, box):
                    return 10 if n == 1 else n
            return 1
        found = {}
        for n in (9, 8, 7, 6, 5, 4, 2, 0, 1, 3):
            for x, _ in find(frame, IMAGES["digit/%d" % n], 1, box):
                # Parts of a 4 look like a 1, and parts of an 8 like a 3.
                if (n == 1 and found.get(x - 5) == 4) or (n == 3 and found.get(x - 1) == 8):
                    continue
                if not any(abs(x - other) < 3 for other in found):
                    found[x] = n
        text = "".join(str(found[x]) for x in sorted(found))
        return min(most, int(text)) if text and int(text) else 1

    def _hastes(self, frame):
        """(haste stacks, coconut haste, melody)"""
        stacks, coconut, melody = 0, False, False
        cells = sorted({x // CELL for x, _ in find(frame, Needle.solid(5, 1, 0xF0F0F0), 0, (0, 30, frame.w, 50), most=2000)})
        moving = False
        for cell in cells:
            x = cell * CELL
            if not any(all(frame.px(min(frame.w - 1, x + i), y) == (240, 240, 240) for i in (2, CELL - 3))
                       for y in (43, 44) if y < frame.h):       # an icon that is growing or sliding to its place
                moving = True
                continue
            # Both icons are light grey. Only the note has something dark at its lower left.
            if find(frame, Needle.solid(3, 2, 0x242424), 12, (x + 2, 22, x + 15, 42)):
                melody = True
            elif not stacks:            # normal haste is always the first one
                stacks = self._stacks(frame, x)
            else:
                coconut = True
        if moving and not stacks:
            stacks = self.stacks        # it is settled again in a moment
        self.stacks = stacks
        return stacks, coconut, melody

    def _stacks(self, frame, x):
        """The number on the haste icon that starts at x. An unreadable one keeps the last number."""
        part = [frame.data[(y * frame.w + x) * 4:(y * frame.w + min(frame.w, x + CELL)) * 4] for y in range(22, min(46, frame.h))]
        key = b"".join(part)
        if key not in self.read_stacks:
            if len(self.read_stacks) > 300:
                self.read_stacks.clear()
            self.read_stacks[key] = self._read_stacks(frame, x)
        return self.read_stacks[key] or self.stacks or 1

    def _read_stacks(self, frame, x):
        def look(px, py):
            if not (0 <= px < frame.w and 0 <= py < frame.h):
                return "."
            c = frame.px(px, py)
            return "#" if min(c) >= 0xF2 else "o" if max(c) < 0x70 else "."

        light = sum(frame.px(px, py) == (243, 243, 243) for py in range(22, min(44, frame.h))
                    for px in range(x + 14, min(frame.w, x + CELL)))
        if light < 3:
            return 1                    # nothing is written on a single stack
        best = 0.0, None
        for dy in (-1, 0, 1):
            for dx in (0, 1):
                seen = "/".join("".join(look(x + 14 + dx + 2 * i, 29 + dy + 2 * j) for i in range(12)) for j in range(7))
                for n, shape in STACKS.items():
                    marks = [a == b for a, b in zip(shape, seen) if a in "#o"]
                    best = max(best, (sum(marks) / len(marks), n))
        if best[0] >= 0.85:
            return best[1]
        for n in range(9, 1, -1):       # a 1 alone proves little: a moving x4 has one too
            if find(frame, IMAGES["digit/%d" % n], 0, (x + 6, 15, x + 44, 50)):
                return n
        return None

    def _factors(self, frame, stacks, coconut):
        add = 10.0 * coconut
        if any(find(frame, IMAGES["bear" + b], 8, (0, 41, frame.w, 48)) for b in BEARS):
            add += 4.0
        times = 1 + 0.1 * stacks
        row = (0, 43, frame.w, 46)
        if find(frame, Needle.solid(20, 1, 0xEDDB4C), 0, row):
            times *= 2                  # Haste+
        if find(frame, IMAGES["oil"], 4, row):
            times *= 1.2
        if find(frame, IMAGES["smoothie"], 4, row):
            times *= 1.25
        return add, times

    def speed(self):
        """What the buffs do to your walk speed: (added, times). (0, 1) with none."""
        frame = self._strip()
        if not frame:
            return 0.0, 1.0
        stacks, coconut, _ = self._hastes(frame)
        return self._factors(frame, stacks, coconut)

    def buffs(self):
        """Every buff it knows, as {name: stacks}. None when nothing can be seen."""
        frame = self._strip()
        if not frame:
            return None
        out, low = {}, (0, 30, frame.w, 50)
        stacks, coconut, melody = self._hastes(frame)
        if stacks:
            out["Haste"] = stacks
        if coconut:
            out["Coconut Haste"] = 1
        if melody:
            out["Melody"] = 1
        row = (0, 43, frame.w, 46)
        for name, hit in (("Haste+", find(frame, Needle.solid(20, 1, 0xEDDB4C), 0, row)),
                          ("Oil", find(frame, IMAGES["oil"], 4, row)),
                          ("Super Smoothie", find(frame, IMAGES["smoothie"], 4, row)),
                          ("Tide Blessing", find(frame, IMAGES["tideblessing"], 0, low)),
                          ("Guiding Star", find(frame, IMAGES["guiding"], 10, low)),
                          ("Festive Mark", find(frame, IMAGES["festivemark"], 6, low))):
            if hit:
                out[name] = 1
        for b in BEARS:
            if find(frame, IMAGES["bear" + b], 8, (0, 41, frame.w, 48)):
                out[b.capitalize() + " Bear Morph"] = 1
        for name, colour in PLAIN.items():
            if find(frame, Needle.solid(5, 1, colour), 0, low):
                out[name] = 1
        for name, colour in STACKED.items():
            hits = find(frame, Needle.solid(5, 1, colour), 0, low)
            if hits:
                x = max(hits)[0]
                out[name] = self._digits(frame, (max(0, x - 20), 15, x + 6, 50),
                                         50 if name == "Inspire" else 10)
        for name in ("Honey Mark", "Pollen Mark"):
            hits = find(frame, IMAGES[name.replace(" ", "").lower()], 6, (0, 20, frame.w, 50))
            if hits:
                x = max(hits)[0]
                out[name] = self._digits(frame, (max(0, x - 20), 15, x + 6, 50), 10)
        hits = find(frame, IMAGES["mondo"], 21, (0, 20, frame.w, 46))
        if hits:
            out["Mondo"] = self._digits(frame, (hits[0][0] + 16, 20, hits[0][0] + 36, 46), 10)
        if find(frame, IMAGES["blessingx100"], 21, (0, 20, frame.w, 50)):
            out["Balloon Blessing"] = 100
        else:
            hits = find(frame, IMAGES["blessing"], 21, (0, 20, frame.w, 50))
            if hits:
                x = hits[0][0]
                out["Balloon Blessing"] = self._digits(frame, (x + 8, 15, x + 36, 50), 100)
        self._colour_boosts(frame, out)
        level = self._level(frame, 0x4880CC, 4)
        if level:
            out["Bubble Bloat"] = round(1 + 5 * level / 100, 1)
        return out

    def _colour_boosts(self, frame, out):
        right = frame.w
        for _ in range(3):
            hits = find(frame, Needle.solid(5, 1, 0x90FF8E), 0, (0, 30, right, 50))
            if not hits:
                return
            x = max(hits)[0]
            near = (max(0, x - 30), 15, max(1, x - 4), 34)
            kind = next((k for k, c in (("Red Boost", 0xE46156), ("Blue Boost", 0x56A4E4))
                         if find(frame, Needle.solid(1, 2, c), 20, near)), "White Boost")
            out[kind] = self._digits(frame, (max(0, x - 20), 15, x + 6, 50), 10)
            right = max(1, x - 30)

    @staticmethod
    def _level(frame, colour, wide=3):
        """How high a colour fills its square, 0 to 100."""
        hits = find(frame, Needle.solid(wide, 1, colour), 0, (0, 30, frame.w, 50))
        if not hits:
            return 0.0
        x = min(hits)[0]
        top = min(y for _, y in find(frame, Needle.solid(wide, 1, colour), 0, (x, 6, x + 38, 50)))
        return min(1.0, max(0.0, (44 - top) / 38)) * 100

    def nectar(self):
        """{nectar: percent}, or None when nothing can be seen."""
        frame = self._strip()
        return {n: self._level(frame, c) for n, c in NECTAR.items()} if frame else None

    def boosted(self):
        """Boosted fields as {field: "booster" or "winds"}. None when nothing can be seen."""
        size = self.size()
        frame = self.crop(0, self.offset() + 36, size[0], 38) if size else None
        if not frame:
            return None
        out = {}
        for field, key in FIELDS.items():
            for v, tolerance in (("0", 35), ("1", 35), ("3", 50)):
                for x, _ in find(frame, IMAGES["boost/%s%s" % (key, v)], tolerance, most=200):
                    cell = x // 38 * 38
                    r, g, b = frame.px(min(frame.w - 1, cell), 37)
                    if 0xB8 <= r <= 0xE1 and 0xA4 <= g <= 0xCD and 0x3A <= b <= 0x63:
                        out[field] = "booster"
                    elif 0xA6 <= r <= 0xCF and 0xB2 <= g <= 0xDB and 0xB8 <= b <= 0xE1:
                        out.setdefault(field, "winds")
        return out

    # ---- messages ----
    def said(self, *names):
        """The first of these messages that shows at the bottom right, or None."""
        size = self.size()
        frame = self.crop(size[0] - SAID, size[1] - SAID, SAID, SAID) if size else None
        return next((n for n in names if frame and find(frame, IMAGES[n], 30)), None)

    def balloon_done(self):
        size = self.size()
        return bool(size) and bool(self._seen("hiveballoon", size[0] - 200, size[1] - 400, 200, 400, 40))

    def dispenser(self):
        """What a dispenser answered: "full", "cooldown", "none", or None."""
        size = self.size()
        frame = self.crop(size[0] // 2 - 200, self.offset(), 400, 125) if size else None
        return next((k for k in ("full", "cooldown", "none")
                     if frame and find(frame, IMAGES["pass" + k], 2)), None)

    def make_honey(self):
        size = self.size()
        return bool(size) and bool(self._seen("makehoney", size[0] // 2 - 200, self.offset() + 36, 400, 120, 2))

    def disconnected(self):
        size = self.size()
        return bool(size) and bool(self._seen("disconnected", size[0] // 2, size[1] // 2, 200, 80, 2))

    def popup(self):
        """Where Roblox's own grey box is, as a box to read, or None."""
        size = self.size()
        if not size:
            return None
        frame = self.crop(size[0] // 2 - 200, size[1] // 2 - 150, 400, 300)
        if any(find(frame, Needle.solid(100, 4, c)) for c in (0x393B3D, 0x272930)):
            return self.box(size[0] // 2 - 200, size[1] // 2 - 150, 400, 300)
        return None

    def loading(self):
        """"loading", "loaded" for the start screen, "" for the game itself. None if unseen."""
        size = self.size()
        frame = self.crop(0, 30, size[0], 150) if size else None
        if not frame:
            return None
        if find(frame, IMAGES["science"], 2):
            return "loaded"
        return "loading" if find(frame, IMAGES["loading"], 4) else ""

    def locked(self):
        """True when shift lock is on."""
        size = self.size()
        return bool(self._seen("shiftlock", 5, size[1] - 54, 50, 50, 2)) if size else None

    # ---- question boxes ----
    def _answer(self, name):
        size = self.size()
        at = self._seen(name, size[0] // 2 - 250, size[1] // 2 - 52, 500, 150, 2) if size else None
        return self.part(at[0] + IMAGES[name].w / 2, at[1] + IMAGES[name].h / 2) if at else None

    def yes(self):
        return self._answer("yes")

    def no(self):
        return self._answer("no")

    def question_box(self):
        size = self.size()
        return self.box(size[0] // 2 - 250, size[1] // 2 - 200, 500, 200)

    def amulets(self):
        """The Keep button, the Replace button, and the text above each. None if not asked."""
        size = self.size()
        at = self._seen("keep", size[0] // 2 - 250, 0, 500, size[1], 2) if size else None
        if not at:
            return None
        x, y = at[0] + 33, at[1] + 14
        return {"keep": self.part(x, y), "replace": self.part(x + 190, y),
                "old": self.box(x - 95, y - 330, 190, 300), "new": self.box(x + 95, y - 330, 190, 300)}

    def dialog(self):
        """Where to click to go on talking, or None when nobody talks."""
        size = self.size()
        if not size:
            return None
        at = self._seen("dialog", size[0] // 2 - 50, 2 * size[1] // 3, 100, size[1] // 3, 10)
        return self.part(size[0] // 2, at[1] - 15) if at else None

    # ---- menus and machines ----
    def tab(self, name):
        x, image = TABS[name]
        off = self.offset()
        return {"at": self.part(x, off + 120), "open": bool(self._seen(image, 0, off + 72, 350, 80, 2)),
                "list": self.box(0, off + 150, 306, self.size()[1] - off - 150)}

    def blender(self, item=""):
        w, h = self.size()
        x, y = w // 2, int(0.48 * h)
        look = self.crop(x - 275, y - 220, 553, 400)
        key = item.replace(" ", "").lower() + "b"
        known = IMAGES.get(key) or IMAGES.get(key[:-1] + "sb")
        return {"next": self.part(x + 230, y + 110), "menu": self.part(x, y + 130),
                "more": self.part(x - 60, y + 140), "go": self.part(x + 70, y + 130),
                "close": self.part(x - 250, y - 200), "take": self.part(x - 120, y + 120),
                "text": self.box(x - 275, y - 220, 170, 245),
                "busy": bool(find(look, IMAGES["endcraftr"], 3)),
                "done": bool(find(look, IMAGES["endcraftg"], 4)),
                "empty": bool(find(look, IMAGES["noitems"], 2)),
                "right": bool(find(look, known, 2, (0, 0, 170, 245))) if known else None}

    def shrine(self, item=""):
        w, h = self.size()
        x, y = int(0.515 * w), int(0.535 * h)
        known = IMAGES.get("shrine/" + item.replace(" ", "").lower())
        look = self.crop(x - 250, y - 100, 500, 300) if known else None
        return {"talk": self.part(w // 2, int(0.74 * h) - 5), "next": self.part(x + 157, y - 45),
                "more": self.part(x + 157, y + 40), "go": self.part(x - 72, y + 116),
                "text": self.box(x - 250, y - 100, 500, 300),
                "right": bool(find(look, known, 2)) if known else None}

    def sticker_stack(self):
        """The Sticker Stack window: seconds its boost would last, and what to click."""
        w, h = self.size()
        x, y = w // 2 - 275, 4 * h // 10
        frame, seconds = self.crop(x, y, 550, 220), None
        end = find(frame, IMAGES["stickerstackdigits/)"], 20, (275, 0, 550, 45))
        if end:
            digits = {}
            for n in range(9, -1, -1):
                for dx, _ in find(frame, IMAGES["stickerstackdigits/%d" % n], 20, (end[0][0], 0, 550, 45)):
                    digits.setdefault(dx, n)
            text = "".join(str(digits[k]) for k in sorted(digits))
            if len(text) == 4 and text[3] == "0":       # such as 15:00
                seconds = 60 * int(text[:2]) + int(text[2:])
        hit = next((p for n in ("stickernormal", "stickernormalalt")
                    for p in find(frame, IMAGES[n], 25, (0, 0, 275, 220))), None)
        return {"seconds": seconds, "tickets": self.part(w // 2 + 105, y - 78),
                "sticker": self.part(x + hit[0] + 26, y + hit[1] - 10) if hit else None}

    def roll_box(self):
        """The window that shows a rolled bee: what to read, and its Yes button."""
        w, h = self.size()
        off = self.offset()
        return {"text": self.box(w // 2 - 320, off + 0.425 * h - 200, 640, 330),
                "yes": self.part(w // 2 + 10, off + 0.4 * h + 230)}

    def board(self):
        """The middles of the Memory Match tiles, or None when no board is open."""
        size = self.size()
        frame = self.crop(size[0] // 2 - 250, size[1] // 2 - 210, 500, 50) if size else None
        wide = bool(find(frame, IMAGES["mmtitlewide"], 8))
        if not wide and not find(frame, IMAGES["mmtitle"], 8):
            return None
        x, y = size[0] // 2 - 200 - 40 * wide, size[1] // 2 - 200
        return [self.part(x + 80 * c, y + 80 * r) for r in range(1, 5) for c in range(1, 5 + wide)]

    def prize(self, at):
        """The name of the prize on an open tile, or "" when it is not one it knows."""
        w, h = self.size()
        frame = self.crop(round(at[0] * w) - 25, round(at[1] * h) - 25, 50, 50)
        for name, needle in IMAGES.items():
            if name.startswith("mm") and name[-1] in "12" and find(frame, needle, 10):
                return PRIZES.get(name[2:-1], name[2:-1].capitalize())
        return ""

    # ---- the world ----
    def health(self):
        """Percent left of every health bar in view."""
        size = self.size()
        return bars(self.crop(0, 0, *size)) if size else []

    def health_places(self, top=0.0, end=1.0):
        """[(percent left, x, y, width)] of every health bar, with places as fractions of the window."""
        size = self.size()
        if not size:
            return []
        first = int(top * size[1])
        part = self.crop(0, first, size[0], int(end * size[1]) - first)
        return [(p, x / size[0], (y + first) / size[1], w / size[0]) for p, x, y, w in bar_places(part)]

    def my_health(self):
        """Your own health as a fraction, or None while its bar is hidden, as it is when full."""
        size = self.size()
        return arena.my_health(self.crop(size[0] - 160, 0, 160, 40)) if size and size[0] > 160 else None

    def growth(self):
        """Percent grown of the planter in view, or None."""
        size = self.size()
        found = bars(self.crop(0, 0, *size), 0x86D570, 0x567848, 2) if size else []
        return max(found) if found else None

    def night(self):
        """True at night, False by day, None when it cannot tell."""
        size = self.size()
        frame = self.crop(0, size[1] // 2, size[0], size[1] // 2) if size else None
        if not frame:
            return None
        if any(find(frame, n, 4) for k, n in IMAGES.items() if k.startswith("day/")):
            return False
        if any(find(frame, Needle.solid(5, 5, c), 4) for c in (0x17481F, 0x11471D)):
            return True
        return None

    def vicious(self):
        """"found" or "dead" from the game's announcement in the chat, or None."""
        size = self.size()
        if not size:
            return None
        w = min(475, int(size[0] / 2.5))
        frame = self.crop(size[0] - 8 - w, self.offset() + 40, w, min(334, int(size[1] / 3.464)))
        return next((k for k in ("dead", "found") for n in ("2", "3")
                     if find(frame, IMAGES["viciousbee/%s/%s" % (k, n)], 5)), None)

    def saturator(self):
        """Middles of the Supreme Saturators in view, as fractions of the window."""
        size = self.size()
        if not size:
            return []
        top = self.offset() + 75
        frame, out = self.crop(0, top, size[0], size[1] - top), []
        for name in ("saturator", "saturatorws"):
            for x, y in find(frame, IMAGES[name], 50):
                x, y = (x + 5.5) / size[0], (y + top + 6.5) / size[1]
                if not any(abs(x - a) < 0.03 and abs(y - b) < 0.05 for a, b in out):
                    out.append((x, y))
        return out

    # ---- for the "What it sees" button ----
    def report(self):
        """[(what, answer)] in plain words. Only looks."""
        size = self.size()
        if not size:
            return [("Roblox", "Not open")]
        bag, buffs, boosted = self.bag(), self.buffs() or {}, self.boosted() or {}
        nectar = {n: v for n, v in (self.nectar() or {}).items() if v}
        rows = [("Window", "%d x %d%s" % (*size, ", too small" if self.small() else "")),
                ("Game's top bar", "Found, %d lower than usual" % self.shift if self.known() and self.shift
                 else "Found" if self.known() else "Not found"),
                ("Backpack", "Not read" if bag is None else "%d%%" % round(bag)),
                ("Buffs", ", ".join("%s x%g" % b if b[1] != 1 else b[0] for b in buffs.items()) or "None seen"),
                ("Walk speed from buffs", "+%g, x%.2f" % self.speed()),
                ("Boosted fields", ", ".join("%s (%s)" % b for b in boosted.items()) or "None seen"),
                ("Nectar", ", ".join("%s %d%%" % n for n in nectar.items()) or "None seen"),
                ("Health bars", ", ".join("%d%%" % v for v in self.health()) or "None seen"),
                ("Time of day", {True: "Night", False: "Day", None: "Not sure"}[self.night()])]
        return rows
