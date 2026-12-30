"""The way from an empty hive to the end of the game: what to buy, in which order, and what it takes.

Prices and materials: bsswiki.org, read in December 2026, unless a step says otherwise. The order was worked
out from the guides in GUIDES. The macro can gather and craft for it (see chores). It never buys, hatches or feeds.
"""
import re
from collections import namedtuple

from . import log

K, M, B, T = 10 ** 3, 10 ** 6, 10 ** 9, 10 ** 12
COLOURS = ["Blue", "Red", "White"]
STAGES = [("Start", 0, 10), ("Pro Shop", 10, 25), ("Mountain Top", 25, 35), ("Spirit Bear", 35, 45),
          ("Endgame", 45, 50)]

# honey for hive slots 26 to 50. The first 25 are free.
SLOTS = [3000000, 7750000, 14562500, 24057292, 37085938, 54774609, 78597363, 110474899, 152902986, 209117953,
         283309237, 380891931, 508855908, 676212647, 894566712, 1327768458, 2375844017, 4554611273, 9296140310,
         20132877003, 46154052716, 111775127496, 285456003884, 767503162196, 2169203229760]

# What the Blender makes one of. Five minutes each.
RECIPES = {
    "Red Extract": {"Royal Jelly": 10, "Strawberry": 50}, "Blue Extract": {"Royal Jelly": 10, "Blueberry": 50},
    "Enzymes": {"Royal Jelly": 10, "Pineapple": 50}, "Oil": {"Royal Jelly": 10, "Sunflower Seed": 50},
    "Glue": {"Royal Jelly": 10, "Gumdrops": 50}, "Tropical Drink": {"Coconut": 10, "Enzymes": 2, "Oil": 2},
    "Gumdrops": {"Pineapple": 3, "Strawberry": 3, "Blueberry": 3},
    "Moon Charm": {"Royal Jelly": 1, "Pineapple": 5, "Gumdrops": 5}, "Glitter": {"Moon Charm": 25, "Magic Bean": 1},
    "Star Jelly": {"Royal Jelly": 100, "Glitter": 3},
    "Purple Potion": {"Neonberry": 3, "Red Extract": 3, "Blue Extract": 3, "Glue": 3},
    "Super Smoothie": {"Neonberry": 3, "Star Jelly": 3, "Purple Potion": 3, "Tropical Drink": 6}}

# Where to get things. A field name at the front is where to gather.
FIELD_OF = {"Strawberry": "Strawberry", "Blueberry": "Bamboo", "Pineapple": "Pineapple Patch", "Sunflower Seed": "Sunflower"}
FROM = {
    "Strawberry": "Gather in Strawberry Field, or the Strawberry Dispenser",
    "Blueberry": "Gather in a blue field such as Bamboo, or the Blueberry Dispenser",
    "Pineapple": "Gather in Pineapple Patch", "Sunflower Seed": "Gather in Sunflower Field",
    "Royal Jelly": "Royal Jelly Shop: 250,000 honey, 10,000 more each time, up to 1M",
    "Blue Extract": "Bucko Bee's quests, or the Blender", "Red Extract": "Riley Bee's quests, or the Blender",
    "Oil": "Blender", "Enzymes": "Blender", "Gumdrops": "Blender",
    "Glue": "King Beetle and Tunnel Bear, the Glue Dispenser every 22 h, or the Blender",
    "Glitter": "Spirit Bear's quests, Memory Match, Windy Bee, the Coconut Crab, or the Blender",
    "Moon Charm": "Memory Match, planters and quests, or the Blender",
    "Stinger": "Vicious Bee at night, or the Stinger Shop behind the 20 bee gate for tickets",
    "Soft Wax": "Planters, Puffshrooms and quests", "Hard Wax": "Planters and quests", "Caustic Wax": "Planters and quests",
    "Swirled Wax": "Planters and quests", "Turpentine": "A rare drop from planters",
    "Purple Potion": "Blender", "Super Smoothie": "Blender",
    "Coconut": "Coconut Crab every 36 h, or the Coconut Dispenser",
    "Tropical Drink": "Coconut Crab every 36 h, or the Blender",
    "Star Jelly": "Quests and the Coconut Crab, or the Blender", "Spirit Petal": "Spirit Bear's 10th, 20th and 30th quest",
    "Diamond Egg": "Late quests of Black, Panda, Brown and Dapper Bear. Never hatch the first five",
    "Gold Egg": "Quests, or 100 tickets", "Treat": "10,000 honey each",
    "Tickets": "Quests, bosses and bugs", "Magic Bean": "Memory Match and quests",
    "Refreshing Vial": "Dapper Bear's quests, or the Nectar Condenser",
    "Comforting Vial": "Dapper Bear's quests, or the Nectar Condenser",
    "Invigorating Vial": "Dapper Bear's quests, or the Nectar Condenser",
    "Satisfying Vial": "Dapper Bear's quests, or the Nectar Condenser",
    "Motivating Vial": "Dapper Bear's quests, or the Nectar Condenser",
    "Jelly Beans": "Quests, planters and the Coconut Crab", "Neonberry": "Planters and quests"}

Step = namedtuple("Step", "id name kind stage bees honey items where why optional colour")


def _s(id, name, kind, stage, bees, honey, items, where, why="", optional=False, colour=""):
    return Step(id, name, kind, stage, bees, honey, items, where, why, optional, colour)


def _slots(first, last, stage, why):
    return _s("slot%d" % last, "Hive slots %d to %d" % (first, last) if first < last else "Hive slot %d" % last,
              "slots", stage, first - 1, 0, {}, "Mountain Top Shop", why)


