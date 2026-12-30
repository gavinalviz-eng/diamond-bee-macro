"""Settings: what exists, what values are allowed, and saving."""
import copy
import json
import os
import re
import shutil
import uuid
from collections import namedtuple
from urllib.parse import parse_qs, urlparse

from . import atlas, guide, history, judge, landmarks, log, patterns, planters, progress, relay, tokens

F = namedtuple("F", "key label kind default lo hi choices help")


def field(key, label, kind, default, lo=None, hi=None, choices=(), help=""):
    return F(key, label, kind, default, lo, hi, choices, help)


GAME_FIELDS = ["Bamboo", "Blue Flower", "Cactus", "Clover", "Coconut", "Dandelion",
               "Mountain Top", "Mushroom", "Pepper Patch", "Pine Tree", "Pineapple Patch",
               "Pumpkin", "Rose", "Spider", "Strawberry", "Stump", "Sunflower"]
RETURNS = ["Walk", "Reset", "Smart"]
WAYS = ["Walk", "Cannon", "Glider"]
# Where a pattern starts, clockwise. The way the camera faces on arrival is "Up".
STARTS = ["Centre", "Up", "Up right", "Right", "Down right", "Down", "Down left", "Left", "Up left"]
MACHINES = ("Blender", "Wind Shrine", "Sticker Stacker")
BALLOON = ("Never", "Before its blessing runs out", "Every time")
CHANCES = 12                # more than any Memory Match gives; the board closes by itself
TOOLS = patterns.TOOLS
SLOTS = ["1", "2", "3", "4", "5", "6", "7"]
PHASES = ["gathering", "converting", "travelling"]
HOME = " > Hive"            # "Pine Tree > Hive" is the walk back
FLOWER = 4.0               # studs across one flower. Field sizes are set in flowers.
JOIN = "Join > Hive"        # from the join point to the hive you claim
PLACE_ID = "1537690962"

SETTINGS = [
    field("hive", "Hive colour", "choice", "Blue", choices=["Blue", "Red", "Mixed"],
          help="Each colour has its own list of 15 tokens. What you change in one is kept for when you come back to it."),
    field("tool", "Collector", "choice", TOOLS[0], choices=TOOLS,
          help='Used by the pattern called "Auto" to choose a shape.'),
    field("move_speed", "Walk speed", "float", 28.0, 10, 100,
          help="Your speed in the game's stats menu, with no speed buffs. "
               "A change counts straight away, even mid-walk."),
    field("haste", "Adjust for haste and other speed buffs", "bool", True,
          help="Reads haste, Bear Morph and the others from the buff bar about five times a second, so paths stay the right length."),
    field("hive_slot", "Your hive slot", "int", 0, 0, 6,
          help="Found by itself on the first trip of each run. This one is only used when that fails, and to test one "
               "path. Facing the hives, 1 is the last on the right, next to the "
               "red cannon, and 6 the last on the left. 0 means not set."),
    field("bees", "Bees in your hive", "int", 25, 1, 50,
          help="Some built-in paths go another way when you have more bees."),
    field("trips_by", "Way to trips and planters", "choice", "Walk", choices=["Walk", "Cannon"],
          help="For built-in paths to dispensers, bugs, bosses and planters. Fields have their own setting. "
               "Cannon needs a parachute or glider."),
    field("no_cannon", "Disable Red Cannon", "bool", False,
          help="For accounts that have not unlocked it. Every field, trip and planter is walked to, whatever its own "
               "setting says. Set your hive slot too: it is normally measured with the cannon's button."),
    field("camera", "Camera after a reset", "choice", guide.SEARCH, choices=list(guide.CAMERA),
          help="For built-in paths. The macro turns the camera until it sees your hive's colours. Use the "
               "others only if it cannot find them."),
    field("landmarks", "Check landmarks and line up", "bool", True,
          help="Looks where paths most often go wrong, and in the middle of the pattern, then steps back "
               "into line. It learns each place from trips that worked."),
    field("reset_wait", "Wait after reset (s)", "float", 9.0, 3, 60,
          help="Time for your character to respawn at the hive."),
    field("convert_max", "Longest convert (s)", "int", 240, 5, 1800,
          help="Stops waiting at the hive after this long."),
    field("balloon", "Empty the hive balloon", "choice", BALLOON[1], choices=list(BALLOON),
          help="After the backpack is empty. It sees when the balloon is done."),
    field("use_tool", "Hold click while gathering", "bool", True, help="Swings your collector."),
    field("sprinkler_slot", "Sprinkler slot", "choice", "1", choices=SLOTS),
    field("view_studs", "View height (studs)", "float", 70.0, 10, 400,
          help="How much ground fits top to bottom on screen. Used to walk to tokens."),
    field("respawn_bonus", "Faster mob respawn (%)", "int", 0, 0, 80,
          help="From Gifted Vicious Bee (15) and your Stick Bug amulet. Shortens every Bugs timer."),
    field("go_boosted", "Gather in boosted fields first", "bool", True,
          help="Only among the fields you have switched on."),
    field("scan_every", "Read quests and items every (min)", "int", 0, 0, 600,
          help="During a run, at the hive. 0 means only when you press Scan now."),
    field("run_limit", "Stop after (hours)", "float", 0.0, 0, 72, help="0 means no limit."),
    field("private_server", "Private server link", "text", "",
          help="In Roblox, open the game's Servers tab and copy your private server's link. Empty joins a public server."),
    field("auto_join", "Join when Roblox is closed", "bool", True,
          help="Pressing Start opens the game in that server, waits until it has loaded, and claims a hive."),
    field("auto_claim", "Claim a hive if you have none", "bool", True,
          help="Checked once when a run starts. Takes your hive slot, or the first free one."),
    field("rejoin", "Rejoin after a disconnect", "bool", False,
          help="Joins again and claims your hive slot, or the first free one."),
]

