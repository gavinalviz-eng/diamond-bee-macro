"""The main tokens, the order they start in, and matching a model's labels to them.

Names: bsswiki.org's Ability Tokens page and the token list of HoneyLoop, December 2026.
The starting order is my own judgement, not measured. The user drags it into theirs.
"""
import functools
import re

DUPED = "Duped token"

# The tokens bees make, most important first.
ABILITIES = """Smile, Token Link, Glitch, Field Corruption, Map Corruption, Mind Hack, Target Practice, Inspire, Baby Love, Focus,
Melody, Beamstorm, Inferno, Flame Fuel, Surprise Party, Inflate Balloons, Pollen Haze, Fuzz Bombs, Triangulate,
Mark Surge, Scratch, Tabby Love, Summon Frog, Blue Pulse, Red Pulse, Blue Bomb Sync, Red Bomb Sync, Festive Blessing,
Beesmas Cheer, Snowglobe Shake, Festive Mark, Festive Gift, Pollen Mark+, Honey Mark+, Pollen Mark, Honey Mark, Haste,
Rage, Blue Boost, Red Boost, White Boost, Tornado, Rain Cloud, Gumdrop Barrage, Glob, Buzz Bomb+, Blue Bomb+,
Red Bomb+, Buzz Bomb, Blue Bomb, Red Bomb, Bear Morph, Puppy Love, Fetch, Reindeer Fetch, Impale, Honey Gift+,
Honey Gift""".replace("\n", " ").split(", ")

# Things in a field that are not tokens. On offer behind the + button.
OTHERS = ["Falling coconut", "Bloom", "Petal", "Flame", "X-Flame", "Precise mark", "Time mark", "Automate mark",
          "Star Saw"]

STAND = {DUPED: 1.5, "Last precision target": 0.6, "Precision target": 0.6, "Falling coconut": 2.0, "Bloom": 1.0,
         "X-Flame": 0.5, "Precise mark": 0.6}       # seconds; a duped token takes one, and a little to spare

# The 15 each hive starts with, most important first. The rest are behind the + button.
MAIN = {
    "Blue": [DUPED, "Smile", "Token Link", "Glitch", "Inflate Balloons", "Inspire", "Baby Love", "Blue Boost", "Focus",
             "Melody", "Haste", "Blue Pulse", "Blue Bomb Sync", "Summon Frog", "Blue Bomb+"],
    "Red": [DUPED, "Last precision target", "Smile", "Precision target", "Token Link", "Target Practice", "Inferno",
            "Flame Fuel", "Inspire", "Baby Love", "Red Boost", "Focus", "Melody", "Haste", "Rage"],
    "Mixed": [DUPED, "Smile", "Token Link", "Glitch", "Precision target", "Inspire", "Baby Love", "Focus", "Melody", "Haste",
              "Rage", "Blue Boost", "Red Boost", "White Boost", "Tabby Love"]}
# What everybody started with before each colour had its own list.
BEFORE = [DUPED, "Last precision target", "Smile", "Precision target", "Token Link", "Glitch", "Inspire", "Baby Love",
          "Focus", "Melody", "Haste", "Rage", "Blue Boost", "Red Boost", "White Boost"]
EVERY = [DUPED, "Last precision target", "Smile", "Precision target"] + OTHERS + ABILITIES[1:]


def duped(hive):
    """The main tokens that a bee makes, so a duped one exists."""
    return [n for n in MAIN[hive] if n in ABILITIES]


def order(hive):
    """Every token on offer: this colour's 15 first."""
    return MAIN[hive] + [n for n in EVERY if n not in MAIN[hive]]


ALIAS = {"smiley": "smile", "inflateballoon": "inflateballoons", "dupe": "duped", "duplicate": "duped",
         "duplicated": "duped", "gumdrop": "gumdrops", "planterofplenty": "theplanterofplenty"}


@functools.lru_cache(maxsize=2000)
def key(name):
    """One spelling for "Token Link", "token_link" and "TokenLink". A duped one starts with "duped:"."""
    plain = re.sub(r"[^a-z0-9+]", "", re.sub(r"[ _]plus\b", "+", name.lower()))
    plain = re.sub(r"(?<=.)tokens?$", "", plain)
    plain = ALIAS.get(plain, plain)
    if plain == "duped":
        return plain
    word = r"(?:duplicated|duped|dupe)"
    found = re.match(r"%s(.+)$|(.+?)%s$" % (word, word), plain)
    if found:
        rest = found[1] or found[2]
        return "duped:" + ALIAS.get(rest, rest)
    return plain


def values(name):
    return {"name": name, "dwell": STAND.get(name, 0.0)}


def place(rows, name, hive):
    """Where a token belongs in a list: right after the nearest one that ranks above it."""
    at = {key(r["name"]): i for i, r in reversed(list(enumerate(rows)))}
    names = order(hive)
    for above in reversed(names[:names.index(name)]):
        if key(above) in at:
            return at[key(above)] + 1
    return 0


def fill(rows, new, hive):
    """Put every main token that is missing where it belongs. The order that is there stays."""
    have = {key(r["name"]) for r in rows}
    for name in MAIN[hive]:
        if key(name) not in have:
            rows.insert(place(rows, name, hive), new(**values(name)))
    return rows


def trim(rows, main, drop=None):
    """Only the main tokens, and any row that was changed by hand. With `drop`, only those names may go."""
    keep = {key(n) for n in main}
    may = None if drop is None else {key(n) for n in drop}
    return [r for r in rows if key(r["name"]) in keep or may is not None and key(r["name"]) not in may
            or not r["enabled"] or r.get("alert") or "dwell" in r and r["dwell"] != STAND.get(r["name"], 0.0)]


def ranked(rows, duped):
    """The rows with their importance, 10 for the top one and 1 less for each place down.

    The duped tokens stand in the place of the "Duped token" row, in their own order.
    """
    flat = []
    for r in rows:
        kind = key(r["name"])
        if kind == "duped":
            flat += [dict(r, name="Duped " + d["name"], base=d["name"], key="duped:" + key(d["name"]),
                          enabled=r["enabled"] and d["enabled"]) for d in duped]
        flat.append(dict(r, base=r["name"], key=kind))
    return [dict(r, priority=10 - i) for i, r in enumerate(flat)]


def rules(cfg):
    """{key: row} of all tokens on the lists. A row that is not wanted has the value None."""
    out = {}
    for r in ranked(cfg["tokens"], cfg["duped"]):
        out.setdefault(r["key"], r if r["enabled"] else None)
    return out


def rule_for(label, table):
    """The row for a model's label. Labels on no list come last, and None means ignore it."""
    kind = key(label)
    if kind in table:
        return table[kind]
    if kind.startswith("duped:") and "duped" in table:
        return table["duped"]
    return {"name": label, "base": label, "priority": 10 - len(table), "dwell": 0.0}