def _hatch(count, stage, why):
    return _s("bees%d" % count, "%d bees" % count, "bees", stage, 0, 0, {}, "Basic Eggs from the shop, quest eggs", why)


STEPS = [
    # ---- 0 to 10 bees
    _hatch(5, 0, "Basic Eggs start at 1,000 honey. More bees beat more gear here."),
    _s("rake", "Rake", "gear", 0, 0, 800, {}, "Noob Shop"),
    _s("backpack", "Backpack", "gear", 0, 0, 5500, {}, "Noob Shop"),
    _s("boots1", "Basic Boots", "gear", 0, 0, 4400, {"Sunflower Seed": 3, "Blueberry": 3}, "Noob Shop"),
    _s("quests1", "Black, Mother and Panda Bear's quests", "quest", 0, 0, 0, {}, "Quests",
       "Their eggs, tickets and jelly are worth more than the honey. Keep at them all game long."),
    _s("vacuum", "Vacuum", "gear", 0, 0, 14000, {}, "Noob Shop", "Skip the Clippers and the Magnet."),
    _hatch(10, 0, "Opens the Pro Shop."),
    _s("belt1", "Belt Pocket", "gear", 0, 0, 14000, {"Sunflower Seed": 10}, "Noob Shop"),
    _s("canister", "Canister", "gear", 0, 0, 22000, {}, "Noob Shop"),
    _s("helmet", "Helmet", "gear", 0, 0, 30000, {"Pineapple": 5, "Moon Charm": 1}, "Noob Shop"),
    # ---- 10 to 25 bees
    _s("pulsar", "Pulsar", "gear", 1, 10, 125 * K, {}, "Pro Shop"),
    _s("compressor", "Compressor", "gear", 1, 10, 160 * K, {}, "Pro Shop"),
    _hatch(15, 1, "Opens the Royal Jelly Shop and the Badge Bearer's Guild with its Blender."),
    _s("port1", "Port-O-Hive", "gear", 1, 10, 1250 * K, {}, "Pro Shop", "Skip the Elite Barrel."),
    _s("guard_red", "Red Guard", "gear", 1, 10, 750 * K, {"Strawberry": 50, "Royal Jelly": 1, "Stinger": 1}, "Red HQ",
       "The HQ opens with 4 kinds of red bee."),
    _s("guard_blue", "Blue Guard", "gear", 1, 10, 1 * M, {"Blueberry": 50, "Royal Jelly": 1, "Moon Charm": 3}, "Blue HQ",
       "The HQ opens with 4 kinds of blue bee."),
    _s("sprinkler1", "Basic Sprinkler", "gear", 1, 15, 1111111, {}, "Badge Bearer's Guild", "Needs 10 Cadet badges."),
    _s("boots2", "Hiking Boots", "gear", 1, 10, 2200 * K, {"Blueberry": 50, "Strawberry": 50}, "Pro Shop"),
    _s("planter1", "Plastic Planter", "gear", 1, 15, 750 * K, {"Magic Bean": 3, "Soft Wax": 1}, "",
       "Planters bring nectar, wax and tickets while you do something else."),
    _hatch(20, 1, "Opens the Stinger Shop."),
    _s("hat1", "Propeller Hat", "gear", 1, 10, 2500 * K, {"Gumdrops": 25, "Pineapple": 100, "Moon Charm": 5}, "Pro Shop"),
    _s("parachute", "Parachute", "gear", 1, 10, 500 * K, {}, "Pro Shop",
       "Guides disagree. The Glider replaces it at 25 bees.", True),
    _s("wand", "Bubble Wand or Scythe", "gear", 1, 10, 3500 * K, {}, "Blue HQ or Red HQ",
       "Worth it if 25 bees is still far away.", True),
    _hatch(25, 1, "The first 25 slots are free, so fill them before anything dearer. One of each kind."),
    # ---- 25 to 35 bees
    _s("glider", "Glider", "gear", 2, 25, 5 * M, {}, "Mountain Top Shop"),
    _s("tabby", "Tabby Bee", "bees", 2, 25, 0, {"Tickets": 500}, "Ticket Tent",
       "Most guides put it first. It gets stronger the longer you have it, so buy it early."),
    _s("belt2", "Mondo Belt Bag", "gear", 2, 25, 12400 * K,
       {"Pineapple": 150, "Sunflower Seed": 150, "Stinger": 10, "Soft Wax": 1}, "Mountain Top Shop"),
    _s("boots3", "Beekeeper's Boots", "gear", 2, 25, 15 * M, {"Oil": 5, "Red Extract": 3, "Blue Extract": 3}, "Mountain Top Shop"),
    _s("mask1", "Beekeeper's Mask", "gear", 2, 25, 20 * M, {"Enzymes": 5, "Glue": 3, "Glitter": 1}, "Mountain Top Shop"),
    _s("sprinkler2", "Silver Soakers", "gear", 2, 25, 22222222, {}, "Badge Bearer's Guild", "Needs 10 Hotshot badges."),
    _s("planter2", "Candy Planter", "gear", 2, 25, 5 * M, {"Magic Bean": 5, "Gumdrops": 30, "Jelly Beans": 3, "Soft Wax": 5}, ""),
    _s("star1", "Bronze Star Amulet", "gear", 2, 25, 25 * M, {}, "Star Hall, on the Noob Shop",
       "Needs 5 kinds of gifted bee. Roll once and move on.", True),
    _slots(26, 33, 2, "Each costs less than the Porcelain Dipper, so they come first."),
    _s("dipper", "Porcelain Dipper", "gear", 2, 25, 150 * M, {}, "Mountain Top Shop", "Slot 34 would cost more than this."),
    _s("planter3", "Red and Blue Clay Planters", "gear", 2, 25, 20 * M,
       {"Magic Bean": 10, "Red Extract": 15, "Blue Extract": 15, "Soft Wax": 40}, "", "The price is for both."),
    _s("star2", "Silver Star Amulet", "gear", 2, 25, 50 * M, {}, "Star Hall, on the Noob Shop",
       "Needs 10 kinds of gifted bee. Roll once.", True),
    _s("photon", "Photon Bee", "bees", 2, 25, 0, {"Tickets": 500}, "Ticket Tent"),
    _slots(34, 35, 2, "35 bees open Spirit Bear, the Petal Shop and the Coconut Cave."),
    _s("port2", "Porcelain Port-O-Hive", "gear", 2, 25, 250 * M, {"Glitter": 3, "Soft Wax": 3, "Moon Charm": 10}, "Mountain Top Shop"),
    # ---- 35 to 45 bees
    _s("quests2", "Spirit Bear's quests", "quest", 3, 35, 0, {}, "Quests",
       "30 quests give all three Spirit Petals and most of the Glitter you need. Start at once."),
    _s("mask2", "Bubble Mask", "gear", 3, 35, 100 * M, {"Blueberry": 500, "Blue Extract": 50, "Oil": 25, "Glitter": 15}, "Blue HQ",
       "The best mask for a macro on a mixed or blue hive. Skip the Fire Mask."),
    _s("mask_honey", "Honey Mask", "gear", 3, 35, 100 * M, {"Treat": 9999, "Oil": 50, "Enzymes": 25, "Gold Egg": 5}, "Ace Shop",
       "Only if you play without a macro.", True),
    _s("guard1", "Cobalt Guard", "gear", 3, 35, 200 * M, {"Blue Extract": 100, "Stinger": 100, "Enzymes": 50, "Glitter": 25}, "Ace Shop",
       "Needs an Ace badge."),
    _s("vicious", "Vicious Bee", "bees", 3, 35, 0, {"Stinger": 250}, "Traded for Stingers"),
    _s("guard2", "Crimson Guard", "gear", 3, 35, 200 * M, {"Red Extract": 100, "Stinger": 100, "Oil": 50, "Glitter": 25}, "Ace Shop"),
    _s("sprinkler3", "Golden Gushers", "gear", 3, 35, 333333333, {}, "Badge Bearer's Guild", "Needs 10 Ace badges."),
    _s("belt_comb", "Honeycomb Belt", "gear", 3, 35, 75 * M, {"Enzymes": 50, "Glue": 50, "Oil": 25}, "Ace Shop",
       "Guides disagree. Three say buy it if you play without a macro, two say skip it.", True),
    _s("cobalt", "Cobalt Bee", "bees", 3, 35, 0, {"Tickets": 250}, "Ticket Tent"),
    _s("festive", "Festive Bee", "bees", 3, 35, 0, {"Tickets": 500}, "Ticket Tent"),
    _s("crimson", "Crimson Bee", "bees", 3, 35, 0, {"Tickets": 250}, "Ticket Tent"),
    _slots(36, 40, 3, "Whenever nothing else is close."),
    _s("sprinkler4", "Diamond Drenchers", "gear", 3, 35, 4444444444, {}, "Badge Bearer's Guild", "Needs 10 Master badges."),
    _s("planter4", "Tacky Planter", "gear", 3, 35, 50 * M,
       {"Magic Bean": 10, "Purple Potion": 1, "Hard Wax": 5, "Soft Wax": 20}, ""),
    _s("star3", "Gold Star Amulet", "gear", 3, 35, 250 * M, {}, "Star Hall, on the Noob Shop", "Needs 20 kinds of gifted bee.", True),
    _s("planter5", "Pesticide Planter", "gear", 3, 35, 750 * M,
       {"Magic Bean": 25, "Neonberry": 25, "Glue": 15, "Caustic Wax": 3, "Hard Wax": 10}, ""),
    _s("star4", "Diamond Star Amulet", "gear", 3, 35, 1 * B, {}, "Star Hall, on the Noob Shop",
       "Needs 30 kinds of gifted bee. It carries you to the Supreme one.", True),
    _s("mask3", "Diamond Mask", "gear", 3, 35, 5 * B,
       {"Diamond Egg": 5, "Blue Extract": 250, "Oil": 150, "Glitter": 100, "Comforting Vial": 1}, "End of the Cloud Obby",
       "Before the Petal Belt if you have the five eggs."),
    _s("belt3", "Petal Belt", "gear", 3, 35, 15 * B, {"Spirit Petal": 1, "Star Jelly": 25, "Glitter": 50, "Glue": 100}, "Petal Shop",
       "The first Spirit Petal goes here."),
    _s("bag3", "Coconut Canister", "gear", 3, 35, 25 * B,
       {"Coconut": 250, "Tropical Drink": 150, "Red Extract": 150, "Blue Extract": 150, "Refreshing Vial": 2}, "Coconut Cave",
       "Before the Clogs. The Coconut Crab must be beaten to get in: bees at level 10 to 12."),
    _s("windy", "Windy Bee", "bees", 3, 35, 0, {"Spirit Petal": 1}, "Wind Shrine",
       "The second petal. It can take many tries."),
    _s("boots4", "Coconut Clogs", "gear", 3, 35, 10 * B,
       {"Coconut": 150, "Tropical Drink": 50, "Glue": 100, "Oil": 100, "Refreshing Vial": 1}, "Coconut Cave"),
    _s("petal_wand", "Petal Wand", "gear", 3, 35, 1500 * M, {"Spirit Petal": 1, "Star Jelly": 10, "Glitter": 25, "Enzymes": 75}, "Petal Shop",
       "The third petal."),
    _slots(41, 42, 3, "A good place to stop for a while: every slot after this costs two to three times the last."),
    _s("gift40", "40 kinds of gifted bee", "bees", 3, 35, 0, {}, "Royal Jelly on spare bees, Star Treats on event bees",
       "The Supreme Star Amulet needs them. Never use jelly on a bee that is gifted."),
    _s("ssa", "Supreme Star Amulet", "gear", 3, 35, 10 * B, {}, "Star Hall, on the Noob Shop",
       "10 billion honey each roll. Keep the first good one for your colour: Pop Star for blue, Scorching Star for red, "
       "Gummy Star for white. A roll of 500 billion always gives two passives."),
    # ---- 45 to 50 bees
    _slots(43, 45, 4, "After the amulet."),
    _s("colour", "Change the hive to your colour", "bees", 4, 42, 0, {}, "See the Hive page",
       "Only now. The guides that cover it warn against choosing a colour before the amulet."),
    _slots(46, 48, 4, "Slots and mythic bees come before levels."),
    _s("saturator", "The Supreme Saturator", "gear", 4, 45, 55555555555, {}, "Badge Bearer's Guild", "Needs 10 Grandmaster badges."),
    _slots(49, 50, 4, "Before any tool that costs trillions."),
    _s("level15", "All bees at level 15", "level", 4, 50, 0, {}, "Treats, and gathering",
       "Then 17 or 18, and 20 at the very end. The Hive page shows what a level costs."),
    _s("mask_demon", "Demon Mask", "gear", 4, 45, 5 * B,
       {"Stinger": 500, "Red Extract": 250, "Enzymes": 150, "Glue": 100, "Invigorating Vial": 1}, "Hidden room past the Lava Obby",
       "For a red hive.", False, "Red"),
    _s("tide", "Tide Popper", "gear", 4, 50, 2500 * B,
       {"Blue Extract": 1500, "Stinger": 150, "Tropical Drink": 150, "Swirled Wax": 75, "Super Smoothie": 50, "Comforting Vial": 3},
       "Blue HQ", "Also needs 250 quests from a gifted Bucko Bee.", False, "Blue"),
    _s("scythe", "Dark Scythe", "gear", 4, 50, 2500 * B,
       {"Red Extract": 1500, "Stinger": 150, "Hard Wax": 100, "Caustic Wax": 50, "Super Smoothie": 50, "Invigorating Vial": 3},
       "Red HQ", "A red hive only works with it. Also needs 250 quests from a gifted Riley Bee.", False, "Red"),
    _s("belt4", "Coconut Belt", "gear", 4, 50, 7500 * B,
       {"Coconut": 500, "Tropical Drink": 1500, "Purple Potion": 200, "Hard Wax": 200, "Turpentine": 3, "Refreshing Vial": 3}, "Coconut Cave"),
    _s("mask_gummy", "Gummy Mask", "gear", 4, 45, 5 * B,
       {"Glue": 250, "Enzymes": 100, "Oil": 100, "Glitter": 100, "Satisfying Vial": 1}, "Gummy Bear's Lair",
       "The lair opens with the Goo Hotshot badge: 5 million goo.", False, "White"),
    _s("boots_gummy", "Gummy Boots", "gear", 4, 45, 100 * B,
       {"Glue": 500, "Glitter": 250, "Red Extract": 250, "Blue Extract": 250, "Satisfying Vial": 1, "Motivating Vial": 1},
       "Gummy Bear's Lair", "", False, "White"),
    _s("gummyballer", "Gummyballer", "gear", 4, 50, 10 * T,
       {"Glue": 1500, "Gumdrops": 2000, "Caustic Wax": 50, "Super Smoothie": 50, "Turpentine": 5, "Satisfying Vial": 3},
       "Gummy Bear's Lair", "A white hive only works with it.", False, "White"),
    _s("planter_blue", "Hydroponic Planter", "gear", 4, 50, 750 * B,
       {"Magic Bean": 75, "Blue Extract": 750, "Soft Wax": 500, "Caustic Wax": 25, "Turpentine": 1}, "", "", True, "Blue"),
    _s("planter_red", "Heat-Treated Planter", "gear", 4, 50, 750 * B,
       {"Magic Bean": 75, "Red Extract": 750, "Hard Wax": 150, "Swirled Wax": 25, "Turpentine": 1}, "", "", True, "Red"),
    _s("planter_petal", "Petal Planter", "gear", 4, 50, 5 * T,
       {"Magic Bean": 100, "Glitter": 100, "Soft Wax": 250, "Swirled Wax": 50, "Super Smoothie": 25}, "", "", True),
    _s("planter_plenty", "The Planter Of Plenty", "gear", 4, 50, 100 * T,
       {"Magic Bean": 500, "Super Smoothie": 100, "Swirled Wax": 100, "Caustic Wax": 100, "Turpentine": 25}, "",
       "After your colour's best tool.", True),
    _s("level20", "All bees at level 20", "level", 4, 50, 0, {}, "Treats, and gathering", "The end of the road."),
]
IDS = {s.id for s in STEPS}