REPORTS = [
    field("enabled", "Send reports to Discord", "bool", False),
    field("url", "Webhook URL", "secret", "", help="Keep this private. Anyone with it can post."),
    field("every", "Send a report every", "choice", "60 min",
          choices=["15 min", "30 min", "60 min", "Only at the end"]),
    field("screenshot", "Attach a picture of the game", "bool", False,
          help="Shows whatever is in the Roblox window, including chat."),
    field("graph", "Attach the honey graph", "bool", True,
          help="A game picture takes its place."),
    field("ping", "User ID to ping on problems", "text", ""),
    field("remote", "Take commands from Discord", "bool", False,
          help="Needs your own Discord bot in the channel, with Message Content Intent on."),
    field("token", "Bot token", "secret", "", help="Keep this private. It controls your bot."),
    field("channel", "Channel ID", "text", ""),
    field("owner", "Your Discord user ID", "text", "",
          help="Only this person's messages are obeyed."),
]

ANY = "Any"
DETECT = [
    # What to look with
    field("enabled", "AI detection", "bool", False),
    field("model", "Model file", "model", "", help="A trained YOLO model that knows the tokens: an .onnx file in the models folder."),
    field("device", "Run the model on", "choice", "Auto", choices=["Auto", "CPU"],
          help="Auto uses your graphics card when it can."),
    field("fps", "Looks per second", "int", 20, 1, 60,
          help="Higher reacts sooner but uses more of the computer."),
    # What to go for
    field("target", "Walk to", "label", ANY, help="One kind of target, or any of them."),
    field("confidence", "Lowest confidence", "float", 0.5, 0.05, 0.99,
          help="Raise it if it chases the wrong things. Lower it if it misses targets."),
    field("overlap", "Merge overlapping boxes", "float", 0.45, 0.1, 0.9,
          help="Lower merges more boxes into one."),
    field("point", "Aim for", "choice", "Center", choices=["Center", "Bottom", "Top"],
          help="Which part of the box to walk to. Bottom suits things standing on the ground."),
    # How to walk there
    field("speed", "Walking speed (%)", "int", 100, 20, 100,
          help="Below 100 the keys are tapped, so it approaches more gently."),
    field("smoothing", "Smoothing (s)", "float", 0.08, 0, 1,
          help="Averages out a jittery box. Too high and it turns late."),
    field("confirm", "Reaction delay (ms)", "int", 120, 0, 2000,
          help="A target must stay in view this long first. Filters out flickers."),
    field("patience", "Wait when lost (s)", "float", 0.3, 0, 3,
          help="Keys are released at once. After this long it returns to the pattern."),
]

FIELD = [
    field("enabled", "Use this field", "bool", True),
    field("name", "Field", "choice", "Pine Tree", choices=GAME_FIELDS,
          help="Also the name of the route that walks there."),
    field("pattern", "Pattern", "pattern", "Diamond Rings"),
    field("chase", "Leave the pattern for tokens", "bool", True,
          help="Walks to tokens mid-lap, then picks the pattern back up."),
    field("width", "Width (flowers)", "float", 8.0, 0, 50, help="1 is one flower."),
    field("length", "Length (flowers)", "float", 8.0, 0, 50),
    field("start", "Position", "choice", STARTS[0], choices=STARTS,
          help="Where in the field to start and place the sprinkler. Up is the way the camera faces on arrival."),
    field("distance", "Distance (flowers)", "float", 4.0, 0, 20,
          help="How far to back off from the edge chosen under Position. Not used in the centre."),
    field("align", "Push into the edge (flowers)", "float", 0.0, 0, 10,
          help="Walks this much further into the edge chosen under Position, so the wall lines you up. "
               "Only for edges with a wall. 0 is off."),
    field("align_every", "Again every (laps)", "int", 5, 1, 50, help="How often to line up while gathering."),
    field("reps", "Lines or rings", "int", 3, 1, 12),
    field("minutes", "Longest trip (min)", "float", 10.0, 0, 240,
          help="0 means until the bag is full."),
    field("bag", "Leave when bag reaches (%)", "int", 95, 10, 100),
    field("way", "Way there", "choice", "Walk", choices=WAYS,
          help='Cannon and Glider use a route such as "Pine Tree (Cannon)". Built in for every field.'),
    field("back", "Way back", "choice", "Walk", choices=RETURNS,
          help="Reset is quicker, but you may lose the pollen you carry. Smart walks when it "
               "can and the bag holds something."),
    field("sprinkler", "Place sprinkler on arrival", "bool", True),
    field("turns", "Rotation", "int", 0, 0, 8,
          help="Turns the camera right by steps of 45 degrees. 0 is the usual way for this field, 8 is as on arrival."),
    field("tilt", "Tilt", "int", 0, -4, 4, help="Presses of Page Up, or of Page Down below 0. 0 leaves the camera alone."),
    field("lock", "Shift lock while gathering", "bool", False,
          help="Keeps you facing one way, so wide tools sweep the same direction. Turn on Shift "
               "Lock Switch in Roblox's settings first."),
    field("radius", "Stay within (flowers) of the sprinkler", "float", 0.0, 0, 50,
          help="0 means no limit. Shrinks the pattern and token chasing to fit."),
]

