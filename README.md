# Diamond Bee Macro

A Bee Swarm Simulator macro for Windows. It watches the screen and presses keys.
It does not read Roblox's memory, inject anything, or change game files.

**Account risk:** Roblox's rules prohibit tools that play for you. Using any macro
could get an account warned or banned.

## Download

### [⬇ Download Diamond Bee Macro (.exe)](https://github.com/gavinalviz-eng/diamond-bee-macro/releases/latest/download/Diamond.Bee.Macro.exe)

There is nothing to install: put the file in a folder of its own and open it. It needs no Python. Settings are
kept in a `data` folder next to it. AI token detection needs the Python version below, not the .exe.

## What you need

| For | Needs |
| --- | --- |
| Everything except seeing tokens | Windows, Python 3.8 or newer, and Edge (or Chrome) |
| Seeing tokens (AI detection) | Python 3.11 or newer, `Install AI add-on.bat`, and a trained `.onnx` model |

No model is included, and general YOLO models do not know Bee Swarm's tokens. Without one the
macro follows its patterns and collects the tokens it happens to walk over.

## Start

Double-click `Start Diamond Bee.bat`. The page opens in its own window. Closing that
window stops the macro. The page can only be opened on this computer.

F1 start, F2 pause, F3 stop, F6 confirm a point or a recording. Settings from before the automatic reading are kept in
`data/config.json.before-automatic`. If you click another
window, the macro lets go of every key and waits.

## Finding your way

| Tab | What is there |
| --- | --- |
| Gather | Fields, Boosts, Settings, Tokens, AI detection |
| Collect | Dispensers, Beesmas, Bug run, Quests, Memory Match, Machines, Bosses |
| Planters | Goals, My planters, Timeline, Settings, Fixed trips |
| Auto Progression | Plan, Materials, Hive, Quests, Guides |
| Status | Overview, Quests and items |
| Tools | Roll bees, Amulets, Robo Bear, Server hop, Read a bee |
| Settings | Game, Joining, Discord, What it sees, Routes, Presets |

Each line has a switch and a pencil for its settings. **+** adds one. Settings you rarely need are under
**More options**, and the search button at the top right finds any of them by name.

## First-time setup (about one field)

1. In Roblox: use Camera Mode "Classic", keep the window the same size every time,
   and turn HDR off in Windows.
2. In Windows: set the display scale to 100%.
3. **Settings, Game:** enter your walk speed with no speed buffs, and enter **Bees in your hive**. **Your hive slot**
   finds itself: on the first trip of a run the macro walks to the red cannon, works the slot out from the distance, and
   remembers it until you stop. The one in Settings (1 is next to the cannon, 6 is furthest) is only the fallback.
4. **Settings, What it sees:** with Roblox open, press the button. The top bar should be found and the backpack read.
5. **Gather, Fields:** press **+** and choose a field. The pencil opens its pattern and size.
6. **Settings, Routes:** nothing to record. Pick a built-in path, press **Test**, and watch it once.
   A path that ends in **> Hive** starts from where you stand, without a reset. Test the path to that field first.
7. **Gather, Tokens:** the 15 main tokens for your **Hive colour** (Blue, Red or Mixed) are listed, and **+** has more. Drag the important ones up. Open **Duped token** to
   order the duped ones. The order counts once AI detection is on with a model.
8. Empty your backpack, then press F1. At your hive it zooms out, looks at your backpack and balloon, and makes
   honey if there is any. Anywhere else it resets first. Then it goes to your fields or whatever else is due.

Haste, Bear Morph and the other speed buffs are read from the buff bar about five times a second, and every walk gets
longer or shorter in time to match.

## Joining your private server

In **Settings, Joining**, paste your private server's link. **Join and claim a hive** goes there straight
away. With **Join when Roblox is closed** on, pressing Start does the same when Roblox is not open. It takes your
hive slot, or the first free one, and remembers which. Sign in to Roblox yourself first. If Roblox is open on
its home screen, use the button. An empty link joins a public server.

## Auto Progression