# ---- the hive: (from how many bees, title, {bee: how many}, what fills the rest, level)
MIXED = [
    (0, "Until 25 bees", {}, "One of every kind. Keep anything gifted.", 5),
    (25, "25 to 35 bees", {"Music": 4, "Baby": 4, "Shocked": 2}, "One of every other kind.", 8),
    (35, "35 to 45 bees", {"Music": 5, "Baby": 4, "Shocked": 2}, "One of every other kind, until 40 kinds are gifted.", 10)]
FINAL = {
    "Blue": [("Right after the amulet", {"Bubble": 14, "Diamond": 5, "Music": 4, "Baby": 4}, 12),
             ("50 bees", {"Buoyant": 15, "Tadpole": 10, "Music": 4, "Baby": 4, "Diamond": 1}, 15),
             ("Level 17 and up", {"Buoyant": 16, "Tadpole": 9, "Diamond": 8, "Music": 3}, 17),
             ("Level 20", {"Buoyant": 15, "Diamond": 10, "Tadpole": 7, "Music": 3}, 20)],
    "Red": [("With the Dark Scythe", {"Precise": 11, "Spicy": 11, "Vector": 9, "Carpenter": 3, "Tadpole": 2, "Baby": 2, "Riley": 2}, 18)],
    "White": [("With the Gummyballer", {"Vector": 18, "Precise": 7, "Baby": 4}, 20)]}
