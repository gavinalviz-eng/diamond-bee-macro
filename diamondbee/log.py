"""Turns text read from the Quest and Inventory tabs into quests and items.

No screen and no keys here. Known quests come from quests.json. Anything that is
not recognised is kept as it was read, so nothing disappears silently.
"""
import json
import os
import re
from collections import Counter
from difflib import SequenceMatcher, get_close_matches

ITEMS = """Royal Jelly|Star Jelly|Ticket|Treat|Star Treat|Atomic Treat|Sunflower Seed|Strawberry
Pineapple|Blueberry|Bitterberry|Neonberry|Moon Charm|Gingerbread Bear|Gumdrops|Coconut|Stinger
Micro-Converter|Honeysuckle|Whirligig|Field Dice|Smooth Dice|Loaded Dice|Jelly Beans
Red Extract|Blue Extract|Glitter|Glue|Oil|Enzymes|Tropical Drink|Purple Potion|Super Smoothie
Marshmallow Bee|Magic Bean|Festive Bean|Cloud Vial|Night Bell|Box-O-Frogs|Ant Pass|Robo Pass
Broken Drive|7-Pronged Cog|Red Drive|Blue Drive|White Drive|Glitched Drive|Soft Wax|Hard Wax
Caustic Wax|Swirled Wax|Turpentine|Snowflake|Honey Wreath|Present|Basic Egg|Silver Egg|Gold Egg
Diamond Egg|Mythic Egg|Star Egg|Gifted Silver Egg|Gifted Gold Egg|Gifted Diamond Egg
Gifted Mythic Egg|Comforting Vial|Motivating Vial|Satisfying Vial|Refreshing Vial
Invigorating Vial|Paper Planter|Ticket Planter|Sticker Planter|Festive Planter|Plastic Planter
Candy Planter|Red Clay Planter|Blue Clay Planter|Tacky Planter|Pesticide Planter
Heat-Treated Planter|Hydroponic Planter|Petal Planter|Planter Of Plenty""".replace("\n", "|").split("|")

HEADINGS = {"quests", "questlog", "inventory", "items", "search", "eggs", "badges", "settings"}
VERBS = ("collect defeat use feed get catch pop hatch plant grow harvest convert make find visit "
         "talk complete craft buy donate give deliver discover spend earn reach raise play match "
         "burst destroy take read trade have obtain let put gather").split()
_NUMBER = r"\d[\d,.]*\s?[kmbtq]{0,2}"


def plain(text):
    return re.sub(r"[^a-z0-9]", "", text.lower())


def alike(a, b):
    return SequenceMatcher(None, plain(a), plain(b), autojunk=False).ratio()


def _amount(text):
    """'1,250' or '1.2M' as a number. OCR's letter O and l are read as digits."""
    text = text.strip().replace(",", "").replace(" ", "")
    m = re.fullmatch(r"([\dOoIl|.]+?)\.?([kmbtq]?)[a-z]?", text, re.I)
    if not m:
        return None
    digits = re.sub(r"[Oo]", "0", re.sub(r"[Il|]", "1", m.group(1)))
    if not m.group(2):
        digits = re.sub(r"\.(?=\d{3}(\D|$))", "", digits)     # a comma read as a full stop
    try:
        return float(digits) * 1000 ** " kmbtq".index(m.group(2).lower() or " ")
    except ValueError:
        return None


def progress(text):
    """Percent done if this text shows any, otherwise None."""
    m = re.search(r"(\d{1,3}(?:\.\d+)?)\s?%", text)
    if m and float(m.group(1)) <= 100:
        return float(m.group(1))
    m = re.search(r"(%s)\s?/\s?(%s)" % (_NUMBER, _NUMBER), text, re.I)
    if m:
        done, goal = _amount(m.group(1)), _amount(m.group(2))
        if done is not None and goal:
            return round(min(100.0, 100 * done / goal), 1)
    return 100.0 if re.search(r"\bcompleted?\b\s*!?\s*$", text, re.I) else None