Pick the best gear you own; everything before it counts as had. Then turn on **Auto Progression** and press Start. It
counts the bees in your hive (your own number stays when it is not sure), redeems promo codes, reads your quests and items,
and picks the field, planters and trips for your next step. Your own lists stay as they are.

- No red cannon yet? Turn on **Disable Red Cannon** under Settings, Game, and set your hive slot there. Everything is then walked to.
- **Buy event bees with tickets** is off until you turn it on. It buys the egg; hatching it stays with you.
- It adapts to your walk speed, backpack and sprinkler, leaves a place that keeps failing alone for half an hour, and stops
  when nothing was collected for an hour.
- Codes and the Ticket Tent are new and were tested in a simulation only. If one fails, a picture is kept in `data/help`.

The tab shows what to buy next, what it takes, where to collect it, and how the hive should look. The order comes from 15
guides listed on its Guides page, the prices from bsswiki.org. The Quests page
lists the quests worth aiming for.

On **Materials** you can let the macro collect what the next steps need. Both are off until you turn them on. **Gather what is
missing** goes to the field of the fruit you lack most. **Make it in the Blender** spends your fruit and Royal Jelly, up to 10 at
a time and 3 visits a run. The macro never hatches or feeds, and buys nothing but event bees.

## Beesmas

**Collect, Beesmas** lists every stop, switched off, with its own path and cooldown. After pressing E it walks over
what was dropped. Gummy Beacon and Robo Party De-level need the red cannon. No path to the **Snowbear Summoner** has
been published, so the macro circles Spider Field and presses E only when the button says Snowbear.

## What it notices by itself

It reads the game's own interface, so nothing has to be pointed at. No game memory is read.

| It sees | And then |
| --- | --- |
| Haste and other speed buffs | Corrects every walk, several times a second |
| Backpack, balloon, buffs and boosted fields | Converts in time, empties the balloon before its blessing ends, gathers in boosted fields first |
| A dispenser on cooldown, or no E button | Tries once more, then comes back later instead of marking it done |
| A planter that is still growing, gone, or not placed | Leaves it, forgets it, or tries another field |
| Bugs and bosses defeated, or their health bars | Ends the fight, then picks up the loot |
| Dying, a lost connection, Roblox's error boxes | Starts again from the hive, or rejoins if you turned that on |
| A question nobody asked for | Answers No and writes it in the log |
| Dice, Glitter, Oil or Super Smoothie doing nothing | Stops using it after three times |

**What it cannot do.** Tokens, petals, falling coconuts, flames and hive marks are only recognised by a
model that knows them: nobody publishes how they look. Other window sizes, display
scales and game updates can change what it sees; press **What it sees** to check.

## Live detection

Turn on **AI detection** under Gather, AI detection. Put the window beside Roblox so it does
not cover the game. Boxes show what is recognised: gold boxes are ones it will walk to.

While it is on, it steers the walking inside fields. When the target is lost, drops below
the lowest confidence, or detection fails, the walk keys are released on the next check.
After a short wait the macro goes back to its pattern. Changes on this page apply at once.

| To change | Setting | How |
| --- | --- | --- |
| It chases the wrong things | Lowest confidence | Raise it by 0.05 at a time |
| It misses targets | Lowest confidence | Lower it by 0.05 at a time |
| It reacts to flickers | Reaction delay | Raise it, for example to 250 ms |
| It should go for one thing | Walk to | Choose that target. "Any" uses the order on Tokens |
| It overshoots | Walking speed | Lower it. Below 100% the keys are tapped |
| It wobbles on the way | Smoothing | Raise it a little. Too high turns late |
| It stops short or walks past | View height, under Gather, Settings, More options | Zoom and camera tilt affect it, so keep them the same |
| Tall targets are missed | Aim for | Use Bottom for things standing on the ground |
| The computer is struggling | Looks per second | Lower it to 10 |

### Using a YOLO model

1. Run `Install AI add-on.bat`.
2. Under Gather, AI detection, press **Open models folder**.
3. Put the `.onnx` file there, press **Refresh list** and choose it.