REST = "One gifted bee of each other kind."
# What goes into each slot: (first, last, what, how). Worked out from the hives above.
BEE_BY_BEE = [
    (1, 5, "Whatever hatches", "Basic Eggs, 1,000 honey for the first and dearer every time."),
    (6, 10, "New kinds", "Basic Eggs, and the Silver Eggs of Black Bear's 6th and Panda Bear's 8th quest."),
    (11, 15, "New kinds", "Basic Eggs, and the Gold Eggs of Black Bear's 15th and Panda Bear's 12th quest."),
    (16, 20, "New kinds instead of doubles", "Basic Eggs. The Royal Jelly Shop is open now: use jelly on a double until it is a kind you lack."),
    (21, 25, "The last ordinary kinds", "Basic Eggs, and the Star Eggs of Mother Bear's 10th and Panda Bear's 22nd quest: each gives a kind you lack."),
    (26, 26, "Tabby Bee", "500 tickets. First, because it gets stronger with time."),
    (27, 32, "Music and Baby Bees, up to 4 of each", "Basic Eggs and Royal Jelly."),
    (33, 33, "Photon Bee", "500 tickets."),
    (34, 35, "Shocked Bees, 2 in all", "Basic Eggs and Royal Jelly. 35 bees open Spirit Bear."),
    (36, 36, "Vicious Bee", "250 Stingers."), (37, 37, "Cobalt Bee", "250 tickets."), (38, 38, "Festive Bee", "500 tickets."),
    (39, 39, "Crimson Bee", "250 tickets."), (40, 40, "Windy Bee", "A Spirit Petal at the Wind Shrine."),
    (41, 42, "Kinds you still lack", "Until 40 kinds are gifted. Then roll the Supreme Star Amulet."),
    (43, 50, "Bees of your colour", "The last hives on this page. Swap the doubles of other colours first.")]