TOKEN = [
    field("enabled", "Look for this token", "bool", True),
    field("name", "Name", "text", "New token"),
    field("dwell", "Stand on it for (s)", "float", 0.0, 0, 15,
          help="For duped tokens and targets that need time to activate."),
    field("alert", "Tell me on Discord", "bool", False, help="Once a minute at most."),
]
DUPED = [
    field("enabled", "Look for this duped token", "bool", True),
    field("name", "Name", "text", "New token"),
]

BOOST = [
    field("enabled", "Use this item", "bool", False),
    field("name", "Item", "text", "New item"),
    field("slot", "Hotbar slot", "choice", "2", choices=SLOTS),
    field("every", "Use every (s)", "int", 600, 1, 86400),
    field("until", "Dice: throw until this field is boosted", "choice", "No", choices=["No"] + GAME_FIELDS,
          help="For dice and Glitter. Checks the result, throws dice again, then waits the time above."),
    field("limit", "Most uses in one run", "int", 0, 0, 1000, help="0 means no limit."),
    field("gathering", "While gathering", "bool", True),
    field("converting", "While converting", "bool", False),
    field("travelling", "While travelling", "bool", False),
]

_TRIP = [
    field("enabled", "Run this", "bool", False),
    field("name", "Name", "text", "New trip"),
    field("route", "Route", "route", "", help="Where to walk. Pick a built-in path, or record your own under Settings, Routes."),
    field("interrupt", "Leave gathering for this", "bool", False,
          help="Otherwise it waits for the field trip to end."),
]
COLLECT = _TRIP + [
    field("every", "Every (min)", "float", 60.0, 1, 10080),
    field("minute", "At this minute of every hour", "int", -1, -1, 59,
          help="For things on the clock, such as Mondo Chick at 0. -1 uses the time above."),
    field("hold", "Wait there for (s)", "float", 3.0, 0, 120),
    field("confirm", "Press Yes when asked", "bool", False,
          help="It may spend items or honey."),
    field("board", "This is a Memory Match game", "choice", "No", choices=["No", "Yes"],
          help="It finds the tiles by itself and stops when the chances are used up."),
    field("avoid", "Memory Match prizes to leave for last", "text", "",
          help="With commas between them, such as Treat, Sunflower Seed."),
    field("amulet", "Choose the better amulet", "bool", False,
          help="For amulet generators. Set what you want under Tools, Amulets."),
]
CRAFT = _TRIP + [
    field("machine", "Machine", "choice", "Blender", choices=list(MACHINES)),
    field("item", "Item", "text", "", help="Exactly as the machine names it. For the Sticker Stacker: "
          "Stickers or Tickets."),
    field("amount", "Amount each time", "int", 1, 1, 100, help="Spends this many every visit."),
    field("every", "Every (min)", "float", 60.0, 1, 10080),
    field("limit", "Most visits in one run", "int", 1, 1, 200, help="It stops spending after this many."),
]
BOSS = _TRIP + [
    field("boss", "Name shown on screen", "text", "", help="Such as Tunnel Bear or Mondo Chick."),
    field("every", "Every (min)", "float", 60.0, 1, 10080),
    field("minute", "At this minute of every hour", "int", -1, -1, 59,
          help="0 for Mondo Chick. -1 uses the time above."),
    field("wait_for", "Wait for this token first", "text", "",
          help="Such as Baby Love, which it sees on the buff bar. Others need AI detection."),
    field("wait_route", "Wait in this field", "route", "", help="Where to gather until the token comes."),
    field("wait_max", "Longest wait (min)", "float", 5.0, 0.5, 60),
    field("fight", "Longest fight (s)", "float", 600.0, 10, 3600, help="The Coconut Crab gets at least 15 minutes."),
    field("loot", "Pick-up time (s)", "float", 15.0, 0, 120),
    field("amulet", "Choose the better amulet", "bool", False),
]
QUESTS = [
    field("enabled", "Work on your quests", "bool", False,
          help="Gathers in the fields your quests need and does their bug runs and dispensers. "
               "Your own field list is used when no quest needs a field."),
    field("turn_in", "Hand in finished quests", "bool", False,
          help="Needs a route named after the giver, such as Black Bear."),
    field("talk", "Most clicks to get through a talk", "int", 30, 3, 100),
    field("skip", "Quests to leave alone", "text", "", help="Names with commas between them."),
]
HOP = [
    field("enabled", "Look in other servers", "bool", False,
          help="Joins public servers one after another. Roblox or the game may no longer allow this for "
               "Vicious Bee: Revolution removed theirs for that reason."),
    field("target", "Look for", "choice", "Vicious Bee", choices=["Vicious Bee", "Mondo Chick"]),
    field("fields", "Look in these fields", "text", "Pepper Patch, Mountain Top, Rose, Cactus, Spider, Clover",
          help="Each needs a route. Use only Mountain Top for Mondo Chick."),
    field("every", "Every (min)", "float", 60.0, 10, 10080),
    field("servers", "Most servers each time", "int", 5, 1, 50),
    field("fight", "Longest fight (s)", "float", 180.0, 10, 1800),
    field("loot", "Pick-up time (s)", "float", 15.0, 0, 120),
]
ROLLER = [
    field("kind", "Roll for", "choice", "Bee", choices=["Bee", "Mutation"]),
    field("want", "Stop on", "text", "", help="Names with commas between them, such as Tabby, Photon. "
          "For mutations: Attack, Gather Amount."),
    field("gifted", "Gifted bees", "choice", judge.GIFTED[0], choices=list(judge.GIFTED)),
    field("limit", "Most rolls", "int", 10, 1, 1000, help="Each roll uses one item and cannot be undone."),
    field("pause", "Wait for each result (s)", "float", 1.5, 0.3, 10),
]
AMULET = [
    field("want", "Stats you want", "text", "Pollen, Capacity, Critical",
          help="With commas between them. A number after one makes it count for more: Pollen 3. "
               "The old amulet is kept unless the new one is clearly better."),
]
ROBO = [
    field("enabled", "Run the Robo Bear Challenge", "bool", False, help="Uses a Robo Pass each time."),
    field("every", "Every (min)", "float", 1320.0, 10, 10080),
    field("limit", "Most passes in one run", "int", 1, 1, 20),
    field("minutes", "Longest challenge (min)", "float", 60.0, 5, 240),
    field("round", "Longest time in a field (min)", "float", 6.0, 0.5, 60),
    field("prefer", "Choose in this order", "text", "", help="Words on the cards, with commas "
          "between them. The first one on screen is clicked."),
]
RELAY = [
    field("role", "This account is the", "choice", "Off", choices=list(relay.ROLES),
          help="An Alt goes to whichever field the Main is gathering in. Uses the bot and channel above."),
    field("key", "Shared key", "secret", "", help="At least 8 characters, the same on every copy."),
]
PLANTER = _TRIP + [
    field("slot", "Planter's hotbar slot", "choice", "7", choices=SLOTS),
    field("every", "Harvest every (min)", "float", 240.0, 5, 10080,
          help="Use the full growth time so the game does not ask you to confirm."),
    field("loot", "Pick-up time (s)", "float", 12.0, 0, 120),
]
BUG = _TRIP + [
    field("every", "Every (min)", "float", 20.0, 1, 10080,
          help="The normal respawn time. Your bonus in Settings, under Game, is taken off."),
    field("fight", "Fight time (s)", "float", 20.0, 1, 600),
    field("loot", "Pick-up time (s)", "float", 10.0, 0, 120),
]

