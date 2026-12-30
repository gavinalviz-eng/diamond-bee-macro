"""Which planter to put where, to reach the nectar goals. No screen, no keys.

Facts are from the Bee Swarm Simulator Wiki, read December 2026. The game does not
say how much nectar a harvest gives, so this assumes one hour of growth gives one
hour of nectar, times the planter's bonus. The nectar icons correct it
when it differs from the game.
"""
import json
import os
from collections import namedtuple


FULL = 24.0         # hours of nectar that count as 100%
WAX_EVERY = 30 * 24 * 3600
SHORTEST = 1.0      # hours: the least the automatic mode lets a planter grow
CYCLES = 3          # the game allows three planters at a time

NECTARS = {
    "Comforting": ("Dandelion", "Bamboo", "Pine Tree"),
    "Motivating": ("Mushroom", "Spider", "Stump", "Rose"),
    "Satisfying": ("Sunflower", "Pineapple Patch", "Pumpkin"),
    "Refreshing": ("Blue Flower", "Strawberry", "Coconut"),
    "Invigorating": ("Clover", "Cactus", "Mountain Top", "Pepper Patch")}
NECTAR_OF = {f: n for n, fields in NECTARS.items() for f in fields}

# hours to grow, single use, nectar bonus for all, bonus by nectar
Planter = namedtuple("Planter", "hours once every by")
PLANTERS = {
    "Paper": Planter(1, True, 0.75, {}),
    "Ticket": Planter(2, True, 2.0, {}),
    "Sticker": Planter(3, True, 2.0, {}),
    "Festive": Planter(4, True, 3.0, {}),
    "Plastic": Planter(2, False, 1.0, {}),
    "Candy": Planter(4, False, 1.0, {"Motivating": 1.2}),
    "Red Clay": Planter(6, False, 1.0, {"Invigorating": 1.2, "Satisfying": 1.2}),
    "Blue Clay": Planter(6, False, 1.0, {"Refreshing": 1.2, "Comforting": 1.2}),
    "Tacky": Planter(8, False, 1.0, {"Satisfying": 1.25, "Comforting": 1.25}),
    "Pesticide": Planter(10, False, 1.0, {"Satisfying": 1.3, "Motivating": 1.3}),
    "Heat-Treated": Planter(12, False, 1.0, {"Invigorating": 1.4, "Motivating": 1.4}),
    "Hydroponic": Planter(12, False, 1.0, {"Refreshing": 1.4, "Comforting": 1.4}),
    "Petal": Planter(14, False, 1.0, {"Comforting": 1.5, "Satisfying": 1.5}),
    "Planter Of Plenty": Planter(16, False, 1.5, {})}

# How many times faster each one grows in each field, where that is not once.
with open(os.path.join(os.path.dirname(__file__), "natro", "planters.json"), encoding="utf-8") as _fh:
    SPEED = json.load(_fh)

# Fully grown here, each pair gives a wax once a month.
WAX = {("Plastic", "Rose"): "Caustic", ("Candy", "Mountain Top"): "Caustic",
       ("Blue Clay", "Clover"): "Caustic", ("Red Clay", "Clover"): "Caustic",
       ("Tacky", "Bamboo"): "Caustic", ("Heat-Treated", "Coconut"): "Caustic",
       ("Hydroponic", "Coconut"): "Caustic", ("Petal", "Dandelion"): "Caustic",
       ("Plastic", "Coconut"): "Swirled", ("Candy", "Cactus"): "Swirled",
       ("Blue Clay", "Spider"): "Swirled", ("Red Clay", "Sunflower"): "Swirled",
       ("Tacky", "Pumpkin"): "Swirled", ("Pesticide", "Strawberry"): "Swirled",
       ("Heat-Treated", "Blue Flower"): "Swirled", ("Hydroponic", "Mushroom"): "Swirled",
       ("Petal", "Strawberry"): "Swirled"}

MODES = ("Automatic", "Fully grown", "Between")
SLOTS = ("1", "2", "3", "4", "5", "6", "7")
_NUMBERS = {"min_hours": (0.5, 24.0), "max_hours": (0.5, 24.0), "loot": (0.0, 120.0)}
_COUNTS = {"build": (1, 3), "maintain": (0, 2)}