GIFTING = [
    ("Tabby, Photon, Cobalt, Crimson, Festive, Vicious and Windy", "Star Treat: always works, and jelly cannot gift them"),
    ("Music and Baby", "First of the ordinary ones: you keep them to the end"),
    ("Every other ordinary kind", "Royal Jelly on a double: 1 in 250. Star Jelly: always gifted, random kind"),
    ("A kind you do not have", "Star Egg"),
    ("With plain Treats", "Do not plan on it: 1 in 8,000 to 1 in 24,000 each")]

# The quests worth aiming for: bear, what opens it, [(number, quest, reward)]
QUESTS = [
    ("Black Bear", "Open from the start", [(6, "Variety Fetcher", "Silver Egg"), (15, "Red + Blue = Gold", "Gold Egg"),
        (35, "Quest Of Legends", "Diamond Egg"), (55, "Bee A Star", "Star Jelly"), (60, "Bubble Trouble", "Star Jelly"),
        (65, "Pollen Fetcher 6", "Star Jelly"), (70, "Getting Stumped", "Gifted Silver Egg"), (75, "Myth In The Making", "Mythic Egg")]),
    ("Mother Bear", "Open from the start", [(10, "Seven To Seven", "Star Egg"), (14, "The Family Final", "Star Treat")]),
    ("Panda Bear", "5 bees", [(8, "Final Showdown", "Silver Egg"), (12, "The REAL Final Showdown", "Gold Egg"),
        (17, "Colossal Combat", "Diamond Egg"), (22, "Royal Rumble", "Star Egg"), (27, "Ultimate Ant Annihilation 5", "Star Treat")]),
    ("Science Bear", "10 bees", [(21, "Limits of Language", "Translator"), (26, "Beesperanto", "Translator"),
        (31, "Epistemological Endeavor", "Translator")]),
    ("Dapper Bear", "10 bees, the Propeller Hat and the Hiking Boots", [(5, "Means of Mutation", "Satisfying Vial, Star Jelly"),
        (6, "Creative Comforts", "Comforting Vial, for the Diamond Mask"), (7, "Keeping It Chromatic", "Refreshing Vial, for the Coconut Canister"),
        (8, "Wandering Ambition", "Motivating Vial"), (9, "Unintended Intimidation", "Invigorating Vial"),
        (10, "The Long Haul", "Diamond Egg, Star Jelly, Comforting Vial"), (14, "Solitarily Steadfast", "Refreshing Vial"),
        (15, "More Than Myth", "Mythic Egg")]),
    ("Brown and Polar Bear, Honey Bee", "Polar Bear and Honey Bee: 15 bees", []),
    ("Bucko Bee", "4 kinds of blue bee and a Translator", [(250, "Quests from a gifted Bucko Bee", "Opens the Tide Popper")]),
    ("Riley Bee", "15 bees, 4 kinds of red bee and a Translator", [(250, "Quests from a gifted Riley Bee", "Opens the Dark Scythe")]),
    ("Spirit Bear", "35 bees", [(10, "Sway Away", "Spirit Petal, for the Petal Belt"), (20, "Tickle The Wind", "Spirit Petal, for Windy Bee"),
        (30, "Spring Out Of The Mountain", "Spirit Petal, for the Petal Wand")])]