# Beesmas stops and how often each can be used, in minutes. From the wiki and Natro Macro, December 2026.
BEESMAS = {"Stockings": 60, "Honey Wreath": 30, "Beesmas Feast": 90, "Gingerbread House": 120,
           "Snow Machine": 120, "Candles": 240, "Samovar": 360, "Lid Art": 480, "Gummy Beacon": 480,
           "Robo Party De-level": 180, "Snowbear Summoner": 90, "Winter Memory Match": 240}


def beesmas_rows(rows):
    """The stops that are not on the list yet, switched off."""
    have = {r.get("route") for r in rows} | {r.get("name") for r in rows}
    return [new_row("collect", name=n, route=n, every=float(m), board="Yes" if "Match" in n else "No")
            for n, m in BEESMAS.items() if n not in have]


PROGRESS = [
    field("auto", "Auto Progression", "bool", False,
          help="When you press Start it looks at your hive and quests, then picks the fields, planters and trips "
               "for your next step. Your own lists stay as they are. It never hatches or feeds."),
    field("redeem", "Redeem promo codes on Start", "bool", True, help="Each code is used once. Works only while Auto Progression is on."),
    field("tickets", "Buy event bees with tickets", "bool", False,
          help="Spends tickets: Tabby, Photon, then the bee of your color, Festive and the other one. "
               "It buys the egg. Hatching it stays with you."),
    field("codes", "Promo codes", "text", progress.CODES, help="Separated by commas. Add new ones here."),
    field("colour", "Hive at the end", "choice", "Blue", choices=progress.COLOURS,
          help="The hive stays mixed until the Supreme Star Amulet. Blue is the easiest after that."),
    field("ahead", "Collect for the next", "int", 3, 1, 10, help="How many steps the Materials page adds up."),
    field("extras", "Show optional buys", "bool", True),
    field("farm", "Gather what is missing", "bool", False,
          help="Goes to the field of the fruit you lack most, before your own fields. Reads your items every 30 minutes."),
    field("craft", "Make it in the Blender", "bool", False,
          help="Spends your fruit and Royal Jelly. What it made is collected on its next visit."),
    field("craft_limit", "Most Blender visits in one run", "int", 3, 1, 50, help="It stops spending after this many."),
]
LISTS = {"fields": FIELD, "tokens": TOKEN, "duped": DUPED, "boosts": BOOST,
         "collect": COLLECT, "planters": PLANTER, "bugs": BUG,
         "crafts": CRAFT, "bosses": BOSS}