# ---- joining what was seen on each scroll ----
class Scroll:
    """One long list, put together from overlapping views of it."""

    def __init__(self, height):
        self.height, self.rows, self.last = height, [], []
        self.at, self.gaps, self.cut = 0.0, 0, []

    def _moved(self, view):
        """How far the list moved since the last view, or None if nothing matches."""
        votes = []
        here, there = (Counter(plain(n.text) for n in v) for v in (view, self.last))
        for new in view:
            for old in self.last:
                if plain(new.text) and alike(new.text, old.text) >= 0.8:
                    # A line that repeats down the list says little about how far it moved.
                    same = max(1, here[plain(new.text)]) * max(1, there[plain(old.text)])
                    votes.append((old.y - new.y, len(new.text) / same ** 2, new.h))
        if not votes:
            return None

        def support(vote):
            near = [v for v in votes if abs(v[0] - vote[0]) < 0.5 * max(vote[2], 1)]
            return sum(v[1] for v in near), -abs(vote[0])
        best = max(votes, key=support)
        near = sorted(v[0] for v in votes if abs(v[0] - best[0]) < 0.5 * max(best[2], 1))
        return near[len(near) // 2]

    def add(self, view):
        """Take in a view. Returns how many pixels the list had moved."""
        if not self.last:
            moved = 0.0
        else:
            moved = self._moved(view)
            if moved is None:
                if not view:
                    return 0.0
                moved = self.height         # nothing in common: do not pretend they join
                self.gaps += 1
        first = not self.rows
        self.at += moved
        self.last, self.cut = view, []
        for line in view:
            whole = (line.y > 2 or first) and line.y + line.h < self.height - 2
            (self._keep if whole else self.cut.append)(line)
        return moved

    def _keep(self, line):
        y = line.y + self.at
        for row in self.rows:
            if abs(row["y"] + row["h"] / 2 - y - line.h / 2) < 0.5 * min(line.h, row["h"]) \
                    and line.x < row["x"] + row["w"] and row["x"] < line.x + line.w:
                row["seen"][line.text] += 1
                return
        self.rows.append({"y": y, "x": line.x, "w": line.w, "h": line.h,
                          "seen": Counter([line.text])})

    def lines(self):
        """Every line as (text, x, y, height), in reading order."""
        for line in self.cut:
            self._keep(line)                # the very end of the list may touch the edge
        self.cut = []
        out, left = [], sorted(self.rows, key=lambda r: r["y"] + r["h"] / 2)
        while left:
            middle = left[0]["y"] + left[0]["h"] / 2
            level = [r for r in left if r["y"] + r["h"] / 2 - middle < 0.5 * left[0]["h"]]
            left = left[len(level):]
            out += [(r["seen"].most_common(1)[0][0], r["x"], r["y"], r["h"])
                    for r in sorted(level, key=lambda r: r["x"])]
        return out


# ---- quests ----
def _load():
    with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "quests.json"),
              encoding="utf-8") as fh:
        rows = json.load(fh)
    known = {}
    for q in rows:
        for name in {q["name"], q["name"].split(": ", 1)[-1]}:
            if len(plain(name)) >= 4:
                known.setdefault(plain(name), []).append(q)
    return known


_known = None


def find_quest(text):
    """Everything on file under this name. Copes with a few misread letters."""
    global _known
    if _known is None:
        _known = _load()
    key = plain(text)
    if key in _known:
        return _known[key]
    near = get_close_matches(key, _known, 1, 0.87) if len(key) >= 6 else []
    return _known[near[0]] if near else []


def _is_title(text):
    words = re.findall(r"[A-Za-z']+", text)
    return bool(words) and len(words) <= 8 and plain(text) not in HEADINGS \
        and len(plain(text)) >= 4 and not re.search(r"\d|%|\.\s*$", text) \
        and words[0].lower() not in VERBS \
        and all(w[0].isupper() or len(w) <= 3 for w in words)


def _fit(quest, read):
    """Pair what was read with the objectives on file. Returns (score, pairs)."""
    options = []
    for i, r in enumerate(read):
        words = plain(r["text"])
        for j, o in enumerate(quest["objectives"]):
            score = 0.4 if i == j else 0.0
            digits = re.sub(r"\D", "", str(o["amount"]))
            score += 1.0 if len(digits) > 1 and digits in words else 0.0
            target = [plain(w) for w in o["target"].split() if len(plain(w)) > 2]
            if target:
                score += 2.0 * sum(w.rstrip("s") in words for w in target) / len(target)
            options.append((score, i, j))
    pairs, total = {}, 0.0
    for score, i, j in sorted(options, reverse=True):
        if score >= 1.0 and i not in pairs and j not in pairs.values():
            pairs[i] = j
            total += score
    return total - 0.1 * abs(len(quest["objectives"]) - len(read)), pairs