QUEST_WHY = {
    "Brown and Polar Bear, Honey Bee": "These repeat for ever. Take them whenever they fit the field you are in.",
    "Science Bear": "Each Translator lets you take quests from one bee: Bucko and Riley first.",
    "Spirit Bear": "All 30 together give about 150 Glitter, 2,000 Royal Jelly and 39 Star Jelly. Start the moment you have 35 bees.",
    "Black Bear": "Keep the Diamond Egg for the Diamond Mask."}
MUTATIONS = [("Diamond", "Convert Amount"), ("Buoyant, Bear, Tabby, Festive", "Ability Rate"),
             ("Tadpole, Music and most others", "Movespeed"), ("Buoyant", "never Convert Amount")]
BOND = [0, 10, 50, 250, 1000, 5000, 20000, 80000, 350000, 800000, 2 * M, 4 * M, 8 * M, 15 * M, 30 * M, 150 * M,
        600 * M, 2500 * M, 10 * B, 25 * B]          # to reach level 1, 2, 3 ... 20
RULES = [
    "Never use Royal Jelly on a gifted bee: it usually loses the gift.",
    "Never hatch the first five Diamond Eggs. They are for the Diamond Mask.",
    "Do not feed fruit to make bees gifted. It is needed for extracts, oil and enzymes.",
    "A Star Treat always gifts a bee. Buy them once you have the event bees.",
    "Puppy Bee comes last, once you can gift it at once.",
    "Save Bitterberries until the hive has its colour. One in 1,000 mutates a bee, and Royal Jelly removes it again.",
    "A bee in the wrong place needs a Slot-Swapper, not a new roll.",
    "Stay mixed until the Supreme Star Amulet."]

GUIDES = [      # name, address, how much weight it got
    ("CIX Gaming: gear progression", "https://cixgaming.com/articles/bee-swarm-gear-progression/", "main"),
    ("CIX Gaming: mixed hive", "https://cixgaming.com/articles/bee-swarm-best-mixed-hive/", "main"),
    ("CIX Gaming: blue hive", "https://cixgaming.com/articles/bee-swarm-best-blue-hive/", "main"),
    ("Output Lag: best hive by stage", "https://outputlag.com/guides/bee-swarm-best-hive-by-stage/", "main"),
    ("beeswarmsimulator.app: progression", "https://beeswarmsimulator.app/guides/progression/", "main"),
    ("BSS Calculators: progression", "https://beeswarmsimulatorcalculator.net/guides/progression-guide-2026", "second"),
    ("BSS Calculators: early game", "https://beeswarmsimulatorcalculator.net/guides/early-game-progression-2026", "second"),
    ("Summary of the video My Final Guide", "https://youtubesummary.com/summary/LsuM5kq_xb4", "second"),
    ("Roonby: noob to pro", "https://roonby.com/2025/11/19/bee-swarm-simulator-progression-guide-what-to-do-noob-to-pro/", "second"),
    ("Rosenberry Rooms: item order", "https://www.rosenberryrooms.com/bee-swarm-simulator-item-order-guide/", "second"),
    ("Fans First Booyah: mid game", "https://ffbooyah.com/2026/01/11/bee-swarm-simulator-mid-game-guide-2026-best-progression-tips-hive-setup-gear-order/", "second"),
    ("Of Zen and Computing: progression", "https://www.ofzenandcomputing.com/bee-swarm-simulator-progression-guide/", "low"),
    ("Of Zen and Computing: item order", "https://www.ofzenandcomputing.com/bee-swarm-simulator-item-order-guide/", "low"),
    ("Rosenberry Rooms: hive progression", "https://www.rosenberryrooms.com/bee-swarm-simulator-hive-progression-guide/", "low"),
    ("bee-swarm-simulator.wiki: best gear", "https://www.bee-swarm-simulator.wiki/items/bee-swarm-simulator-best-gear", "low"),
]


def clean_done(raw):
    """The steps ticked off and other things owned, without anything unknown."""
    return [i for i in NAMES if i in raw] if isinstance(raw, list) else []


TENT = "Ticket Tent"
# Codes that lists still called working on December 30, 2026 (beeswarmsimulator.app). One the game refuses costs nothing.
CODES = ("38217, Bopmaster, Connoisseur, Crawlers, Roof, Wax, Nectar, BeesBuzz123, ThreeBeeVee, FOURtunate, 15MMembers, "
         "ClubBean, GumdropsForScience")


def codes(text):
    """The codes in a list written by hand: letters and digits only, each once."""
    return list(dict.fromkeys(c for c in re.split(r"[,;\s]+", text) if re.fullmatch(r"[A-Za-z0-9]{3,24}", c)))


def next_event_bee(cfg):
    """The event bee to save tickets for: the plan's order, but the bee of your colour before the other one.

    Puppy Bee is left out: it is worth it only once you can gift it at once.
    """
    first = {"Blue": "cobalt", "Red": "crimson"}.get(cfg["progress"]["colour"])
    found = [s for s in STEPS if s.where == TENT and set(s.items) == {"Tickets"}]
    found.sort(key=lambda s: (s.bees, s.id != first if s.bees >= 35 else False))
    return next((s for s in found if s.id not in cfg["progress_done"] and cfg["settings"]["bees"] >= s.bees), None)