TRIPS = ("collect", "planters", "bugs", "crafts", "bosses")
GROUPS = {"settings": SETTINGS, "detect": DETECT, "reports": REPORTS, "quests": QUESTS, "hop": HOP,
          "roller": ROLLER, "amulet": AMULET, "robo": ROBO, "relay": RELAY, "progress": PROGRESS}


def new_row(kind, **values):
    row = {f.key: f.default for f in LISTS[kind]}
    row.update(values)
    row["id"] = uuid.uuid4().hex[:10]
    return row


def token_rows(rows, hive="Blue"):
    return tokens.fill(rows, lambda **values: new_row("tokens", **values), hive)


def token_lists(hive):
    """The lists a hive colour starts with."""
    return {"tokens": token_rows([], hive), "duped": [new_row("duped", name=n) for n in tokens.duped(hive)]}


def switch_hive(cfg, hive):
    """Put the token lists of another colour in place, and keep the ones that were there."""
    old = cfg["settings"]["hive"]
    if hive != old:
        cfg["hive_tokens"][old] = {k: cfg[k] for k in ("tokens", "duped")}
        cfg.update(cfg["hive_tokens"].pop(hive, None) or token_lists(hive))
        cfg["settings"]["hive"] = hive


def defaults():
    cfg = {name: {f.key: f.default for f in spec} for name, spec in GROUPS.items()}
    cfg["planner"] = planters.blank_plan()
    cfg["progress_done"] = []
    cfg["fields"] = [new_row("fields")]
    cfg.update(token_lists("Blue"))
    cfg["hive_tokens"], cfg["colour_tokens"] = {}, True
    cfg["boosts"] = [new_row("boosts", name=n, slot=s, every=t)
                     for n, s, t in (("Blue Extract", "2", 600), ("Red Extract", "3", 600),
                                     ("Oil", "4", 600), ("Glitter", "5", 900))]
    cfg["collect"] = [new_row("collect", name=n, route=n, every=float(m)) for n, m in (
        ("Wealth Clock", 60), ("Blueberry Dispenser", 240), ("Strawberry Dispenser", 240),
        ("Coconut Dispenser", 240), ("Glue Dispenser", 1320), ("Ant Pass", 120),
        ("Robo Pass", 1320), ("Honeystorm", 240), ("Field Booster", 60))]
    cfg["collect"] += beesmas_rows(cfg["collect"])
    cfg["beesmas"] = True
    cfg["planters"] = [new_row("planters", name="Planter %d" % i) for i in (1, 2, 3)]
    cfg["bugs"] = [new_row("bugs", name=n, route=r, every=float(m)) for n, r, m in (
        ("Ladybug", "Strawberry", 5), ("Rhino Beetle", "Blue Flower", 5),
        ("Mantis", "Pine Tree", 20), ("Spider", "Spider", 30),
        ("Scorpion", "Rose", 20), ("Werewolf", "Pumpkin", 60))]
    cfg["crafts"] = []
    cfg["bosses"] = [new_row("bosses", name=n, boss=n, route=r, every=float(m), minute=at)
                     for n, r, m, at in (("Mondo Chick", "Mountain Top", 60, 0),
                                         ("Tunnel Bear", "Tunnel Bear", 2880, -1),
                                         ("King Beetle", "King Beetle", 1440, -1),
                                         ("Coconut Crab", "Coconut", 2160, -1))]
    cfg["sizes"] = "flowers"
    return cfg


def check(f, value):
    """Return the cleaned value, or raise ValueError with a message to show."""
    if f.kind == "bool":
        if not isinstance(value, bool):
            raise ValueError("Must be on or off")
        return value
    if f.kind in ("int", "float"):
        if isinstance(value, bool):
            raise ValueError("Enter a number")
        try:
            num = float(value)
        except (TypeError, ValueError):
            raise ValueError("Enter a number")
        if f.kind == "int" and num != num // 1:
            raise ValueError("Enter a whole number")
        if not f.lo <= num <= f.hi:
            raise ValueError("Use %g to %g" % (f.lo, f.hi))
        return int(num) if f.kind == "int" else num
    if not isinstance(value, str) or len(value) > 500:
        raise ValueError("Enter some text")
    value = value.strip()
    if f.kind == "choice" and value not in f.choices:
        raise ValueError("Pick one from the list")
    if f.key == "name" and not value:
        raise ValueError("Give it a name")
    return value


def _clean_group(spec, raw):
    out = {}
    for f in spec:
        try:
            out[f.key] = check(f, raw[f.key])
        except (KeyError, ValueError, TypeError):
            out[f.key] = f.default
    return out


def route_there(f):
    """The route that walks to a field, for the way that was chosen."""
    return f["name"] + ("" if f["way"] == "Walk" else " (%s)" % f["way"])