Class names come from the model, or from a `.txt` with the same name and one class per
line. A class named like a row under Gather, Tokens uses that row's place in the list and standing
time: `Token Link`, `token_link` and `TokenLink` all match. For duped tokens use names such as `duped_focus`,
or just `duped`. A class on no list comes after all of them. Only use model files from people you trust.

### Training your own model

1. **Gather, AI detection, Training pictures:** press **Record**, then start the macro or play. It saves the Roblox window about
   every 2 seconds in `data/training/images`, up to 600 at a time, and only while Roblox is in front. No model is needed.
   Collect 1,000 to 2,000, mostly in fields where tokens drop.
2. Draw a box around each token and save them in `data/training/labels` in YOLO's format, with the names in `classes.txt`.
   Pictures without a label file are left out. An empty label file means that nothing is in the picture.
3. Run `Train YOLO.bat`. The first time it asks before it downloads about 3 GB. The finished model goes to `data/models`.

## The Coconut Crab

Switch it on under Collect, Bosses. Staying alive comes first. It sees the red circles where coconuts will land by their
colour, without an AI model, and runs out of them. It never stands still: the claws and the first coconut are aimed at where
you are. While the crab throws from the middle, it uses it to correct where you are, so it stays inside the field. It waits for
your health before it goes in (up to 2 minutes), and leaves the fight with 30% health or less; the crab then gets its health back. Bees need
to be about level 12 to hit it. If you die or time runs out, it tries again later. Pictures of the coconuts are kept in
`data/crab`, 60 at most. **The circles were checked on eight pictures of real
fights, the dodging on a simulated crab only.** The wiki does not say how long the warnings last.

## Built-in paths and landmark checks

Fields, walks home, planter spots, dispensers, boosters, bugs, most bosses and six
quest givers (Black, Brown, Polar, Bucko, Honey, Riley) have a path
already, from Natro Macro. A recording of yours with the same name is used instead; delete it to
go back. Robo Bear has no built-in path. The Glue Dispenser path ends outside the Gummy Lair, because
getting in uses a Gumdrop.

| Where paths go wrong | What the macro does |
| --- | --- |
| After a reset | Turns the camera until it sees your hive's colours, then zooms out |
| The red cannon | Walks until the E button shows. After three misses it walks there instead |
| After jumps, flights and long walks | Compares the ground with pictures of earlier trips and steps back into line |
| At a dispenser or quest giver | Steps around until the E button shows |
| In a field | Looks at the middle of the pattern about every 20 seconds and moves back to it |
| At the hives | Walks along them until your own E button shows, or resets |

It learns the ground by itself from trips that worked, so the picture checks start after about two
good trips to a place. The learned pictures stay on this computer, in `data/landmarks.json`. If it is clearly in the
wrong place it starts the walk again, once. When it cannot tell, it carries on. This is picture matching and
Windows' text reader, not a trained model.

**Tested only in a simulated game.** Natro's paths are used in the real one, but watch each of mine
once. Things that throw them off: a wrong walk speed and other players.

## Paths and walk speed

Recorded routes and patterns are both played by distance. The walk speed is read again
every frame from Setup, so a change applies mid-walk. Speed buffs are read from the buff bar. The settings for this are at the top of `diamondbee/paths.py`.

For your own pattern, save a file such as `data/patterns/My Shape.json` with points from
-1 to 1, as right and forward: `[[-1, 1], [1, 1], [0, -1]]`.

## Nectar goals

On the **Planters** tab, tick the planters you own, set each one's hotbar slot, and set your
goals. The macro then plants and harvests by itself, at the built-in planter spots. Nectar levels are calculated, and corrected from the
nectar icons before each planting. `docs/planter-build-plan.md` explains how it chooses and what it cannot do.

## Travel and drift