# What you can wear or own, by kind: each group is better than the ones before it. Things in one group are equals.
GEAR = [
    ("Tool", ["scooper"], ["rake"], ["clippers"], ["magnet"], ["vacuum"], ["super_scooper"], ["pulsar"], ["electro_magnet"],
     ["scissors"], ["honey_dipper"], ["wand", "bubble_wand", "red_scythe"], ["sticker_seeker"], ["golden_rake"], ["spark_staff"],
     ["dipper"], ["petal_wand"], ["tide", "scythe", "gummyballer"]),
    ("Backpack", ["pouch"], ["jar"], ["backpack"], ["canister"], ["mega_jug"], ["compressor"], ["elite_barrel"], ["port1"],
     ["port_blue", "port_red"], ["port2"], ["bag3"]),
    ("Mask or hat", ["goggles", "bbm", "mondo_bbm"], ["helmet"], ["hat1"], ["mask1"], ["mask_fire", "mask2", "mask_honey"],
     ["mask3", "mask_demon", "mask_gummy"]),
    ("Boots", ["boots1"], ["boots2"], ["boots3"], ["boots4"], ["boots_gummy"]),
    ("Belt", ["belt1"], ["belt_bag"], ["belt2"], ["belt_comb"], ["belt3"], ["belt4"]),
    ("Left guard", ["bomber", "looker"], ["guard_red"], ["elite_red"], ["riley"], ["guard2"]),
    ("Right guard", ["brave", "hasty"], ["guard_blue"], ["elite_blue"], ["bucko"], ["guard1"]),
    ("Glider", ["parachute"], ["glider"]),
    ("Sprinkler", ["sprinkler1"], ["sprinkler2"], ["sprinkler3"], ["sprinkler4"], ["saturator"]),
    ("Best planter", ["paper", "ticket_planter", "festive_planter", "sticker_planter"], ["planter1"], ["planter2"], ["clay_red", "clay_blue", "planter3"],
     ["planter4"], ["planter5"], ["planter_blue", "planter_red", "planter_petal", "planter_plenty"]),
    ("Star amulet", ["star1"], ["star2"], ["star3"], ["star4"], ["ssa"])]
# Things you can own that the plan never tells you to buy: name, and the stage of the game they belong to.
OTHER = {
    "scooper": ("Scooper", 0), "clippers": ("Clippers", 0), "magnet": ("Magnet", 0), "super_scooper": ("Super-Scooper", 1),
    "electro_magnet": ("Electro-Magnet", 1), "scissors": ("Scissors", 1), "honey_dipper": ("Honey Dipper", 1),
    "bubble_wand": ("Bubble Wand", 1), "red_scythe": ("Scythe", 1), "sticker_seeker": ("Sticker-Seeker", 1),
    "golden_rake": ("Golden Rake", 2), "spark_staff": ("Spark Staff", 2),
    "pouch": ("Pouch", 0), "jar": ("Jar", 0), "mega_jug": ("Mega-Jug", 1), "elite_barrel": ("Elite Barrel", 1),
    "port_blue": ("Blue Port-O-Hive", 1), "port_red": ("Red Port-O-Hive", 1),
    "goggles": ("Strange Goggles (no longer sold)", 0), "bbm": ("B.B.M. Mask (retired)", 0),
    "mondo_bbm": ("Mondo B.B.M. Mask (retired)", 0), "mask_fire": ("Fire Mask", 3), "belt_bag": ("Belt Bag", 1),
    "bomber": ("Bomber Guard", 1), "looker": ("Looker Guard", 1), "elite_red": ("Elite Red Guard", 1), "riley": ("Riley Guard", 1),
    "brave": ("Brave Guard", 1), "hasty": ("Hasty Guard", 1), "elite_blue": ("Elite Blue Guard", 1), "bucko": ("Bucko Guard", 1),
    "paper": ("Paper Planter", 0), "ticket_planter": ("Ticket Planter", 0), "festive_planter": ("Festive Planter", 0),
    "sticker_planter": ("Sticker Planter", 0), "clay_red": ("Red Clay Planter", 2), "clay_blue": ("Blue Clay Planter", 2)}
PROVES = {"ssa": ["gift40"], "bubble_wand": ["wand"], "red_scythe": ["wand"]}     # you cannot have the first without the second
NAMES = dict({s.id: s.name for s in STEPS}, **{i: name for i, (name, _) in OTHER.items()})
STAGE_OF = dict({s.id: s.stage for s in STEPS}, **{i: stage for i, (_, stage) in OTHER.items()})


def _family(kind):
    return next((groups for name, *groups in GEAR if name == kind), None)


def best_gear(done):
    """{kind: the best thing ticked off}, '' for nothing yet."""
    out = {}
    for kind, *groups in GEAR:
        have = [c for group in groups for c in group if c in done]
        out[kind] = have[-1] if have else ""
    return out


def set_gear(done, kind, choice):
    """The steps ticked off once `choice` is the best thing of its kind that you own. None when there is no such thing."""
    groups = _family(kind)
    if groups is None or choice and not any(choice in g for g in groups):
        return None
    have = set(done) - {c for g in groups for c in g}
    for group in groups if choice else ():
        if choice in group:
            have.add(choice)
            break
        have.update(c for c in group if c in IDS)       # only what the plan asks for: you may have skipped the rest
    have.update(PROVES.get(choice, ()))
    if STAGE_OF.get(choice, 0) >= 2:
        have.add("quests1")             # long past the first quests
    return clean_done(list(have))


def quest_place(quest):
    """(bear, which one of the bear's quests this is) for a quest from the log; None when it cannot be told."""
    name = quest["name"]
    number = re.search(r"\((\d+)\)\s*$", name)
    for bear, _, goals in QUESTS:
        for n, goal, _ in goals:
            if quest["giver"] in ("", bear) and log.plain(goal) == log.plain(name):
                return bear, n
        if number and quest["giver"] == bear:
            return bear, int(number[1])
    return None