def on_foot(cfg, routes):
    """(settings for a run without the red cannon, its routes, trips that cannot be reached on foot)"""
    cfg, routes = copy.deepcopy(cfg), {n: r for n, r in routes.items() if not atlas.flies(n, r)}
    cfg["settings"]["trips_by"] = "Walk"
    for f in cfg["fields"]:
        f["way"] = "Walk"
    lost = []
    for kind in TRIPS:
        for t in cfg[kind]:
            for key in ("route", "wait_route"):
                if t.get(key) and t[key] not in routes and atlas.plain_name(t[key]) in routes:
                    t[key] = atlas.plain_name(t[key])
            if t["enabled"] and atlas.needs_cannon(t["route"]) and t["route"] not in routes:
                t["enabled"] = False
                lost.append(t["name"])
    return cfg, routes, lost


OLD = {"bag", "spots", "nectar"}                    # groups that are read by themselves now
OLD_SETTINGS = {"balloon_extra", "balloon_rgb", "balloon_every", "sprinkler_rgb", "low_priority",
                "unstick", "fresh_start", "turn_fields", "load_wait"}


def outdated(raw):
    """True for settings saved before the macro read the game's interface by itself."""
    return isinstance(raw, dict) and bool(OLD & set(raw) or OLD_SETTINGS & set(raw.get("settings") or ()))


def _moved(raw):
    """Turn choices that were replaced into the new ones."""
    raw = copy.deepcopy(raw)
    old = raw.get("settings")
    if isinstance(old, dict) and "balloon" not in old and (old.get("balloon_extra") or old.get("balloon_rgb")):
        old["balloon"] = BALLOON[1] if old.get("balloon_every") else BALLOON[2]
    for row in raw.get("collect") if isinstance(raw.get("collect"), list) else ():
        if isinstance(row, dict) and str(row.get("board", "No")) not in ("No", "Yes"):
            row["board"] = "Yes"
    rows = raw.get("tokens")
    if isinstance(rows, list) and any(isinstance(r, dict) and "priority" in r for r in rows):
        # Importance used to be a number. Now it is the order of the list.
        def number(row):
            n = row.get("priority") if isinstance(row, dict) else None
            return n if isinstance(n, (int, float)) else 5
        rows.sort(key=number, reverse=True)
    if raw.get("sizes") != "flowers":               # saved when field sizes were in studs
        for row in raw.get("fields") if isinstance(raw.get("fields"), list) else ():
            for key in ("width", "length", "radius"):
                if isinstance(row, dict) and isinstance(row.get(key), (int, float)):
                    row[key] = row[key] / FLOWER
    return raw


def _clean_rows(spec, rows):
    out, seen = [], set()
    for row in rows[:400]:
        if not isinstance(row, dict):
            continue
        item = _clean_group(spec, row)
        rid = row.get("id")
        if not (isinstance(rid, str) and re.fullmatch(r"[0-9a-f]{10}", rid)) or rid in seen:
            rid = uuid.uuid4().hex[:10]
        seen.add(rid)
        item["id"] = rid
        out.append(item)
    return out


def clean(raw):
    """Make any loaded data safe to use. Bad values fall back to defaults."""
    if not isinstance(raw, dict):
        raise ValueError("This is not a Diamond Bee file")
    raw, cfg, base = _moved(raw), {}, defaults()
    for name, spec in GROUPS.items():
        part = raw.get(name)
        cfg[name] = _clean_group(spec, part if isinstance(part, dict) else {})
    for name, spec in LISTS.items():
        rows = raw.get(name)
        if not isinstance(rows, list):
            cfg[name] = base[name]
            continue
        cfg[name] = _clean_rows(spec, rows)
    cfg["planner"] = planters.clean_plan(raw.get("planner"))
    cfg["progress_done"] = progress.clean_done(raw.get("progress_done"))
    hive, stored = cfg["settings"]["hive"], raw.get("hive_tokens")
    if not isinstance(raw.get("tokens"), list) and not isinstance(raw.get("duped"), list):
        cfg.update(token_lists(hive))
    elif raw.get("colour_tokens") is not True:      # once: saved while every colour had the same list
        every = raw.get("every_token") is True and raw.get("main_tokens") is not True
        drop = None if every else tokens.BEFORE
        cfg["tokens"] = token_rows(tokens.trim(cfg["tokens"], tokens.MAIN[hive], drop), hive)
        rows = tokens.trim(cfg["duped"], tokens.duped(hive), drop)
        have = {tokens.key(r["name"]) for r in rows}
        cfg["duped"] = rows + [new_row("duped", name=n) for n in tokens.duped(hive) if tokens.key(n) not in have]
    cfg["hive_tokens"], cfg["colour_tokens"] = {}, True
    for colour, lists in stored.items() if isinstance(stored, dict) else ():
        if colour in tokens.MAIN and colour != hive and isinstance(lists, dict) \
                and all(isinstance(lists.get(k), list) for k in ("tokens", "duped")):
            cfg["hive_tokens"][colour] = {k: _clean_rows(LISTS[k], lists[k]) for k in ("tokens", "duped")}
    if raw.get("beesmas") is not True:              # added once, so one you delete stays away
        cfg["collect"] += beesmas_rows(cfg["collect"])
    cfg["beesmas"] = True
    cfg["sizes"] = "flowers"
    return cfg