# ---- what the user chooses ----
def blank_plan():
    return {"auto": False, "mode": "Fully grown", "min_hours": 2.0, "max_hours": 8.0,
            "manual": False, "tracks": [[] for _ in range(CYCLES)], "build": 3, "maintain": 0, "interrupt": False, "wax": False, "fastest": True, "loot": 12.0,
            "goals": [["Comforting", 60], ["Motivating", 60], ["Satisfying", 60],
                      ["Refreshing", 60], ["Invigorating", 0]],
            "owned": {}, "fields_off": []}


def _fields(raw):
    return [f for f in NECTAR_OF if isinstance(raw, list) and f in raw]


def _track(raw):
    """One row of the timeline: planters one after another, repeating."""
    out = []
    for t in raw[:24] if isinstance(raw, list) else ():
        try:
            if t["planter"] in PLANTERS and t["field"] in NECTAR_OF and 0.25 <= float(t["hours"]) <= 24:
                out.append({"planter": t["planter"], "field": t["field"], "hours": float(t["hours"])})
        except (KeyError, TypeError, ValueError):
            pass
    return out


def clean_plan(raw):
    """Anything missing or wrong falls back to the default."""
    out = blank_plan()
    if not isinstance(raw, dict):
        return out
    if isinstance(raw.get("tracks"), list) and len(raw["tracks"]) == CYCLES:
        out["tracks"] = [_track(t) for t in raw["tracks"]]
    for key in ("auto", "interrupt", "wax", "manual", "fastest"):
        if isinstance(raw.get(key), bool):
            out[key] = raw[key]
    if raw.get("mode") in MODES:
        out["mode"] = raw["mode"]
    for spec, kind in ((_NUMBERS, float), (_COUNTS, int)):
        for key, (lo, hi) in spec.items():
            value = raw.get(key)
            if isinstance(value, (int, float)) and not isinstance(value, bool) \
                    and lo <= value <= hi and value == kind(value):
                out[key] = kind(value)
    out["maintain"] = min(out["maintain"], 3 - out["build"])
    goals = raw.get("goals")
    if isinstance(goals, list):
        try:
            found = [[str(n), int(p)] for n, p in goals]
        except (TypeError, ValueError):
            found = []
        if sorted(n for n, _ in found) == sorted(NECTARS) and all(0 <= p <= 100 for _, p in found):
            out["goals"] = found
    if isinstance(raw.get("owned"), dict):
        for name in PLANTERS:
            row = raw["owned"].get(name)
            if isinstance(row, dict):
                out["owned"][name] = {"slot": row.get("slot") if row.get("slot") in SLOTS else "7",
                                      "fields_off": _fields(row.get("fields_off"))}
    out["fields_off"] = _fields(raw.get("fields_off"))
    return out


# ---- what is happening in the game ----
def blank_state():
    return {"cycles": [None] * CYCLES, "nectar": {}, "worn": {}, "wax": {}, "next": [0] * CYCLES}


def clean_state(raw):
    out = blank_state()
    if not isinstance(raw, dict):
        return out
    for i, c in enumerate((raw.get("cycles") or [])[:CYCLES]):
        try:
            if c and c["planter"] in PLANTERS and c["field"] in NECTAR_OF:
                out["cycles"][i] = {"planter": c["planter"], "field": c["field"],
                                    "grown": float(c["grown"]), "hours": float(c["hours"])}
                if isinstance(c.get("route"), str):     # how the spot was reached
                    out["cycles"][i]["route"] = c["route"][:80]
        except (KeyError, TypeError, ValueError):
            pass
    for key, known in (("nectar", NECTARS), ("worn", NECTAR_OF)):
        for name, pair in (raw.get(key) or {}).items():
            try:
                if name in known:
                    out[key][name] = [float(pair[0]), float(pair[1])]
            except (TypeError, ValueError, IndexError):
                pass
    turns = raw.get("next")
    if isinstance(turns, list) and len(turns) == CYCLES and all(isinstance(n, int) for n in turns):
        out["next"] = turns
    for name, when in (raw.get("wax") or {}).items():
        if isinstance(when, (int, float)):
            out["wax"][str(name)] = float(when)
    return out


def _left(table, name, now):
    """Hours remaining of something that runs down in real time."""
    hours, at = table.get(name, (0.0, now))
    return max(0.0, hours - max(0.0, now - at) / 3600)