def places(scan):
    """{bear: the number of the quest you are on}"""
    return dict(filter(None, map(quest_place, (scan or {}).get("quests", ()))))


def least_bees(scan):
    """How many bees your open quests prove you have."""
    givers = {q["giver"] for q in (scan or {}).get("quests", ())
              if not q["name"].startswith(q["giver"] + "'s")}        # an event quest, which may open earlier
    return max([n for bear, n in (("Spirit Bear", 35), ("Riley Bee", 15), ("Polar Bear", 15), ("Honey Bee", 15),
                                  ("Science Bear", 10), ("Dapper Bear", 10), ("Panda Bear", 5)) if bear in givers], default=0)


def cost(step, bees):
    """Honey a step still takes. Slots you already have cost nothing."""
    if step.kind == "slots":
        last = int(step.id[4:])
        first = step.bees + 1
        return sum(SLOTS[n - 26] for n in range(max(first, bees + 1), last + 1))
    return step.honey


def is_done(step, bees, done):
    if step.kind == "slots":
        return bees >= int(step.id[4:])
    if step.id.startswith("bees"):
        return bees >= int(step.id[4:])
    return step.id in done


def raw(items):
    """What to collect for these items when the Blender makes everything it can."""
    out = {}
    for name, count in items.items():
        parts = {n: c * count for n, c in RECIPES[name].items()} if name in RECIPES else None
        for n, c in (raw(parts) if parts else {name: count}).items():
            out[n] = out.get(n, 0) + c
    return out


def ahead(cfg):
    """(steps shown, steps left, the next ones to save up for)"""
    bees, done, set_ = cfg["settings"]["bees"], set(cfg["progress_done"]), cfg["progress"]
    steps = [s for s in STEPS if s.colour in ("", set_["colour"]) and (set_["extras"] or not s.optional or s.id in done)]
    left = [s for s in steps if not is_done(s, bees, done)]
    return steps, left, [s for s in left if not s.optional and s.bees <= bees][:set_["ahead"]]


def needs(steps):
    need = {}
    for s in steps:
        for name, count in s.items.items():
            need[name] = need.get(name, 0) + count
    return need


def chores(cfg, have):
    """What the macro can do for the next steps: ([(item, how many the Blender can make now)], {fruit: how many are missing}).

    have(item) is how many there are. What a step needs itself is set aside before anything is cooked from it.
    """
    stock, makes, picks = {}, [], {}

    def take(name, count):
        stock.setdefault(name, have(name))
        used = min(stock[name], count)
        stock[name] -= used
        return count - used

    def want(name, count):
        if name not in RECIPES:
            picks[name] = picks.get(name, 0) + count
            return
        parts = RECIPES[name]
        for part in parts:
            stock.setdefault(part, have(part))
        now = min([count] + [stock[part] // per for part, per in parts.items()])
        if now:
            makes.append((name, now))
        for part, per in parts.items():
            missing = take(part, per * count)
            if missing:
                want(part, missing)

    short = {name: take(name, count) for name, count in needs(ahead(cfg)[2]).items()}
    for name, count in short.items():
        if count:
            want(name, count)
    return makes, picks


def view(cfg, scan=None):
    """Everything the Auto Progression tab shows."""
    bees, done = cfg["settings"]["bees"], set(cfg["progress_done"])
    colour = cfg["progress"]["colour"]
    steps, _, soon = ahead(cfg)
    need = needs(soon)
    basic = raw(need)
    at, best = places(scan), best_gear(done)
    after = "colour" in done or "ssa" in done
    hives = [dict(title=t, bees=b, rest=rest, level=lv, now=not after and bees >= n and (i + 1 == len(MIXED) or bees < MIXED[i + 1][0]))
             for i, (n, t, b, rest, lv) in enumerate(MIXED)]
    hives += [dict(title=t, bees=b, rest=REST, level=lv, now=after and (i == 0 if bees < 50 else i == min(1, len(FINAL[colour]) - 1)))
              for i, (t, b, lv) in enumerate(FINAL[colour])]
    return {
        # "Bubble Wand or Scythe" is one step of the plan but two things to own, so it shows only until you say which.
        "gear": [dict(kind=kind, best=best[kind], choices=[[c, NAMES[c]] for g in groups for c in g if c != "wand" or c == best[kind]])
                 for kind, *groups in GEAR],
        "bees": bees, "stages": [s[0] for s in STAGES],
        "steps": [dict(s._asdict(), honey=cost(s, bees), done=is_done(s, bees, done), auto=s.kind == "slots" or s.id.startswith("bees"),
                       locked=s.bees > bees) for s in steps],
        "next": soon[0].id if soon else None, "soon": [s.id for s in soon],
        "honey": sum(cost(s, bees) for s in soon),
        "need": [{"name": n, "count": c, "where": FROM.get(n, "")} for n, c in need.items()],
        "raw": [{"name": n, "count": c, "where": FROM.get(n, ""), "field": FIELD_OF.get(n, "")}
                for n, c in sorted(basic.items(), key=lambda p: -p[1])] if any(n in RECIPES for n in need) else [],
        "by_bee": [dict(first=a, last=b, what=w, how=h, now=a <= bees + 1 <= b) for a, b, w, h in BEE_BY_BEE],
        "gifting": GIFTING, "quests": [dict(bear=b, opens=o, why=QUEST_WHY.get(b, ""), goals=g, at=at.get(b, 0)) for b, o, g in QUESTS],
        "hives": hives, "mutations": MUTATIONS, "rules": RULES, "bond": BOND, "guides": GUIDES}