def server_url(link):
    """The address that opens the game. Raises ValueError on a link we do not know."""
    link = link.strip()
    if not link:
        return "roblox://placeId=" + PLACE_ID
    url = urlparse(link)
    host = (url.hostname or "").lower()
    if url.scheme != "https" or not (host == "roblox.com" or host.endswith(".roblox.com")):
        raise ValueError("The private server link must start with https://www.roblox.com/")
    query = parse_qs(url.query)
    code = query.get("privateServerLinkCode", [""])[0]
    if re.fullmatch(r"[\w-]+", code):
        return "roblox://placeId=%s&linkCode=%s" % (PLACE_ID, code)
    code = query.get("code", [""])[0]
    if re.fullmatch(r"[\w-]+", code) and query.get("type", [""])[0] == "Server":
        return "roblox://navigation/share_links?code=%s&type=Server" % code
    raise ValueError("That does not look like a private server link")


def needed(cfg):
    """Routes a run would use, as far as the settings tell."""
    need = []
    for f in cfg["fields"]:
        if f["enabled"]:
            need.append(route_there(f))
            if f["back"] == "Walk":
                need.append(f["name"] + HOME)
    need += [t["route"] for k in TRIPS for t in cfg[k] if t["enabled"] and t["route"]]
    need += [t["wait_route"] for t in cfg["bosses"] if t["enabled"] and t["wait_for"] and t["wait_route"]]
    if cfg["robo"]["enabled"]:
        need.append("Robo Bear")
    if cfg["hop"]["enabled"]:
        need += [JOIN] + judge.words(cfg["hop"]["fields"])
    plan = cfg["planner"]
    if plan["auto"] and plan["manual"]:
        need += [t["field"] for track in plan["tracks"] for t in track]
    elif plan["auto"]:
        need += [f for f, n in planters.NECTAR_OF.items() if f not in plan["fields_off"]
                 and dict(plan["goals"])[n]]
    if cfg["settings"]["rejoin"]:
        need.append(JOIN)
    return need


def roll_problems(cfg):
    if not judge.words(cfg["roller"]["want"]) and cfg["roller"]["gifted"] != judge.GIFTED[1]:
        return ["Say what to stop on first."]
    return []


def problems(cfg, routes, custom=()):
    """Everything that would make a run fail, in plain words."""
    out = []
    fields = [f for f in cfg["fields"] if f["enabled"]]
    trips = [t for kind in TRIPS for t in cfg[kind] if t["enabled"]]
    others = any(cfg[k]["enabled"] for k in ("quests", "hop", "robo")) or cfg["relay"]["role"] == "Alt"
    if not fields and not trips and not others and not cfg["planner"]["auto"]:
        out.append("Turn on at least one field or trip.")
    known = patterns.names(custom)
    for f in fields:
        if route_there(f) not in routes:
            out.append('Record a route called "%s".' % route_there(f))
        if f["back"] == "Walk" and f["name"] + HOME not in routes:
            out.append('Record a route called "%s%s", or set its way back to Reset.'
                       % (f["name"], HOME))
        if f["pattern"] not in known:
            out.append('%s uses a missing pattern, "%s".' % (f["name"], f["pattern"]))
        if f["pattern"] == patterns.SEEKER and not cfg["detect"]["enabled"]:
            out.append("Token Seeker needs AI detection to see the tokens.")
    out += ["%s: set the most uses in one run, so it cannot use up all your dice." % b["name"]
            for b in cfg["boosts"] if b["enabled"] and b["until"] != "No" and not b["limit"]]
    for t in trips:
        if t["route"] not in routes:
            out.append('%s needs a recorded route%s.' % (
                t["name"], ' called "%s"' % t["route"] if t["route"] else ""))
        if t.get("machine") and not t["item"]:
            out.append("%s needs an item." % t["name"])
        if "boss" in t:
            if not t["boss"]:
                out.append("%s needs the name shown on screen." % t["name"])
            if t["wait_for"] and t["wait_route"] not in routes:
                out.append("%s needs a recorded route to the field it waits in." % t["name"])
            if t["wait_for"] and log.plain(t["wait_for"]) not in SEEN_BUFFS \
                    and not cfg["detect"]["enabled"]:
                out.append("%s waits for %s, which only AI detection can see."
                           % (t["name"], t["wait_for"]))
    out += planters.problems(cfg["planner"], routes)
    if cfg["hop"]["enabled"]:
        if JOIN not in routes:
            out.append('Looking in other servers needs a route called "%s".' % JOIN)
        if not any(f in routes for f in judge.words(cfg["hop"]["fields"])):
            out.append("Looking in other servers needs a recorded route to at least one of its fields.")
    if cfg["robo"]["enabled"]:
        if "Robo Bear" not in routes:
            out.append('The Robo Bear Challenge needs a route called "Robo Bear".')
        if not judge.words(cfg["robo"]["prefer"]):
            out.append("The Robo Bear Challenge needs your order of choices.")
    if cfg["relay"]["role"] != "Off" and (len(cfg["relay"]["key"]) < 8 or not cfg["reports"]["token"]
                                          or not cfg["reports"]["channel"].isdigit()):
        out.append("Linked accounts need a shared key of 8 characters, and the bot token and channel "
                   "under Settings, Discord.")
    if cfg["detect"]["enabled"] and not cfg["detect"]["model"]:
        out.append("Choose a model file under Gather, AI detection, or turn AI detection off.")
    if cfg["settings"]["rejoin"]:
        if JOIN not in routes:
            out.append('Rejoining needs a route called "%s".' % JOIN)
    if cfg["settings"]["rejoin"] or cfg["settings"]["auto_join"]:
        try:
            server_url(cfg["settings"]["private_server"])
        except ValueError as err:
            out.append(str(err) + ".")
    return list(dict.fromkeys(out))


