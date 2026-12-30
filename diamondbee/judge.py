"""Decisions made from text and settings: which quest to work on, which roll or amulet to keep.

No screen, no keys. When something cannot be read the answer is always the one that
spends nothing: stop rolling, keep the old amulet.
"""
import re
from collections import Counter

from .log import plain, alike

COLOURS = {"Red": ("Mushroom", "Strawberry", "Rose", "Pepper Patch"),
           "Blue": ("Blue Flower", "Bamboo", "Pine Tree", "Stump"),
           "White": ("Sunflower", "Dandelion", "Spider", "Pineapple Patch", "Pumpkin", "Coconut")}
ALL_FIELDS = [f for fields in COLOURS.values() for f in fields] + ["Clover", "Cactus", "Mountain Top"]


def words(text):
    """'Tabby, Photon' as a list."""
    return [w.strip() for w in str(text).split(",") if w.strip()]


# ---- quests ----
def _open(o):
    return o["done"] is None or o["done"] < 100


def fields_for(objective):
    """Fields that move a pollen objective forward."""
    if objective.get("type") != "POLLEN":
        return []
    target = plain(objective["target"])
    named = [f for f in ALL_FIELDS if plain(f) in target]
    if named:
        # "Blue Flower" also contains the colour Blue: the longest name wins.
        return [max(named, key=len)]
    for colour, fields in COLOURS.items():
        if plain(colour) in target:
            return list(fields)
    return list(ALL_FIELDS) if target in ("", "any", "pollen", "anypollen") else []


def _matches(name, target):
    a, b = plain(name).rstrip("s"), plain(target).rstrip("s")
    return bool(a and b) and (a in b or b in a or alike(name, target) > 0.85)


def next_quest_step(scan, cfg, routes, wait):
    """What to do for the open quests, or None.

    ("hand in", quest) / ("trip", kind, row) / ("gather", field name, quest names).
    wait(kind, row) gives the seconds until that trip can be done again.
    """
    settings = cfg["quests"]
    leave = {plain(w) for w in words(settings["skip"])}
    quests = [q for q in scan["quests"] if plain(q["name"]) not in leave]
    if settings["turn_in"]:
        for q in quests:
            if q["known"] and q["objectives"] and not q["missing"] and q["giver"] in routes \
                    and all(o["done"] is not None and o["done"] >= 100 for o in q["objectives"]):
                return "hand in", q
    todo = [(q["name"], o) for q in quests for o in q["objectives"] if _open(o)]
    for _, o in todo:
        kinds = {"DEFEAT": ("bugs", "bosses"), "USE": ("collect",), "MEMORY": ("collect",)}
        for kind in kinds.get(o.get("type"), ()):
            for row in cfg[kind]:
                fits = row.get("board", "No") != "No" if o["type"] == "MEMORY" \
                    else _matches(row["name"], o["target"])
                # A trip that spends something runs only if you switched it on yourself.
                free = row["enabled"] or not row.get("confirm")
                if fits and free and row["route"] in routes and wait(kind, row) <= 0:
                    return "trip", kind, row
    votes = Counter()
    for name, o in todo:
        for f in fields_for(o):
            votes[f] += 1
    ways = {f["name"]: f for f in cfg["fields"]}
    for field, _ in votes.most_common():
        way = ways.get(field, {}).get("way", "Walk")
        if field + ("" if way == "Walk" else " (%s)" % way) in routes:
            return "gather", field, sorted({n for n, o in todo if field in fields_for(o)})
    return None


# ---- jelly and mutation rolls ----
BEES = """Basic Bomber Brave Bumble Cool Hasty Looker Rad Rascal Stubborn Bubble Bucko Commander Demo
Exhausted Fire Frosty Honey Rage Riley Shocked Baby Carpenter Demon Diamond Lion Music Ninja Shy
Buoyant Fuzzy Precise Spicy Tadpole Vector Bear Cobalt Crimson Digital Festive Gummy Photon Puppy
Tabby Vicious Windy""".split()
GIFTED = ("Ignore", "Stop on any gifted bee", "Only if gifted")
STAT = re.compile(r"([+\-x\u00d7])\s?(\d[\d,.]*)\s?(%?)\s*([A-Za-z][A-Za-z ]{2,40})|"
                  r"([A-Za-z][A-Za-z ]{2,40}?)[:\s]+([+\-x\u00d7])\s?(\d[\d,.]*)\s?(%?)")