def level(state, nectar, now):
    return 100 * _left(state["nectar"], nectar, now) / FULL


def set_level(state, nectar, percent, now):
    state["nectar"][nectar] = [min(100.0, max(0.0, percent)) * FULL / 100, now]


def bonus(planter, nectar):
    p = PLANTERS[planter]
    return p.every * p.by.get(nectar, 1.0)


def full_hours(planter, field):
    return PLANTERS[planter].hours / SPEED[planter].get(field, 1.0)


def fastest(planter, fields=NECTAR_OF, state=None, now=0):
    """The fields it grows quickest in. A field that was harvested lately slows growth."""
    def pace(field):
        worn = _left(state["worn"], field, now) if state else 0.0
        return SPEED[planter].get(field, 1.0) / (1 + worn / FULL)
    best = max(map(pace, fields), default=0)
    return [f for f in fields if pace(f) >= best - 1e-9]


def gain(cycle, hours=None):
    """Percent of nectar a cycle gives after `hours`, or by its harvest."""
    nectar = NECTAR_OF[cycle["field"]]
    share = (cycle["hours"] if hours is None else hours) / full_hours(cycle["planter"], cycle["field"])
    return 100 * min(1.0, share) * PLANTERS[cycle["planter"]].hours \
        * bonus(cycle["planter"], nectar) / FULL


def coming(state, nectar):
    return sum(gain(c) for c in state["cycles"] if c and NECTAR_OF[c["field"]] == nectar)


# ---- deciding ----
def pairs(plan, routes):
    """Every (planter, field) that is allowed and has a recorded route."""
    return [(p, f) for p, row in plan["owned"].items() for f in NECTAR_OF
            if f in routes and f not in plan["fields_off"] and f not in row["fields_off"]]


def problems(plan, routes):
    if not plan["auto"]:
        return []
    out = []
    if plan["manual"]:
        used = [t for track in plan["tracks"] for t in track]
        if not used:
            out.append("Add at least one planter to the timeline.")
        out += ["Tick %s under My planters: the timeline uses it." % p
                for p in dict.fromkeys(t["planter"] for t in used) if p not in plan["owned"]]
        out += ['Record a route called "%s".' % f
                for f in dict.fromkeys(t["field"] for t in used) if f not in routes]
        return out
    if not plan["owned"]:
        out.append("Tick at least one planter you own under Planters.")
    if not any(p for _, p in plan["goals"]):
        out.append("Set at least one nectar goal above 0%.")
    if plan["mode"] == "Between" and plan["min_hours"] > plan["max_hours"]:
        out.append("The shortest planter time is longer than the longest.")
    if plan["owned"]:
        reach = {NECTAR_OF[f] for _, f in pairs(plan, routes)}
        for nectar, target in plan["goals"]:
            if target and nectar not in reach:
                out.append("%s nectar needs a recorded route to an allowed field: %s."
                           % (nectar, ", ".join(NECTARS[nectar])))
    return out


def focus(plan, state, now):
    """Nectars worth a cycle, best first: those under target, then the lowest above it."""
    rows = [(n, t, level(state, n, now) + coming(state, n)) for n, t in plan["goals"] if t]
    under = [(n, t, have) for n, t, have in rows if have < t][:plan["build"]]
    over = sorted((r for r in rows if r[2] >= r[1]), key=lambda r: r[2])[:plan["maintain"]]
    return under + over


