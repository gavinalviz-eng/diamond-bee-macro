# Planter and nectar build plan

How Diamond Bee Macro manages planters and nectar goals, compared with Revolution Macro's
planter system. The first version is built: see the **Nectar** page. It has been tested
against a simulated game only, not in Roblox.

**Where the facts come from.** Revolution's behaviour is taken from its public
[Planter Timeline](https://revolutionmacro.com/docs/planters/planter-timeline/) and
[Set Up Auto Planters](https://revolutionmacro.com/docs/planters/set-up-auto-planters/)
pages, both last updated 31 July 2026. Its app was not opened or decompiled. Game facts are
from the Bee Swarm Simulator Wiki, read in December 2026. Anything marked **unconfirmed**
is an assumption.

## 1. Features compared

**Built** works in simulation. **Different** reaches the same result another way.
**Planned** is not built. **No** cannot be copied; section 6 says why.

| Revolution Macro | Diamond Bee Macro | State |
| --- | --- | --- |
| Welcome screen: Automatic or Manual | The Nectar page chooses for you; the Planters page holds fixed trips. No welcome screen | Different |
| Choose Your Planters checklist | **My planters**: a switch for each of 14 planters, saved at once | Built |
| Choose Your Nectar Goals | **Goals**: a 0 to 100% slider for each of 5 nectars | Built |
| Drag goals into priority order | Up and down buttons | Different |
| Turn off fields for one planter | Field buttons under each owned planter | Built |
| Turn off a field for all planters | **Fields it may use** | Built |
| Fields grouped by nectar | One list; the nectar shows when you point at a field | Different |
| Harvest Automatic | Stops growing once the goal would be met | Built |
| Harvest Fully Grown | Same | Built |
| Minimum and Maximum Hours | Harvest: Between. The longest time sets the harvest; the shortest is only checked against it | Partly built |
| Build Nectars, usually 3 | **Goals to build at once**, 1 to 3 | Built |
| Maintain Nectars, usually 0 | **Goals to top up**, 0 to 2; the two add to 3 at most | Built |
| Three cycles | Three cycles with progress and time left | Built |
| Harvest interrupts gathering | **Leave gathering to harvest**, one switch for all cycles | Built |
| Named errors when a goal cannot be met | Start is refused, with the missing planter, route or setting named | Built |
| Skips a clashing planter or field | One of each planter and one planter per field, always | Built |
| Clear Schedule | Clear, for each cycle | Built |
| Refresh Schedule | Not needed: the next planter is chosen when a cycle is free | Different |
| Timeline with draggable tracks, snapping and 12, 24 or 48 hour views | **Timeline**: draggable, snaps to 15 minutes, each row repeats. The view fits the longest row | Partly built |
| Clock and Timer modes with a movable cursor | None | Planned |
| Glitter on a planter | None | Planned |
| Failure badge on a cycle | Failures are in the Activity log only | Planned |
| Reads nectar levels from the screen | Optional: from the height of the colour in each buff icon. Tested on drawn icons only | Partly built |
| Their artwork and trained models | Own layout, no artwork | No |

One addition: **Monthly wax** fits in the 17 planter and field pairs that give a Caustic or
Swirled Wax once a month.

## 2. Data

### Entered for each planter

| Field | Values | Default | Use |
| --- | --- | --- | --- |
| Owned | on, off | off | Only owned planters are chosen |
| Hotbar slot | 1 to 7 | 7 | The key that places it |
| Fields not allowed | any of 17 fields | none | Never plants it there |

There is no goal per planter. A planter's part of a goal comes from its bonus for that
nectar and the fields you allow. Percentages for each planter or field are not built,
because Revolution's public pages describe goals for each nectar only.

### Built in for each planter

Growing time, single use or not, nectar bonuses, and the fields where it grows faster.

| Planter | Hours | Nectar bonus |
| --- | --- | --- |
| Paper (single use) | 1 | All x0.75 |
| Ticket (single use) | 2 | All x2 |
| Sticker (single use) | 3 | All x2 |
| Festive (single use) | 4 | All x3 |
| Plastic | 2 | None |
| Candy | 4 | Motivating x1.2 |
| Red Clay | 6 | Invigorating, Satisfying x1.2 |
| Blue Clay | 6 | Refreshing, Comforting x1.2 |
| Tacky | 8 | Satisfying, Comforting x1.25 |
| Pesticide | 10 | Satisfying, Motivating x1.3 |
| Heat-Treated | 12 | Invigorating, Motivating x1.4 |
| Hydroponic | 12 | Refreshing, Comforting x1.4 |
| Petal | 14 | Comforting, Satisfying x1.5 |
| Planter Of Plenty | 16 | All x1.5 |

### Fields for each nectar

| Nectar | Fields |
| --- | --- |
| Comforting | Dandelion, Bamboo, Pine Tree |
| Motivating | Mushroom, Spider, Stump, Rose |
| Satisfying | Sunflower, Pineapple Patch, Pumpkin |
| Refreshing | Blue Flower, Strawberry, Coconut |
| Invigorating | Clover, Cactus, Mountain Top, Pepper Patch |

### Saved between sessions

| File | Holds |
| --- | --- |
| `data/config.json`, under `planner` | Checklist, slots, goals and their order, timing, fields not allowed, timeline |
| `data/planters.json` | Three cycles (planter, field, hours grown, harvest time), nectar levels, field wear, wax dates |

## 3. Checklist and goal setting

1. **Setup:** choose your hive slot. Every field has a built-in path to a planter spot.
2. **Nectar > My planters:** switch on each planter you own. Its slot and fields appear
   underneath. Unusual fields can be left alone; all are allowed at first.
3. **Goals:** move the sliders and put the most important nectar on top. 0% is off. The
   first four start at 60% and Invigorating starts off.
4. **Timing:** choose when to harvest. Anything but Fully grown needs the game's **Yes**
   button, set on the Setup page, because the game asks before an early harvest.
5. **Progress:** press **Correct** beside each nectar and type what the game shows. If
   planters are already down, press **Already planted**.
6. Turn on **Use nectar goals** and press Start.

Every change saves at once. A value that is not allowed goes back to the saved one and says
so. Levels and cycles can only be corrected while the macro is stopped.

In the Progress bars, the solid part is the level now, the faint part is what the growing
planters will add, and the line is the goal.

## 4. Tracking and choosing

**Level.** 100% is 24 hours of nectar. It runs down in real time, also while you are offline.

`level now = saved level - hours since then / 24`

**Growth.** Planters grow only while you are in the game. The macro counts only its own
running time, so if you play without it, planters are ready earlier than shown.

**Harvest.** Added to the level, up to 100%:

`gain = share grown x planter's normal hours x nectar bonus / 24`

This assumes an hour of growth gives an hour of nectar (**unconfirmed**).

**Field wear.** A harvest wears a field for the hours grown plus one, up to 48. Wear runs
down in real time and makes that field a weaker choice. How strongly is **unconfirmed**.

**Choosing**, each time a cycle is free:

1. With Monthly wax on, take a wax pair that is due, whatever the goals say.
2. Add what is growing to each level. Go down your order and keep the first few nectars
   under their goal (Goals to build at once).
3. Then the lowest nectars already at their goal (Goals to top up).
4. For the first of these with a free planter and field, take the pair giving the most
   nectar per hour after wear. Every field has a built-in route.
5. Set the harvest time from the Harvest setting. Automatic waits at least one hour.

Harvesting comes before planting, and both come before other trips and gathering.

**Example.** Comforting is at 50% with a goal of 60%, and you own a Petal planter. In Bamboo
it takes 14 hours to grow fully and gives 87.5%. Automatic mode harvests after 1.6 hours,
for the missing 10%.

## 5. What to build next

| Step | Done when |
| --- | --- |
| 1. Check one full cycle in Roblox | A planter is planted, harvested and collected, and the real gain is written down |
| 2. Correct the gain and wear formulas | Predicted and real levels differ by less than 5 points over three harvests |
| 3. Check icon reading in Roblox | Read and real levels differ by less than 5 points. Built, but tried on drawn icons only |
| 4. Check that a planter was really placed | A failed planting is tried again and shows a mark on the cycle |
| 5. Glitter per planter | It is used once after planting, only where switched on |

Step 1 comes first because everything after it depends on the real numbers.

## 6. What cannot be copied, and why

| Feature | Why | Instead |
| --- | --- | --- |
| Trained detection models, icons and artwork | They belong to Revolution | Own page and own detection |
| Their exact scheduling | The method is not published | The rules in section 4 |
| Their way of reading nectar | A help page shows that it reads the screen, but not how | Own reader, or correct by hand |
| Exact nectar for each harvest | The game does not publish it | An estimate you can correct |
| Growth while the macro is off | The macro cannot see playtime it was not running for | Clear the cycle and mark it again |
| Working with no routes recorded | Built in, from Natro Macro (GPL-3) | Record a field yourself and that is used instead |

## 7. Known limits

- It does not check that a planter was placed or harvested. If one fails, its cycle is wrong
  until you clear it.
- Two owned planters can be given the same hotbar slot. Nothing warns you.
- Single-use planters are chosen again as long as they are ticked, even when you run out.
- **Already planted** starts a planter at 0% grown.
- Using the same planter on both the Planters and Nectar pages will confuse both.
- Roblox's rules prohibit tools that play for you, so using this could cost you the account.