| To do this | Set this |
| --- | --- |
| Use a cannon or glider | **Way there** on the field. For everything else, **Way to trips and planters** in Settings, under Game |
| Go from one trip straight to the next | Record a route named like `Wealth Clock > Pine Tree` |
| Correct drift in a field | Nothing. It uses your Supreme Saturator. Other sprinklers are not recognised |
| Go to something on the hour | **At this minute of every hour** on the trip, for example 0 for Mondo Chick |
| Stop gathering for a trip | **Leave gathering for this** on the trip |
| Answer a question or play Memory Match | The settings on the trip |

When the view stops changing on a route you recorded, the macro jumps, then steps aside, then resets. It
stops after three failed walks in a row.

## Quests and reading the screen

The macro reads text with the reader built into Windows. It needs English installed as a
Windows language. Menus and buttons are found by themselves.

| Page | What it does | You need |
| --- | --- | --- |
| Collect, Quests | Reads both tabs to the end, then gathers, hunts bugs, uses dispensers and hands in | Nothing more |
| Collect, Machines | Blender, Wind Shrine, Sticker Stacker | The item's exact name, or Stickers or Tickets |
| Collect, Bosses | Fights until the boss is defeated, and can wait for Baby Love first | Nothing more for the usual bosses |
| Tools | Server hopping, jelly and mutation rolls, amulets, Robo Bear, reading a bee | See each card. Hopping for Vicious Bee may no longer be allowed |
| Status | Honey graph and honey per hour | Nothing |
| Planters | Timeline and goals | See the cards there |

**Spending.** Machines, rolling, Robo Bear and trips that press Yes are off until you turn
them on, and quests never start them. Machines, rolling and Robo Bear have a limit for each
run. Rolling stops when it cannot read the result. The old amulet is kept unless the new one
is clearly better on the stats you named.

**Not tried in the real game.** Everything here was tested in a simulated game. Watch the first run
of each feature, with the limit at 1.

## Linked accounts

Run a copy for each account on its own computer. Under Settings, Discord, enter the same bot and
channel in each, choose **Main** or **Alt**, and type the same shared key. Alts go to the
field the main account is in. Messages are signed with the
key, and are ignored after two minutes.

## Discord commands

Under Settings, Discord, enter your own bot's token, the channel ID and your Discord user ID.
The bot needs permission to read and send messages in that channel, and its Message Content
setting must be on. Only messages from your user ID are obeyed: `status`, `start`, `pause`,
`resume`, `stop`, and `field Pine Tree`.

The token and the shared key are saved as plain text in `data/config.json`. Do not share that file. Exported
presets leave them out.

## Changing the code

| Folder or file | Job |
| --- | --- |
| `web/css/tokens.css` | every colour, size and shadow |
| `web/js/components`, `web/js/pages` | the interface |
| `diamondbee/detect/detectors.py` | what is in a picture; add a detector here |
| `diamondbee/detect/worker.py`, `pipeline.py` | the detection process and its link to the app |
| `diamondbee/movement.py` | reaction delay, smoothing and speed |
| `diamondbee/paths.py` | loading and playing paths |
| `diamondbee/atlas.py`, `natro/` | the built-in paths and patterns |
| `diamondbee/guide.py`, `landmarks.py` | camera, cannon, E buttons, and lining up |
| `diamondbee/engine.py` | the macro itself |
| `diamondbee/planters.py` | planter facts and choosing what to plant |
| `diamondbee/memory.py`, `remote.py`, `relay.py` | Memory Match, Discord commands, linked accounts |
| `diamondbee/reader.py`, `log.py` | reading text, and turning it into quests and items |
| `diamondbee/extras.py`, `judge.py` | quests, machines, bosses, hopping, rolling; and what they decide |
| `diamondbee/hud.py`, `senses.py` | reading the game's interface, and acting on it |
| `diamondbee/history.py` | honey readings and the graph |
| `diamondbee/app.py`, `server.py`, `window.py` | what the page can ask for, and opening it |

`python tests/run_all.py` runs the tests against a simulated game.

## Credits and licence

The built-in paths, 15 of the patterns, and the pictures and positions used to read the game's interface come from the Natro Team and its contributors, under the
GPL-3.0. See `diamondbee/natro/CREDITS.md`. If you share this macro, share it under that licence with
its source code.