# Tokens whose effect shows on the buff bar, so nothing has to spot the token.
SEEN_BUFFS = {log.plain(n) for n in ("Baby Love", "Focus", "Inspire", "Melody", "Haste", "Precision",
                                     "Red Boost", "Blue Boost", "White Boost", "Balloon Aura",
                                     "Token Link")}


def write_json(path, data):
    """Write to a second file first, so a crash cannot leave half a file."""
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump(data, fh, indent=1)
    os.replace(tmp, path)


class Store:
    def __init__(self, folder):
        self.folder = folder
        self.pattern_dir = os.path.join(folder, "patterns")
        self.model_dir = os.path.join(folder, "models")
        for path in (self.pattern_dir, self.model_dir):
            os.makedirs(path, exist_ok=True)
        self.notes = []
        self.cfg = self._load("config.json", clean, defaults)
        self.routes = self._load("routes.json", clean_routes, dict)
        self.last = self._load("state.json", _clean_state, dict)
        self.garden = self._load("planters.json", planters.clean_state, planters.blank_state)
        self.scan = self._load("scan.json", log.clean, log.blank)
        self.honey = self._load("honey.json", history.clean, list)
        self.marks = landmarks.Marks(self._load("landmarks.json", landmarks.unpack, dict), self.save_marks)

    def _path(self, name):
        return os.path.join(self.folder, name)

    def _load(self, name, cleaner, fallback):
        path = self._path(name)
        if not os.path.exists(path):
            return fallback()
        try:
            with open(path, encoding="utf-8") as fh:
                raw = json.load(fh)
            old = path + ".before-automatic"
            if name == "config.json" and outdated(raw) and not os.path.exists(old):
                shutil.copyfile(path, old)      # so nothing you had set is lost
            return cleaner(raw)
        except (OSError, ValueError):
            try:
                os.replace(path, path + ".damaged")
            except OSError:
                pass
            self.notes.append("%s could not be read. It was kept as %s.damaged and defaults "
                              "were loaded." % (name, name))
            return fallback()

    def save(self):
        write_json(self._path("config.json"), self.cfg)

    def save_routes(self):
        write_json(self._path("routes.json"), self.routes)

    def save_last(self):
        write_json(self._path("state.json"), self.last)

    def save_garden(self):
        write_json(self._path("planters.json"), self.garden)

    def save_honey(self):
        write_json(self._path("honey.json"), self.honey)

    def save_marks(self):
        write_json(self._path("landmarks.json"), landmarks.pack(self.marks.table))

    def save_scan(self):
        write_json(self._path("scan.json"), self.scan)

    def custom(self):
        return patterns.load_custom(self.pattern_dir)

    def models(self):
        return sorted(n for n in os.listdir(self.model_dir) if n.lower().endswith(".onnx"))

    def preset(self):
        cfg = copy.deepcopy(self.cfg)
        cfg["reports"].update(url="", ping="", enabled=False, remote=False, token="",
                              channel="", owner="")
        cfg["settings"]["private_server"] = ""
        cfg["relay"].update(role="Off", key="")
        return {"app": "diamond-bee", "config": cfg, "routes": self.routes}

    def export(self, path):
        write_json(path, self.preset())

    def import_(self, path):
        with open(path, encoding="utf-8") as fh:
            self.load_preset(json.load(fh))

    def load_preset(self, raw):
        if not isinstance(raw, dict) or raw.get("app") != "diamond-bee":
            raise ValueError("This is not a Diamond Bee preset")
        cfg, routes = clean(raw.get("config")), clean_routes(raw.get("routes"))
        cfg["reports"], cfg["relay"] = self.cfg["reports"], self.cfg["relay"]
        cfg["settings"]["private_server"] = self.cfg["settings"]["private_server"]
        self.cfg, self.routes = cfg, routes
        self.save()
        self.save_routes()


ROUTE_KEYS = {"w", "a", "s", "d", "space", "e", ",", ".", "i", "o"}


def clean_routes(raw):
    if not isinstance(raw, dict):
        raise ValueError("Bad routes")
    out = {}
    for name, r in raw.items():
        try:
            events = [[float(t), str(k), bool(d)] for t, k, d in r["events"]]
            speed, seconds = float(r["speed"]), float(r["seconds"])
        except (KeyError, TypeError, ValueError):
            continue
        times = [e[0] for e in events]
        if (events and times == sorted(times) and 0 <= times[0] and times[-1] <= seconds <= 900
                and 10 <= speed <= 100 and all(e[1] in ROUTE_KEYS for e in events)):
            out[str(name)[:80]] = {"events": events, "speed": speed, "seconds": seconds}
    return out


def _clean_state(raw):
    return {str(k): float(v) for k, v in raw.items()} if isinstance(raw, dict) else {}
