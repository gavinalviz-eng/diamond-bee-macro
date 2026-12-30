"""Auto Progression: choose fields, planters and trips for one run, from your hive and the next steps.

It works on a copy, so your own lists stay as they are. Nothing here hatches, feeds or crafts, and the only things it can buy are event
bees, when you switch that on. Planters
that are used up when placed stay in the bag. When a field opens (bees needed) is how the game's gates are; which
field is best at each size is a judgement, not something the game says.
"""
import copy

from . import core, planters, progress

OPENS = {"Sunflower": 0, "Dandelion": 0, "Mushroom": 0, "Blue Flower": 0, "Clover": 0, "Strawberry": 5, "Spider": 5,
         "Bamboo": 5, "Pineapple Patch": 10, "Stump": 10, "Cactus": 15, "Pumpkin": 15, "Pine Tree": 15, "Rose": 15,
         "Mountain Top": 25, "Coconut": 35, "Pepper Patch": 35}
# The best first. The first one that is open and has a path is used.
BEST = {"Blue": ("Pine Tree", "Bamboo", "Blue Flower"), "Red": ("Rose", "Strawberry", "Mushroom"),
        "White": ("Pumpkin", "Pineapple Patch", "Spider", "Sunflower")}
FREE = {"Wealth Clock": (15, None), "Blueberry Dispenser": (10, "Blueberry"), "Strawberry Dispenser": (10, "Strawberry")}


def is_open(field, bees):
    return bees >= OPENS.get(field, 0)


def apply(cfg, routes):
    """(settings for this run, what it will do in plain words)"""
    out = copy.deepcopy(cfg)
    bees, told = cfg["settings"]["bees"], []
    out["progress"]["farm"] = out["quests"]["enabled"] = True

    colour = cfg["progress"]["colour"]
    best = next((f for f in BEST[colour] if is_open(f, bees) and f in routes), None)
    if best:
        rows = out["fields"]
        row = next((r for r in rows if r["name"] == best), None)
        if row is None:
            like = next((r for r in rows if r["enabled"]), rows[0] if rows else {})
            keep = {k: v for k, v in like.items() if k not in ("id", "name", "way", "back", "turns", "start")}
            row = core.new_row("fields", **dict(keep, name=best, back="Walk" if best + core.HOME in routes else "Reset"))
            rows.append(row)
        for r in rows:
            r["enabled"] = r is row
        told.append("Honey: gathers in %s." % best)

    need = progress.raw(progress.needs(progress.ahead(cfg)[2]))
    fruit = [n for n in need if n in progress.FIELD_OF and is_open(progress.FIELD_OF[n], bees)]
    if fruit:
        told.append("Materials: gathers what is missing of %s." % ", ".join(fruit))
    trips = []
    for t in out["collect"]:
        gate, gives = FREE.get(t["name"], (99, None))
        if bees >= gate and (gives is None or gives in need) and t["route"] in routes:
            t["enabled"] = True
        if t["enabled"]:
            trips.append(t["name"])
    if trips:
        told.append("Collects: %s." % ", ".join(trips))

    plan = out["planner"]
    if not plan["auto"]:
        mine = {p: row for p, row in plan["owned"].items() if not planters.PLANTERS[p].once}
        shut = [f for f in planters.NECTAR_OF if not is_open(f, bees)]
        trial = dict(plan, auto=True, manual=False, owned=mine, fields_off=sorted(set(plan["fields_off"]) | set(shut)))
        reach = {planters.NECTAR_OF[f] for _, f in planters.pairs(trial, routes)}
        trial["goals"] = [[n, p if n in reach else 0] for n, p in plan["goals"]]
        if mine and not planters.problems(trial, routes):
            out["planner"] = trial
            told.append("Planters: %s, each where it grows fastest." % ", ".join(mine))
        else:
            told.append("Planters: none yet. Tick yours, with their hotbar slot, under Planters, My planters.")
    else:
        told.append("Planters: as you set them up.")
    if out["progress"]["redeem"]:
        told.append("Codes: redeems the ones you have not used yet.")
    if out["progress"]["tickets"]:
        bee = progress.next_event_bee(cfg)
        told.append("Tickets: saves %d for the %s, then buys it." % (bee.items["Tickets"], bee.name) if bee
                    else "Tickets: no event bee left to buy for now.")
    told.append("Quests: does what your open quests ask for%s." % (", and hands them in" if out["quests"]["turn_in"] else ""))
    return out, told