def choose(plan, state, routes, now):
    """The next thing to plant as a cycle, or None."""
    down = [c for c in state["cycles"] if c]
    used, busy = {c["planter"] for c in down}, {c["field"] for c in down}
    free = [(p, f) for p, f in pairs(plan, routes) if p not in used and f not in busy]

    if plan["wax"]:
        for p, f in free:
            if (p, f) in WAX and now - state["wax"].get(p + "/" + f, 0) >= WAX_EVERY:
                return {"planter": p, "field": f, "grown": 0.0, "hours": full_hours(p, f)}

    wanted = focus(plan, state, now)
    if plan["fastest"] and wanted:
        # Every planter goes where it grows quickest. The goals choose between those.
        names = [n for n, _, _ in wanted]
        spots = {}
        for p, f in free:
            spots.setdefault(p, []).append(f)
        free = [(p, f) for p, fields in spots.items() for f in fastest(p, fields, state, now)]
        # Nothing fits a goal: grow one anyway, but never spend a single-use planter on it.
        if not any(NECTAR_OF[f] in names for _, f in free):
            wanted = [(NECTAR_OF[f], 0, 0) for p, f in free if not PLANTERS[p].once]
            free = [(p, f) for p, f in free if not PLANTERS[p].once]

    for nectar, target, have in wanted:
        fit = [(p, f) for p, f in free if NECTAR_OF[f] == nectar]
        if not fit:
            continue

        def rate(pair):
            # Nectar per hour, less for a field that was harvested recently.
            p, f = pair
            speed = PLANTERS[p].hours / full_hours(p, f)
            return bonus(p, nectar) * speed / (1 + _left(state["worn"], f, now) / FULL)
        p, f = max(fit, key=rate)
        full = full_hours(p, f)
        hours = full
        if plan["mode"] == "Between":
            hours = min(full, plan["max_hours"])
        elif plan["mode"] == "Automatic" and target > have:
            per_hour = gain({"planter": p, "field": f, "hours": full}) / full
            hours = min(full, max(SHORTEST, (target - have) / per_hour))
        return {"planter": p, "field": f, "grown": 0.0, "hours": hours}
    return None


def turn(plan, state):
    """The timeline's next planter, as (cycle number, cycle), or None."""
    down = [c for c in state["cycles"] if c]
    used, busy = {c["planter"] for c in down}, {c["field"] for c in down}
    for i, track in enumerate(plan["tracks"]):
        if state["cycles"][i] is None and track:
            t = track[state["next"][i] % len(track)]
            # A clash waits for its turn: the other cycle frees it soon.
            if t["planter"] not in used and t["field"] not in busy:
                return i, {"planter": t["planter"], "field": t["field"], "grown": 0.0,
                           "hours": min(t["hours"], full_hours(t["planter"], t["field"]))}
    return None


def ready(state):
    """Index of a cycle that can be harvested, or None."""
    for i, c in enumerate(state["cycles"]):
        if c and c["grown"] >= c["hours"] - 1e-6:
            return i
    return None


def grow(state, seconds):
    """Planters grow only while you are in the game."""
    for c in state["cycles"]:
        if c:
            c["grown"] += seconds / 3600


def harvested(state, i, now):
    """Record a harvest: nectar gained, field worn down, wax timer started."""
    c, state["cycles"][i] = state["cycles"][i], None
    p, f = c["planter"], c["field"]
    full = full_hours(p, f)
    nectar = NECTAR_OF[f]
    set_level(state, nectar, level(state, nectar, now) + gain(c, min(c["grown"], full)), now)
    state["worn"][f] = [min(48.0, _left(state["worn"], f, now) + min(c["grown"], full) + 1), now]
    if (p, f) in WAX and c["grown"] >= full - 1e-6:
        state["wax"][p + "/" + f] = now
    return c


def early(cycle):
    return cycle["grown"] < full_hours(cycle["planter"], cycle["field"]) - 1e-6


def summary(plan, state, routes, now):
    """What the Nectar page draws."""
    pick = None
    if plan["auto"]:
        pick = (turn(plan, state) or (0, None))[1] if plan["manual"] else choose(plan, state, routes, now)
    return {
        "nectars": [{"name": n, "target": t, "now": round(level(state, n, now), 1),
                     "coming": round(coming(state, n), 1)} for n, t in plan["goals"]],
        "cycles": [c and {"planter": c["planter"], "field": c["field"],
                          "nectar": NECTAR_OF[c["field"]],
                          "percent": min(100, round(100 * c["grown"] / c["hours"])),
                          "left": max(0.0, c["hours"] - c["grown"]) * 3600}
                   for c in state["cycles"]],
        "next": "%s planter in %s" % (pick["planter"], pick["field"]) if pick else ""}


def catalogue():
    """The fixed facts, for the page."""
    return {"planters": [{"name": n, "hours": p.hours, "once": p.once,
                          "best": fastest(n) if SPEED[n] else [],
                          "in": {f: round(full_hours(n, f), 2) for f in NECTAR_OF},
                          "bonus": ["%s x%g" % (k, v * p.every) for k, v in p.by.items()]
                          or (["All x%g" % p.every] if p.every != 1 else [])}
                         for n, p in PLANTERS.items()],
            "fields": NECTAR_OF, "modes": MODES}