def quests(lines):
    """(quests, lines that belong to none). Works on what Scroll.lines() returns."""
    out, stray, words = [], [], []

    def objective(done=None):
        text = " ".join(words).strip()
        words.clear()
        if text and out:
            out[-1]["objectives"].append({"text": text, "done": done})

    for text, *_ in lines:
        done = progress(text)
        entries = find_quest(text) if not re.search(r"%", text) else []
        if entries or (not words and done is None and _is_title(text)):
            objective()
            name = entries[0]["name"] if entries else text
            out.append({"name": name, "giver": "", "known": bool(entries),
                        "entries": entries, "objectives": [], "missing": 0})
        elif not out:
            if plain(text) not in HEADINGS:
                stray.append(text)
        else:
            words.append(text)
            if done is not None:
                objective(done)
    objective()

    kept = []
    for q in out:
        entries = q.pop("entries")
        if not entries:
            if any(o["done"] is not None for o in q["objectives"]):
                kept.append(q)
            else:                           # a heading or a wrapped line, not a quest
                stray += [q["name"]] + [o["text"] for o in q["objectives"]]
            continue
        (_, pairs), entry = max(((_fit(e, q["objectives"]), e) for e in entries),
                                key=lambda p: p[0][0])
        q["giver"] = entry["giver"]
        for i, o in enumerate(q["objectives"]):
            if i in pairs:
                o.update({k: entry["objectives"][pairs[i]][k] for k in ("type", "target", "amount")})
        q["missing"] = max(0, len(entry["objectives"]) - len(q["objectives"]))
        kept.append(q)
    return kept, stray


# ---- items ----
_item_keys = {plain(name): name for name in ITEMS}
_COUNT = r"[xX×]\s?([\dOoIl][\dOoIl,.]*[kKmMbB]?)"


def find_item(text):
    key = plain(text)
    for form in (key, key[:-1] if key.endswith("s") else key,
                 key[:-3] + "y" if key.endswith("ies") else key):
        if form in _item_keys:
            return _item_keys[form]
    near = get_close_matches(key, _item_keys, 1, 0.88) if len(key) >= 5 else []
    return _item_keys[near[0]] if near else ""


def _split(text):
    """('Royal Jelly', 12.0) from 'x12 Royal Jelly', either way round."""
    for pattern in (r"^%s\b\s*(.*)$" % _COUNT, r"^(.*?)\s*\b%s$" % _COUNT):
        m = re.match(pattern, text.strip())
        if m:
            first = pattern.startswith("^[")
            count, rest = (m.group(1), m.group(2)) if first else (m.group(2), m.group(1))
            amount = _amount(count)
            if amount is not None:
                return rest.strip(), int(amount)
    if re.fullmatch(r"[\d,]+", text.strip()):
        return "", int(text.replace(",", "") or 0)
    return text.strip(), None


def items(lines):
    """(items, lines that belong to none). A count that could not be read is None."""
    out, stray = [], []
    rows = [(text, y, h, *_split(text)) for text, _, y, h in lines]
    counts = [(y + h / 2, h, count) for _, y, h, rest, count in rows if not rest and count is not None]

    def counted(y, h):
        """True if a count of its own sits in the row that starts here."""
        return any(y - ch / 2 <= middle < y + 3 * h for middle, ch, _ in counts)

    for text, y, h, rest, count in rows:
        if not rest:
            continue
        name = find_item(rest)
        if name and not any(i["name"] == name for i in out):
            out.append({"name": name, "count": count, "known": True, "about": "",
                        "y": y, "h": h})
        elif not name and _is_title(rest) and (count is not None or counted(y, h)):
            out.append({"name": rest, "count": count, "known": False, "about": "",
                        "y": y, "h": h})
        elif out:
            out[-1]["about"] = (out[-1]["about"] + " " + text).strip()
        elif plain(text) not in HEADINGS:
            stray.append(text)
    # A count drawn over the icon is its own line. It belongs to the row it is in, which
    # is the last name that starts above it.
    for middle, h, count in counts:
        above = [i for i in out if i["y"] - h / 2 <= middle < i["y"] + 5 * h]
        if above and above[-1]["count"] is None:
            above[-1]["count"] = count
        else:
            stray.append("x%d" % count)
    for i in out:
        del i["y"], i["h"]
    return out, stray


# ---- saving ----
def blank():
    return {"at": 0, "quests": [], "items": [], "stray": [], "notes": []}


def clean(raw):
    """A damaged file becomes an empty scan. Scan again to fill it."""
    out = blank()
    if not isinstance(raw, dict):
        return out
    if isinstance(raw.get("at"), (int, float)):
        out["at"] = raw["at"]
    for key in ("stray", "notes"):
        if isinstance(raw.get(key), list):
            out[key] = [str(t) for t in raw[key]]
    try:
        out["quests"] = [{"name": str(q["name"]), "giver": str(q["giver"]),
                          "known": bool(q["known"]), "missing": int(q["missing"]),
                          "objectives": [dict(o, text=str(o["text"]), done=o["done"])
                                         for o in q["objectives"]]} for q in raw["quests"]]
        out["items"] = [{"name": str(i["name"]), "count": i["count"], "known": bool(i["known"]),
                         "about": str(i["about"])} for i in raw["items"]]
    except (KeyError, TypeError, ValueError):
        return blank()
    return out