def stats(lines):
    """{'pollen': 25.0} from lines such as '+25% Pollen' or 'Capacity: +2,500'."""
    out = {}
    for line in lines:
        for m in STAT.finditer(line):
            sign, number, name = (m.group(1), m.group(2), m.group(4)) if m.group(1) \
                else (m.group(6), m.group(7), m.group(5))
            try:
                value = float(number.replace(",", ""))
            except ValueError:
                continue
            out[plain(name)] = -value if sign == "-" else value
    return out


def roll(lines, cfg):
    """'keep' (what you wanted), 'again', or 'unread'."""
    text = plain(" ".join(lines))
    want = words(cfg["want"])
    if cfg["kind"] == "Mutation":
        found = stats(lines)
        if not found:
            return "unread"
        return "keep" if any(plain(w) in name for w in want for name in found) else "again"
    bees = [b for b in BEES if plain(b) + "bee" in text]
    if not bees:
        return "unread"
    gifted = "gifted" in text
    if gifted and cfg["gifted"] == GIFTED[1]:
        return "keep"
    wanted = any(plain(w).replace("bee", "") == plain(b) for w in want for b in bees)
    return "keep" if wanted and (gifted or cfg["gifted"] != GIFTED[2]) else "again"


# ---- amulets ----
def weights(text):
    """'Pollen 3, Capacity' as {'pollen': 3.0, 'capacity': 1.0}."""
    out = {}
    for w in words(text):
        m = re.fullmatch(r"(.*?)\s*(\d+(?:\.\d+)?)?", w)
        if plain(m.group(1)):
            out[plain(m.group(1))] = float(m.group(2) or 1)
    return out


def better(old, new, want):
    """True only when the new amulet is clearly better on the stats you named."""
    a, b, total = stats(old), stats(new), 0.0
    if not a or not b:
        return False
    for name, weight in weights(want).items():
        x, y = (sum(v for k, v in side.items() if name in k) for side in (a, b))
        if max(abs(x), abs(y)) > 0:
            total += weight * (y - x) / max(abs(x), abs(y))
    return total > 0.05


# ---- Robo Bear Challenge ----
def choose(lines, prefer):
    """The first of your preferences that is on screen, as the (text, x, y) to click."""
    for w in words(prefer):
        for line in lines:
            if plain(w) and plain(w) in plain(line[0]):
                return line
    return None


def field_in(lines):
    text = plain(" ".join(l[0] for l in lines))
    named = [f for f in ALL_FIELDS if plain(f) in text]
    return max(named, key=len) if named else ""


def bee(lines):
    """What a bee's window says, as {what: value}. Empty when it is not one."""
    out, text = {}, " \n ".join(lines)
    for name, pattern in (("Level", r"(?i)\b(?:level|lvl)\W*(\d{1,2})\b"),
                          ("Bond", r"(?i)\bbond\W*([\d,.]+\s*[a-z]?(?:\s*/\s*[\d,.]+\s*[a-z]?)?)"),
                          ("Energy", r"(?i)\benergy\W*([\d,.]+(?:\s*/\s*[\d,.]+)?)"),
                          ("Attack", r"(?i)\battack\W*([\d,.]+)"),
                          ("Mutation", r"(?i)mutat\w*\W*([^\n]{3,50})")):
        m = re.search(pattern, text)
        if m:
            out[name] = " ".join(m[1].split())
    kind = re.search(r"(?i)\b((?:gifted\s+)?[a-z]+\s+bee)\b(?!\s*swarm)", text)
    worn = [" ".join(w.split()) for w in lines if re.search(r"(?i)beequip", w)]
    if out and kind:
        out = {"Bee": kind[1].title(), **out}
    if worn:
        out["Beequips"] = "; ".join(worn)[:120]
    return out if "Level" in out or "Bond" in out else {}
