# Quest automation specification

For Diamond Bee Macro. Written 29 December 2026.

This describes an assistant that works through Bee Swarm Simulator's quests with three AI personas (Red, Blue and Mixed), one shared pattern library, and a Beesmas mode. **It is a design, and only part of it is built**: the macro reads the Quest and Inventory tabs, does some objective types and hands quests in. The personas and Beesmas mode are not built. Section 4 marks what works today.

## Read this first

- **Source.** Requirements come from the community-edited [Bee Swarm Simulator Wiki](https://bee-swarm-simulator.fandom.com/wiki/Quests), read on 29 December 2026. Where the wiki lists a quest twice, both copies were compared. The game itself was not checked.
- **The in-game quest log wins.** Developers change amounts, and some requirements differ per player. This data tells the assistant what a quest looks like; the log says what is really left to do.
- **Beesmas 2026 is incomplete.** It opened on 25 December 2026 and is still being released. 11 quests are recorded. Five more givers have only 2025 or 2024 values, marked as reference.
- **Not everything can or should be automatic.** Handing over stickers, spending rare items and buying things need your choice. Those patterns stop and ask.
- **Account risk.** Roblox's rules prohibit tools that play for you. Any macro can get an account warned or banned.

## 1. Persona definitions

A persona is a set of preferences, not a separate program: which objectives it claims, which fields it uses, and which tokens it goes for.

| | Red AI | Blue AI | Mixed AI |
| --- | --- | --- | --- |
| Bees it is built around | Red bees | Blue bees | White (colourless) bees |
| Home fields | Mushroom, Strawberry, Rose, Pepper | Blue Flower, Bamboo, Pine Tree, Stump | Sunflower, Dandelion, Clover, Spider, Pineapple, Cactus, Pumpkin, Mountain Top, Coconut, Hub, Ant |
| Default field for "any" of its colour | Rose, then Strawberry, then Mushroom | Pine Tree, then Bamboo, then Blue Flower | Pineapple, then Pumpkin, then Sunflower |
| Claims these objectives | Red pollen, goo and petals; red fields; Strawberry items; red boost, bomb and rage tokens | Blue pollen, goo and petals; blue fields; Blueberry items; blue boost and bomb tokens; bubbles | White pollen, goo and petals; uncoloured objectives; everything not claimed by the others |
| Mobs it claims | Ladybug, Scorpion, Fire Ant | Rhino Beetle, Mantis, Army Ant | Spider, Werewolf, other ants, all bosses and event mobs |
| Token priority in the field | Precision targets, Red boost, Focus, Inspire | Token Link, Blue boost, bubbles, Inspire | Token Link, Smiley, Inspire, Baby Love |
| Quest givers it leans towards | Riley Bee | Bucko Bee | Black, Mother, Panda, Science, Dapper, Polar, Spirit, Onett |

Rules that apply to all three:

1. **Alone:** only that persona's objectives are worked on. Quests that need another persona are listed as "waiting for" it, not skipped silently.
2. **Together:** all three share one queue. One character can do one thing at a time, so on one account they take turns. They do not run at the same moment.
3. **The hive does not change.** Switching persona changes fields, tokens and patterns only. It never swaps bees or gear. A Red persona on a blue hive works, but slowly, so the time estimates must use your own measured pollen per minute.
4. **Colour beats field.** "Red Pollen from the Clover Field" belongs to Red, although Clover is a mixed field.

## 2. Full quest requirements

358 permanent quests and repeatable variants with 1403 objectives are listed here. The [archive](quest-archive.md) holds retired events and past Beesmas years. The data file [quests.json](quests.json) holds everything: 737 quests and 4477 objectives.

**How to read it.** The *AI* column shows which personas the quest needs: R, B, M. Objectives start with a type from section 4. `*` means the options are in the data file.

**Amounts that grow:**

| Giver | Meaning |
| --- | --- |
| Riley Bee, Bucko Bee | X = quests finished for that bee, plus 1. `floor()` rounds down. |
| Honey Bee | n = the number of this quest |
| Sticker-Seeker | One Seeker Sticker requirement, plus pollen with the Sticker-Seeker, plus 1 extra requirement (2 from quest 100, 3 from quest 250). Every 10th quest X also asks for floor((X+1)/2) stickers on the Sticker Stack. |
| Brown Bear | P(x), where x is the number in the table and cnt is Brown Bear quests finished: |

Brown Bear's formula:

```
r(v)   = floor((v × x + 0.5) / 100) × 100
base   = r(2500) + cnt × r(5000)
s      = (cnt/1000)^4 while cnt < 1000, otherwise (cnt/1000)^2
need   = base + (r(10^13) - base) × s
step   = 10 ^ max(floor(log10(need)) - 1, 1)
P(x)   = floor(need / step + 0.5) × step
```

### 2.1 Objectives by type

How often each type appears, and which persona claims it.

| Type | Permanent | Beesmas (2026 + reference) | Everything recorded | Red / Blue / Mixed |
| --- | --- | --- | --- | --- |
| POLLEN | 604 | 53 | 1170 | 260 / 261 / 649 |
| TOKEN | 143 | 61 | 738 | 53 / 40 / 645 |
| DEFEAT | 166 | 29 | 481 | 81 / 96 / 304 |
| ITEM | 28 | 44 | 292 | 15 / 20 / 257 |
| STICKER | 56 | 29 | 277 | 0 / 0 / 277 |
| USE | 54 | 12 | 270 | 21 / 22 / 227 |
| GOO | 62 | 9 | 205 | 48 / 35 / 122 |
| FEED | 47 | 3 | 118 | 17 / 24 / 77 |
| PETAL | 10 | 72 | 96 | 15 / 23 / 58 |
| NECTAR | 28 | 10 | 94 | 0 / 0 / 94 |
| POP | 22 | 18 | 92 | 4 / 26 / 62 |
| PLANTER | 24 | 4 | 75 | 11 / 11 / 53 |
| VISIT | 0 | 7 | 70 | 0 / 1 / 69 |
| ROBO | 6 | 13 | 70 | 0 / 0 / 70 |
| DONATE | 39 | 1 | 70 | 15 / 6 / 49 |
| HIVE | 31 | 7 | 58 | 1 / 2 / 55 |
| DELIVER | 0 | 1 | 45 | 0 / 0 / 45 |
| SHOP | 4 | 5 | 43 | 0 / 0 / 43 |
| DISCOVER | 31 | 0 | 32 | 0 / 0 / 32 |
| CRAFT | 12 | 0 | 30 | 0 / 0 / 30 |
| BADGE | 21 | 1 | 29 | 0 / 0 / 29 |
| MEMORY | 8 | 2 | 27 | 0 / 0 / 27 |
| ANOMALY | 1 | 7 | 21 | 2 / 2 / 17 |
| QUESTS | 1 | 1 | 16 | 0 / 0 / 16 |
| HONEY | 0 | 3 | 16 | 0 / 0 / 16 |
| HIT | 1 | 5 | 15 | 0 / 0 / 15 |
| RETRO | 0 | 4 | 12 | 0 / 0 / 12 |
| COMBO | 0 | 7 | 7 | 1 / 1 / 5 |
| DAMAGE | 0 | 3 | 4 | 0 / 0 / 4 |
| ANTS | 4 | 0 | 4 | 0 / 0 / 4 |

### 2.2 Quests by giver

#### Black Bear: Quests to Gold Egg (9)

| Quest | AI | Objectives |
| --- | --- | --- |
| Bamboo Boogie | B | POLLEN Bamboo **4,000** |
| Red Request 2 | R | POLLEN Red **5,000** |
| Cobweb Sweeper | M | POLLEN Spider **6,000** |
| Leisure Loot | RBM | POLLEN Dandelion **3,000**; POLLEN Sunflower **3,000**; POLLEN Mushroom **3,000**; POLLEN Blue Flower **3,000** |
| White Pollen Wrangler | M | POLLEN White **10,000** |
| Pineapple Picking | M | POLLEN Pineapple **13,000** |
| Pollen Fetcher 2 | M | POLLEN any **16,000** |
| Weed Wacker | RBM | POLLEN Strawberry **10,000**; POLLEN Bamboo **10,000**; POLLEN Clover **10,000** |
| Red + Blue = Gold | RB | POLLEN Blue **25,000**; POLLEN Red **25,000** |

#### Black Bear: Quests to Diamond Egg (20)

| Quest | AI | Objectives |
| --- | --- | --- |
| Colorless Collection | M | POLLEN White **50,000** |
| Spirit Of Springtime | RM | POLLEN Strawberry **30,000**; POLLEN Sunflower **30,000** |
| Weed Wacker 2 | BM | POLLEN Dandelion **40,000**; POLLEN Bamboo **40,000** |
| Pollen Fetcher 3 | M | POLLEN any **100,000** |
| Lucky Landscaping | M | POLLEN Clover **100,000** |
| Azure Adventure | B | POLLEN Blue **150,000** |
| Pink Pineapples | RM | POLLEN Red **80,000**; POLLEN Pineapple **80,000** |
| Blue Mushrooms | RB | POLLEN Blue Flower **100,000**; POLLEN Mushroom **100,000** |
| Cobweb Sweeper 2 | M | POLLEN Spider **250,000** |
| Rojo-A-Go-Go | RM | POLLEN Red **300,000**; POLLEN Cactus **8** |
| Pumpkin Plower | M | POLLEN Pumpkin **315,000** |
| Pollen Fetcher 4 | M | POLLEN any **375,000** |
| Bouncing Around Biomes | BM | POLLEN Pine Tree **180,000**; POLLEN Cactus **180,000** |
| Blue Pineapples | BM | POLLEN Blue **200,000**; POLLEN Pineapple **200,000** |
| Rose Request | R | POLLEN Rose **450,000** |
| Search For The White Clover | M | POLLEN White **300,000**; POLLEN Clover **200,000** |
| Stomping Grounds | RBM | POLLEN Sunflower **100,000**; POLLEN Dandelion **100,000**; POLLEN Mushroom **100,000**; POLLEN Blue Flower **100,000** |
| Collecting Cliffside | RBM | POLLEN Strawberry **250,000**; POLLEN Spider **250,000**; POLLEN Bamboo **250,000** |
| Mountain Meandering | RBM | POLLEN Rose **275,000**; POLLEN Pine Tree **275,000**; POLLEN Pumpkin **275,000**; POLLEN Cactus **275,000**; POLLEN Pineapple **275,000** |
| Quest Of Legends | RBM | POLLEN White **500,000**; POLLEN Red **500,000**; POLLEN Blue **500,000** |

#### Black Bear: Quests to Star Jelly (20)

| Quest | AI | Objectives |
| --- | --- | --- |
| High Altitude | M | POLLEN Clover **500,000**; POLLEN Mountain Top **750,000** |
| Blissfully Blue | B | POLLEN Blue **1,400,000**; POLLEN Bamboo **800,000**; POLLEN Blue Flower **500,000**; POLLEN Blue Pineapple **50,000** |
| Rouge Round-up | R | POLLEN Red **1,600,000**; POLLEN Rose **900,000**; POLLEN Strawberry **700,000**; POLLEN Red Cactus **400,000** |
| White As Snow | M | POLLEN White **1,500,000**; POLLEN Pineapple **700,000**; POLLEN Spider **400,000**; POLLEN Dandelion **300,000** |
| Solo On The Stump | B | POLLEN Stump **1,000,000** |
| Colorful Craving | RB | POLLEN Red **1,500,000**; POLLEN Blue **1,500,000**; POLLEN Pine Tree **1,000,000**; POLLEN Mushroom **600,000** |
| Pumpkins, Please! | M | POLLEN Pumpkin **2,000,000** |
| Smorgasbord | RBM | POLLEN Sunflower **500,000**; POLLEN Clover **500,000**; POLLEN Bamboo **500,000**; POLLEN Pineapple **500,000**; POLLEN Cactus **500,000**; POLLEN Rose **500,000**; POLLEN Mountain Top **500,000** |
| Pollen Fetcher 5 | M | POLLEN any **6,000,000** |
| White Clover Redux | M | POLLEN White **3,000,000**; POLLEN Clover **3,000,000** |
| Strawberry Field Forever | R | POLLEN Strawberry **6,000,000** |
| Tasting The Sky | BM | POLLEN Blue **6,000,000**; POLLEN Mountain Top **3,000,000**; POLLEN Sunflower **1,000,000** |
| Whispy and Crispy | M | POLLEN Cactus **4,750,000**; POLLEN Dandelion **1,500,000** |
| Walk Through The Woods | B | POLLEN Pine Tree **8,000,000**; POLLEN Bamboo **5,000,000** |
| Get Red-y | RBM | POLLEN Red **10,000,000**; POLLEN Clover **4,000,000**; POLLEN Stump **1,500,000** |
| One Stop On The Tip Top | M | POLLEN Mountain Top **15,000,000** |
| Blue Mushrooms 2 | RB | POLLEN Blue Flower **6,000,000**; POLLEN Mushroom **6,000,000** |
| Pretty Pumpkins | RM | POLLEN Pumpkin **10,000,000**; POLLEN Rose **12,500,000** |
| Black Bear, Why? | RBM | POLLEN Red **15,000,000**; POLLEN Blue **15,000,000**; POLLEN Cactus **10,000,000**; POLLEN Spider **6,000,000**; POLLEN Clover **4,000,000** |
| Bee A Star | RBM | POLLEN White **20,000,000**; POLLEN Mountain Top **15,000,000**; POLLEN Pine Tree **8,000,000**; POLLEN Rose **8,000,000**; POLLEN Stump **3,000,000**; POLLEN Pineapple **3,000,000**; POLLEN Sunflower **3,000,000** |

#### Black Bear: Quests to Mythic Egg (20)

| Quest | AI | Objectives |
| --- | --- | --- |
| Bamboo Boogie 2: Bamboo Boogaloo | B | POLLEN Bamboo **30,000,000** |
| Rocky Red Mountain | RM | POLLEN Red **30,000,000**; POLLEN Mountain Top **20,000,000**; POLLEN Dandelion **10,000,000** |
| Can't Without Ants | M | POLLEN any **50,000,000**; POLLEN Ant **2,500,000** |
| The 15 Bee Zone | RBM | POLLEN Cactus **15,000,000**; POLLEN Pumpkin **15,000,000**; POLLEN Pine Tree **15,000,000**; POLLEN Rose **15,000,000** |
| Bubble Trouble | B | POLLEN Blue **80,000,000**; POLLEN Stump **10,000,000**; POLLEN Blue Flower **10,000,000** |
| Sweet And Sour | RM | POLLEN Pineapple **60,000,000**; POLLEN Mushroom **30,000,000** |
| Rare Red Clover | RM | POLLEN Red **120,000,000**; POLLEN Clover **40,000,000** |
| Low Tier Treck | RBM | POLLEN Strawberry **12,000,000**; POLLEN Spider **12,000,000**; POLLEN Bamboo **12,000,000**; POLLEN Clover **12,000,000**; POLLEN Blue Flower **12,000,000**; POLLEN Mushroom **12,000,000**; POLLEN Dandelion **12,000,000**; POLLEN Sunflower **12,000,000** |
| Okey-Pokey | RM | POLLEN White **150,000,000**; POLLEN Rose **50,000,000**; POLLEN Cactus **50,000,000** |
| Pollen Fetcher 6 | M | POLLEN any **250,000,000** |
| Capsaicin Collector | RM | POLLEN Pepper **120,000,000**; POLLEN Spider **50,000,000**; POLLEN Dandelion **20,000,000** |
| Mountain Mix | RBM | POLLEN Red **200,000,000**; POLLEN Blue **200,000,000**; POLLEN Mountain Top **200,000,000** |
| You Blue It | BM | POLLEN Blue **350,000,000**; POLLEN Blue Flower **50,000,000**; POLLEN Ant **10,000,000** |
| Variety Fetcher 2 | RBM | POLLEN Pepper **100,000,000**; POLLEN Pineapple **100,000,000**; POLLEN Strawberry **100,000,000**; POLLEN Pine Tree **100,000,000** |
| Getting Stumped | BM | POLLEN any **500,000,000**; POLLEN Stump **300,000,000** |
| Weed Wacker 3 | RBM | POLLEN Pepper **400,000,000**; POLLEN Bamboo **200,000,000**; POLLEN Clover **100,000,000** |
| All-Whitey Then | M | POLLEN White **600,000,000**; POLLEN Spider **60,000,000**; POLLEN Dandelion **40,000,000**; POLLEN White Cactus **10,000,000** |
| Red Delicacy | R | POLLEN Red **700,000,000**; POLLEN Red Strawberry **150,000,000**; POLLEN Red Pumpkin **50,000,000**; POLLEN Red Coconut **25,000,000** |
| Boss Battles | BM | POLLEN Coconut **600,000,000**; POLLEN Stump **600,000,000**; POLLEN Ant **25,000,000** |
| Myth In The Making | RBM | POLLEN Red **1,000,000,000**; POLLEN Blue **1,000,000,000**; POLLEN Sunflower **50,000,000**; POLLEN Dandelion **50,000,000**; POLLEN Mushroom **50,000,000**; POLLEN Blue Flower **50,000,000**; POLLEN Clover **50,000,000**; POLLEN Strawberry **50,000,000**; POLLEN Spider **50,000,000**; POLLEN Bamboo **50,000,000**; POLLEN Pineapple **50,000,000**; POLLEN Stump **50,000,000**; POLLEN Cactus **50,000,000**; POLLEN Pumpkin **50,000,000**; POLLEN Pine Tree **50,000,000**; POLLEN Rose **50,000,000**; POLLEN Mountain Top **50,000,000**; POLLEN Pepper **50,000,000**; POLLEN Coconut **50,000,000** |

#### Black Bear: Repeatable Quests (Current)

| Quest | AI | Objectives |
| --- | --- | --- |
| Black Bear: Just Red | R | POLLEN Red **250,000,000** |
| Black Bear: Just Blue | B | POLLEN Blue **250,000,000** |
| Black Bear: Just White | M | POLLEN White **250,000,000** |
| Black Bear: Any Pollen | M | POLLEN any **500,000,000** |
| Black Bear: A Bit Of Both | RB | POLLEN Blue **75,000,000**; POLLEN Red **75,000,000** |
| Black Bear: The Whole Lot | RBM | POLLEN Red **150,000,000**; POLLEN Blue **150,000,000**; POLLEN White **150,000,000** |
| Black Bear: Fun In The Sunflowers | M | POLLEN Sunflower **200,000,000** |
| Black Bear: Blue Flower Bliss | B | POLLEN Blue Flower **200,000,000** |
| Black Bear: Mission For Mushrooms | R | POLLEN Mushroom **200,000,000** |
| Black Bear: Delve Into Dandelions | M | POLLEN Dandelion **200,000,000** |
| Black Bear: Leisurely Lowlands | RBM | POLLEN Dandelion **100,000,000**; POLLEN Sunflower **100,000,000**; POLLEN Mushroom **100,000,000**; POLLEN Blue Flower **100,000,000** |
| Black Bear: Stroll In The Strawberries | R | POLLEN Red **150,000,000**; POLLEN Strawberry **75,000000** |
| Black Bear: Between the Bamboo | B | POLLEN Blue **150,000,000**; POLLEN Bamboo **75,000,000** |
| Black Bear: Play In The Pumpkins | M | POLLEN White **150,000,000**; POLLEN Pumpkin **75,000,000** |
| Black Bear: Plundering Pineapples | M | POLLEN any **250,000,000**; POLLEN Pineapple **75,000,000** |
| Black Bear: Mid-Level Mission | RBM | POLLEN Spider **50,000,000**; POLLEN Strawberry **50,000,000**; POLLEN Bamboo **50,000,000** |
| Black Bear: Pepper Patrol | R | POLLEN Pepper **400,000,000** |
| Black Bear: Triple Treck | RM | POLLEN Mountain Top **150,000,000**; POLLEN Pepper **150,000,000**; POLLEN Coconut **150,000,000** |

#### Brown Bear: Possible quests

| Quest | AI | Objectives |
| --- | --- | --- |
| Brown Bear: Sun-Dand | M | POLLEN Sunflower **P(0.3)**; POLLEN Dandelion **P(0.3)** |
| Brown Bear: Mush-Clove | RM | POLLEN Clover **P(0.5)**; POLLEN Mushroom **P(0.3)** |
| Brown Bear: Bluf-Clove | BM | POLLEN Clover **P(0.6)**; POLLEN Blue Flower **P(0.3)** |
| Brown Bear: White-Mush | RM | POLLEN White **P(0.6)**; POLLEN Mushroom **P(0.3)** |
| Brown Bear: White-Bluf | BM | POLLEN White **P(0.6)**; POLLEN Blue Flower **P(0.3)** |
| Brown Bear: Solo-Clove | M | POLLEN Clover **P(1)** |
| Brown Bear: Straw-Spide | RM | POLLEN Strawberry **P(0.5)**; POLLEN Spider **P(0.5)** |
| Brown Bear: Bamb-Spide | BM | POLLEN Bamboo **P(0.5)**; POLLEN Spider **P(0.5)** |
| Brown Bear: White-Bamb-Mush | RBM | POLLEN White **P(0.6)**; POLLEN Bamboo **P(0.4)**; POLLEN Mushroom **P(0.3)** |
| Brown Bear: Red-Straw-Sun | RM | POLLEN Red **P(0.6)**; POLLEN Strawberry **P(0.3)**; POLLEN Sunflower **P(0.2)** |
| Brown Bear: Blue-Clov-Spide | BM | POLLEN Blue **P(0.6)**; POLLEN Clover **P(0.3)**; POLLEN Spider **P(0.2)** |
| Brown Bear: Solo-Spide | M | POLLEN Spider **P(1.1)** |
| Brown Bear: Solo-Straw | R | POLLEN Strawberry **P(1.1)** |
| Brown Bear: Solo-Bamb | B | POLLEN Bamboo **P(1.1)** |
| Brown Bear: Blue-Pinap-Clov | BM | POLLEN Blue **P(0.8)**; POLLEN Pineapple **P(0.6)**; POLLEN Clover **P(0.3)** |
| Brown Bear: Red-Pinap-Dand | RM | POLLEN Red **P(0.8)**; POLLEN Pineapple **P(0.6)**; POLLEN Dandelion **P(0.2)** |
| Brown Bear: Pinap-Bamb | BM | POLLEN Pineapple **P(0.6)**; POLLEN Bamboo **P(0.5)** |
| Brown Bear: Pinap-Straw | RM | POLLEN Pineapple **P(0.6)**; POLLEN Strawberry **P(0.5)** |
| Brown Bear: Solo-Cact | M | POLLEN Cactus **P(1.1)** |
| Brown Bear: White-Cact-Sun | M | POLLEN White **P(0.8)**; POLLEN Cactus **P(0.6)**; POLLEN Sunflower **P(0.3)** |
| Brown Bear: Blue-Pump-Bluf | BM | POLLEN Blue **P(0.8)**; POLLEN Pumpkin **P(0.6)**; POLLEN Blue Flower **P(0.3)** |
| Brown Bear: Red-Cact-Rose | RM | POLLEN Red **P(0.8)**; POLLEN Cactus **P(0.5)**; POLLEN Rose **P(0.5)** |
| Brown Bear: Blue-Pine-Mush | RB | POLLEN Blue **P(0.8)**; POLLEN Pine Tree **P(0.6)**; POLLEN Mushroom **P(0.4)** |
| Brown Bear: White-Pine-Straw | RBM | POLLEN White **P(0.8)**; POLLEN Pine Tree **P(0.6)**; POLLEN Strawberry **P(0.4)** |
| Brown Bear: White-Rose-Bamb | RBM | POLLEN White **P(0.8)**; POLLEN Rose **P(0.6)**; POLLEN Bamboo **P(0.4)** |
| Brown Bear: Red-Pump-Dand | RM | POLLEN Red **P(0.8)**; POLLEN Pumpkin **P(0.6)**; POLLEN Dandelion **P(0.4)** |
| Brown Bear: Red-Mount-Mush | RM | POLLEN Red **P(0.8)**; POLLEN Mountain Top **P(0.7)**; POLLEN Mushroom **P(0.4)** |
| Brown Bear: Blue-Mount-Bluf | BM | POLLEN Blue **P(0.8)**; POLLEN Mountain Top **P(0.7)**; POLLEN Blue Flower **P(0.4)** |
| Brown Bear: Solo-Mount | M | POLLEN Mountain Top **P(1.2)** |
| Brown Bear: Mount-Spide-Rose-Pinap | RM | POLLEN Mountain Top **P(0.4)**; POLLEN Spider **P(0.2)**; POLLEN Rose **P(0.2)**; POLLEN Pineapple **P(0.2)** |
| Brown Bear: Mount-Bamb-Pump-Sun | BM | POLLEN Mountain Top **P(0.4)**; POLLEN Bamboo **P(0.2)**; POLLEN Pumpkin **P(0.2)**; POLLEN Sunflower **P(0.2)** |
| Brown Bear: Blue-Coco-Bluf | BM | POLLEN Blue **P(0.8)**; POLLEN Coconut **P(0.7)**; POLLEN Blue Flower **P(0.4)** |
| Brown Bear: Red-Coco-Mush | RM | POLLEN Red **P(0.8)**; POLLEN Coconut **P(0.7)**; POLLEN Mushroom **P(0.4)** |
| Brown Bear: White-Pepp-Pinap | RM | POLLEN White **P(0.8)**; POLLEN Pepper **P(0.7)**; POLLEN Pineapple **P(0.4)** |
| Brown Bear: White-Pepp-Bamb | RBM | POLLEN White **P(0.8)**; POLLEN Pepper **P(0.7)**; POLLEN Bamboo **P(0.4)** |
| Brown Bear: Coco-Pepp-Clove-Pine | RBM | POLLEN Coconut **P(0.3)**; POLLEN Pepper **P(0.3)**; POLLEN Clover **P(0.3)**; POLLEN Pine Tree **P(0.3)** |
| Brown Bear: Coco-Mount-Cact-Rose | RM | POLLEN Coconut **P(0.3)**; POLLEN Mountain Top **P(0.3)**; POLLEN Cactus **P(0.3)**; POLLEN Rose **P(0.3)** |
| Brown Bear: Solo-Coco | M | POLLEN Coconut **P(1.2)** |
| Brown Bear: Solo-Stump | B | POLLEN Stump **P(1.2)** |
| Brown Bear: Red-Stump-Mush | RB | POLLEN Red **P(0.8)**; POLLEN Stump **P(0.7)**; POLLEN Mushroom **P(0.3)** |
| Brown Bear: Blue-Stump-Rose | RB | POLLEN Red **P(0.8)**; POLLEN Stump **P(0.7)**; POLLEN Rose **P(0.3)** |

#### Dapper Bear: Main Quests

| Quest | AI | Objectives |
| --- | --- | --- |
| Planter Practice (1) | M | NECTAR Hour of Nectar **1**; POLLEN Pineapple **2,000,000**; PLANTER collect Tokens from Planters **25** |
| Liquid Motivation (2) | RM | NECTAR Hours of Motivating Nectar **2**; POLLEN Spider **4,000,000**; PLANTER collect Tokens from Planters in the Mushroom Field **25**; PLANTER collect Tokens from Planters in the Spider Field **25**; ITEM Bitterberry **10** |
| A Good Infection (3) | RBM | NECTAR Hours of Invigorating Nectar **4**; POLLEN Red **8,000,000**; ITEM Soft Wax **10**; POP Bubbles **100**; POP Puffshrooms **25** |
| All About Appearances (4) | RM | NECTAR Hours of Satisfying Nectar **6**; POLLEN Cactus **13,000,000**; PLANTER collect Strawberry from Planters **25**; USE Soft Wax **5**; USE Hard Wax **1**; SHOP Beequip from Dapper Bear's Shop **1**; HIVE equip Beequips to Bees in your Hive **5** |
| Means of Mutation (5) | M | NECTAR Hours of Comforting Nectar **2**; NECTAR Hours of Satisfying Nectar **2**; NECTAR Hours of Refreshing Nectar **2**; NECTAR Hours of Invigorating Nectar **2**; NECTAR Hours of Motivating Nectar **2**; ITEM Neonberry **10**; HIVE give Bee a Mutation **1**; POP Rare Puffshrooms **5**; POP Level 8+ Puffshroom **1** |
| Creative Comforts (6) | M | NECTAR Hours of Comforting Nectar **10**; GOO any **10,000,000**; PLANTER collect Gumdrops from Planters **25**; ITEM Gumdrops **250**; USE Field Dice **10**; USE Tropical Drink **1**; TOKEN Honey Conversion Links **1,000**; POP Puffshrooms in the Clover Field **30** |
| Keeping It Chromatic (7) | RBM | NECTAR Hours of Refreshing Nectar **12**; POLLEN Strawberry **20,000,000**; POLLEN Bamboo **20,000,000**; PLANTER collect Blueberry from Planters **100**; PLANTER collect Strawberry from Planters **100**; FEED Blueberry **500**; FEED Strawberry **500**; SHOP Beequips from Dapper Bear's Shop **3**; POP Rare Puffshroom from the Strawberry Field **1**; POP Rare Puffshroom from the Bamboo Field **1** |
| Wandering Ambition (8) | RBM | NECTAR Hours of Motivating Nectar **16**; POLLEN Blue **70,000,000**; PLANTER collect Tokens from Planters in the Stump Field **30**; PLANTER collect Tokens from Planters in the Rose Field **30**; TOKEN Boost Tokens **5,000**; TOKEN Inspire Tokens **100**; USE Field Dice **25**; ITEM Neonberry **20**; HIVE grant Bee a Mutation **2**; POP Puffshrooms **500**; POP Level 9+ Puffshroom **1** |
| Unintended Intimidation (9) | RBM | NECTAR Day of Nectar **1**; POLLEN Pine Tree **50,000,000**; POLLEN Pumpkin **50,000,000**; ITEM Soft Wax **25**; ITEM Whirligig **10**; TOKEN Flames **1,000**; USE Smooth Dice **5**; DEFEAT Vicious Bees **10**; POP Rare Puffshrooms in the Cactus Field **5** |
| The Long Haul (10) | RBM | NECTAR Hours of Comforting Nectar **8**; NECTAR Hours of Satisfying Nectar **8**; NECTAR Hours of Refreshing Nectar **8**; NECTAR Hours of Invigorating Nectar **8**; NECTAR Hours of Motivating Nectar **8**; PLANTER collect Red Extract from Planters **3**; PLANTER collect Blue Extract from Planters **3**; PLANTER collect Oil from Planters **3**; PLANTER collect Enzymes from Planters **3**; USE Hard Wax **10**; HIVE give Bee a Mutation **3**; POP Epic Puffshroom **1** |
| The Trick To Tickets (11) | M | NECTAR Day 8 Hours of Satisfying Nectar **1**; POLLEN White **150,000,000**; ITEM Ticket **250**; PLANTER collect Glue from Planters **3**; POP Ticket from Puffshrooms **10**; ITEM Ticket from Honeystorms **10**; MEMORY Ticket from Memory Matches **10**; ITEM Ticket from Werewolves **10**; ITEM Ticket from Wild Windy Bee **25**; POP Puffshrooms in the Pineapple Patch **200** |
| Invigorating View (12) | M | NECTAR Day 12 Hours of Invigorating Nectar **1**; POLLEN Mountain Top **200,000,000**; GOO any **50,000,000**; PLANTER collect Jelly Beans from Planters **10**; PLANTER collect Stinger from Planters **10**; PLANTER collect Honeysuckle from Planters **10**; TOKEN Focus Tokens **5,000**; TOKEN Haste Tokens **5,000**; TOKEN Tokens from Mondo Chick **400**; DEFEAT Tunnel Bear **1**; POP Rare Puffshrooms in the Mountain Top Field **10** |
| Ongoing Maintenance (13) | M | NECTAR Days of Comforting Nectar **2**; POLLEN any **800,000,000**; ITEM Cog **600**; ROBO Rare Upgrades in Robo Bear's Challenge **20**; ROBO Epic Upgrades in Robo Bear's Challenge **10**; USE Soft Wax **50**; POP Level 13+ Puffshroom **1** |
| Solitarily Steadfast (14) | RM | NECTAR Days of Refreshing Nectar **2**; POLLEN Red **500,000,000**; PLANTER collect Sunflower Seed from Planters **250**; PLANTER collect Pineapple from Planters **250**; ITEM Sunflower Seed **2500**; ITEM Pineapple **2500**; FEED Sunflower Seed **1000**; FEED Pineapple **1000**; ITEM Neonberry **100**; TOKEN Tokens from Stick Bug **250**; SHOP Beequips from Dapper Bear's Shop **5**; POP Epic Puffshrooms **5** |
| More Than Myth (15) | RBM | NECTAR Hours of Comforting Nectar **12**; NECTAR Hours of Satisfying Nectar **12**; NECTAR Hours of Refreshing Nectar **12**; NECTAR Hours of Invigorating Nectar **12**; NECTAR Hours of Motivating Nectar **12**; PLANTER collect Jelly Beans from Planters **20**; PLANTER collect Whirligig from Planters **20**; PLANTER collect Red Extract from Planters **10**; PLANTER collect Blue Extract from Planters **10**; TOKEN Moon Charm from Meteors **5**; HIVE give Bee a Mutation **5**; USE Field Dice **100**; USE Smooth Dice **10**; USE Loaded Dice **1**; POP Epic Puffshroom in the Bamboo Field **1**; POP Epic Puffshroom in the Strawberry Field **1**; POP Level 14+ Puffshroom **1** |
| Sticker Style (16) | BM | NECTAR Days 12 Hours of Motivating Nectar **2**; POLLEN Stump **300,000,000**; POLLEN Hub **100,000,000**; GOO Blue Flowers **100,000,000**; STICKER Stickers (without Trading) **30**; STICKER Stickers from Planters **3**; STICKER Stickers from Sprouts **3**; STICKER Sticker from a Puffshroom **1**; STICKER (randomized) Critter Stickers to give to Dapper Bear **3**; ITEM to give to Dapper Bear one of the following **1**; STICKER Small Blue Chick Stickers **3**; STICKER Left Facing Ant Stickers **3**; STICKER Coiled Snake Stickers **3**; STICKER Standing Caterpiller Stickers **3**; STICKER Menacing Mantis Stickers **3**; STICKER Little Scorpion Stickers **3**; ITEM to give to Dapper Bear one of the following **1**; STICKER Blowing Leaf Stickers **3**; STICKER Spore Covered Puffshroom Stickers **2**; STICKER Colorful Buttons Stickers **3**; STICKER Sprout Stickers **3**; POP Damage to Puffshrooms **400,000,000** |

#### Dapper Bear: Blue Drive Quest

| Quest | AI | Objectives |
| --- | --- | --- |
| Barter For The Blue Drive | BM | HIVE reach Total Blue Pollen Collected **500,000,000**; PLANTER collect Pollen with Planters **25,000,000**; SHOP Beequips from Dapper Bear's Shop **5**; POP damage to Puffshrooms **5,000,000**; POP Damage Dealt to a Single Puffshroom **1,000,000** |

#### Bucko Bee

| Quest | AI | Objectives |
| --- | --- | --- |
| Bucko Bee: Abilities | B | TOKEN Blue Ability Tokens **1000 + 15 × (X - 1)** |
| Bucko Bee: Bamboo | B | POLLEN Bamboo **5,000,000 × X** |
| Bucko Bee: Bombard | BM | TOKEN Bomb Tokens **400 + 5 × (X - 1)**; DEFEAT Rhino Beetles **10**; DEFEAT Ants **20 + 5 × floor(X/25)**; DEFEAT Army Ants **10 + 5 × floor(X/25)** |
| Bucko Bee: Booster | B | TOKEN Blue Boost Tokens **500 + 5 × (X - 1)**; USE Blue Field Booster **1** |
| Bucko Bee: Clean-up | B | GOO Blue Flower **250,000 × X**; GOO Bamboo **250,000 × X**; GOO Pine Tree **250,000 × X** |
| Bucko Bee: Extraction | B | POLLEN Blue Clover **1,000,000 × X**; POLLEN Blue Cactus **1,000,000 × X**; POLLEN Blue Pumpkin **1,000,000 × X** |
| Bucko Bee: Flowers | B | POLLEN Blue Flower **3,000,000 × X** |
| Bucko Bee: Goo | B | GOO Blue Flowers **2,500,000 × X** |
| Bucko Bee: Medley | B | TOKEN Blue Ability Tokens **250 + 5 × (X - 1)**; GOO Bamboo **500,000 × X**; POLLEN Pine Tree **3,000,000 × X** |
| Bucko Bee: Petals | B | PETAL Blue **250 + 10 × floor((X - 1)/4)**; PETAL Blue in Clover **10 + 5 × floor((X - 1)/20)**; PETAL Blue in Pineapple **1** |
| Bucko Bee: Picnic | BM | POLLEN Blue Flower **1,000,000 × X**; TOKEN Blueberry Tokens **25 + 5 × floor(X/10)**; FEED Blueberries **25 + 5 × floor(X/50)**; DEFEAT Ants **10 + 5 × floor(X/10)**; DEFEAT Army Ants **5 + 5 × floor(X/10)** |
| Bucko Bee: Pine Trees | B | POLLEN Pine Tree **7,500,000 × X** |
| Bucko Bee: Pollen | B | POLLEN Blue **10,000,000 × X** |
| Bucko Bee: Scavenge | B | POLLEN Blue **2,500,000 × X**; TOKEN Blue Ability Tokens **500 + 5 × (X - 1)**; TOKEN Blueberry Tokens **25 + 10 × floor(X/10)** |
| Bucko Bee: Skirmish | B | POLLEN Blue Flower **1,250,000 × X**; DEFEAT Rhino Beetles **10** |
| Bucko Bee: Tango | B | POLLEN Blue **2,500,000 × X**; TOKEN Blue Ability Tokens **500 + 5 × (X - 1)**; DEFEAT Mantises **5** |
| Bucko Bee: Tour | B | POLLEN Blue Flower **1,000,000 × X**; POLLEN Bamboo **1,000,000 × X**; POLLEN Pine Tree **1,000,000 × X**; DEFEAT Rhino Beetles **5**; DEFEAT Mantises **3** |

#### Riley Bee

| Quest | AI | Objectives |
| --- | --- | --- |
| Riley Bee: Abilities | R | TOKEN Red Ability Tokens **1000 + 15 × (X - 1)** |
| Riley Bee: Booster | R | TOKEN Red Boost Tokens **500 + 5 × (X - 1)**; USE Red Field Booster **1** |
| Riley Bee: Clean-up | R | GOO Mushroom **250,000 × X**; GOO Strawberry **250,000 × X**; GOO Rose **250,000 × X** |
| Riley Bee: Extraction | R | POLLEN Red Clover **1,000,000 × X**; POLLEN Red Cactus **1,000,000 × X**; POLLEN Red Pumpkin **1,000,000 × X** |
| Riley Bee: Goo | R | GOO Red Flowers **2,500,000 × X** |
| Riley Bee: Medley | R | TOKEN Red Ability Tokens **250 + 5 × (X - 1)**; GOO Strawberry **500,000 × X**; POLLEN Rose **3,000,000 × X** |
| Riley Bee: Mushrooms | R | POLLEN Mushroom **3,000,000 × X** |
| Riley Bee: Petals | R | PETAL Red **250 + 10 × floor((X - 1)/4)**; PETAL Red in Clover **10 + 5 × floor((X - 1)/20)**; PETAL Red in Spider **10** |
| Riley Bee: Picnic | R | POLLEN Mushroom **1,000,000 × X**; TOKEN Strawberry Tokens **25 + 5 × floor(X/10)**; FEED Strawberries **25 + 5 × floor(X/50)**; DEFEAT Fire Ants **5 + 10 × floor(X/10)** |
| Riley Bee: Pollen | R | POLLEN Red **10,000,000 × X** |
| Riley Bee: Rampage | R | TOKEN Rage Tokens **25 + (X - 1)**; DEFEAT Ladybugs **10**; DEFEAT Fire Ants **25 + 5 × floor(X/25)** |
| Riley Bee: Roses | R | POLLEN Rose **7,500,000 × X** |
| Riley Bee: Scavenge | R | POLLEN Red **2,500,000 × X**; TOKEN Red Ability Tokens **500 + 5 × (X - 1)**; TOKEN Strawberry Tokens **25 + 10 × floor(X/10)** |
| Riley Bee: Skirmish | R | POLLEN Mushroom **1,250,000 × X**; DEFEAT Ladybugs **10** |
| Riley Bee: Strawberries | R | POLLEN Strawberry **5,000,000 × X** |
| Riley Bee: Tango | R | POLLEN Red **2,500,000 × X**; TOKEN Red Ability Tokens **500 + 5 × (X - 1)**; DEFEAT Scorpions **5** |
| Riley Bee: Tour | R | POLLEN Mushroom **1,000,000 × X**; POLLEN Strawberry **1,000,000 × X**; POLLEN Rose **1,000,000 × X**; DEFEAT Ladybugs **5**; DEFEAT Scorpions **3** |

#### Honey Bee: General Quest - Honey Bee's Honey Hunt

| Quest | AI | Objectives |
| --- | --- | --- |
| General Quest - Honey Bee's Honey Hunt | M | TOKEN Honey Tokens **500 × n** |

#### Mother Bear

| Quest | AI | Objectives |
| --- | --- | --- |
| Treat Tutorial | M | HIVE raise Bee to Level **2**; FEED Treat **1** |
| Bonding With Bees | M | HIVE raise Bee to Level **3**; HIVE raise Bees to Level 2 **2**; FEED Treats **5** |
| Search For A Sunflower Seed | M | HIVE raise Bees to Level 3 **3**; FEED Treats **10**; FEED Sunflower Seed **1** |
| The Gist Of Jellies | M | HIVE raise Bees to Level 4 **3**; FEED Treats **15**; USE Royal Jelly **1** |
| Search For Strawberries | RM | HIVE raise Bee to Level **5**; HIVE raise Bees to Level 4 **5**; FEED Treats **20**; FEED Strawberries **5** |
| Binging On Blueberries | BM | HIVE raise Bees to Level 5 **3**; FEED Treats **30**; FEED Blueberries **10** |
| Royal Jelly Jamboree | M | HIVE raise Bee to Level **6**; HIVE raise Bees to Level 5 **5**; FEED Treats **50**; USE Royal Jellies **3** |
| Search For Sunflower Seeds | M | HIVE raise Bees to Level 6 **6**; FEED Treats **100**; FEED Sunflower Seeds **25** |
| Picking Out Pineapples | M | HIVE raise Bee to Level **7**; HIVE raise Bees to Level 6 **8**; HIVE raise Bees to Level 5 **12**; FEED Treats **250**; FEED Pineapples **25** |
| Seven To Seven | RBM | HIVE raise Bees to Level 7 **7**; FEED Treats **500**; FEED Blueberries **25**; FEED Strawberries **25** |
| Mother Bear's Midterm | RBM | HIVE raise Bees to Level 8 **3**; HIVE raise Bees to Level 7 **9**; HIVE raise Bees to Level 6 **15**; FEED Treats **1000**; FEED Sunflower Seeds **30**; FEED Pineapples **30**; FEED Strawberries **30**; FEED Blueberries **30** |
| Eight To Eight | M | HIVE raise Bees to Level 8 **8**; FEED Treats **2500**; FEED Sunflower Seeds **100**; USE Royal Jellies **8** |
| Sights On The Stars | RM | HIVE raise Bees to Level 9 **3**; FEED Treat **5000**; FEED Strawberry **200** |
| The Family Final | RBM | HIVE raise Bee to Level **10**; HIVE raise Bees to Level 9 **5**; HIVE raise Bees to Level 8 **15**; FEED Treat **10000**; FEED Sunflower Seed **250**; FEED Pineapple **250**; FEED Strawberry **250**; FEED Blueberry **250** |

#### Onett

| Quest | AI | Objectives |
| --- | --- | --- |
| Star Journey 1 | M | POLLEN White **25,000,000**; POLLEN Pumpkin **10,000,000**; POLLEN Pineapple **5,000,000**; POLLEN Dandelion **2,500,000**; GOO White Flowers **1,000,000**; TOKEN Haste Tokens **2,500**; TOKEN Honey Tokens **100**; DEFEAT Giant Ants **10**; DEFEAT Werewolves **5** |
| Star Journey 2 | RM | POLLEN Red **50,000,000**; POLLEN Rose **25,000,000**; POLLEN Strawberry **12,500,000**; POLLEN Mushroom **6,250,000**; GOO Red Flowers **5,000,000**; TOKEN Red Boost Tokens **5,000**; TOKEN Strawberry Tokens **150**; TOKEN Honey Tokens **500**; DEFEAT Fire Ants **100**; DEFEAT Ladybugs **100**; USE Red Portal **10**; USE Red Field Booster **5** |
| Star Journey 3 | BM | POLLEN Blue **100,000,000**; POLLEN Pine Tree **50,000,000**; POLLEN Bamboo **25,000,000**; POLLEN Blue Flower **12,500,000**; GOO Blue Flowers **10,000,000**; TOKEN Blue Boost Tokens **7,500**; TOKEN Blueberry Tokens **250**; TOKEN Honey Tokens **1,000**; DEFEAT Flying Ants **200**; DEFEAT Rhino Beetles **200**; DEFEAT King Beetle **1**; USE Blue Portal **20**; USE Blue Field Booster **10** |
| Star Journey 4 | RBM | POLLEN White **250,000,000**; GOO Sunflower **15,000,000**; GOO Pineapple **15,000,000**; GOO Pumpkin **15,000,000**; TOKEN Focus Tokens **5,000**; TOKEN Token Links **5,000**; TOKEN Honey Tokens **5,000**; DEFEAT Army Ants **150**; DEFEAT Mantises **30**; DEFEAT Scorpions **30**; DEFEAT King Beetles **3**; DEFEAT Tunnel Bear **1** |
| Star Journey 5 | RBM | POLLEN White **1,000,000,000**; POLLEN Red **1,000,000,000**; POLLEN Blue **1,000,000,000**; POLLEN Spider **100,000,000**; GOO White Flowers **25,000,000**; GOO Cactus **25,000,000**; GOO Clover **25,000,000**; TOKEN Ability Tokens **100,000**; TOKEN Bomb Tokens **10,000**; TOKEN Baby Love Tokens **1,000**; TOKEN Honey Tokens **10,000**; DEFEAT Spiders **50**; DEFEAT Giant Ants **50**; DEFEAT King Beetles **5**; DEFEAT Tunnel Bears **5** |

#### Panda Bear: Silver Egg Quests (8)

| Quest | AI | Objectives |
| --- | --- | --- |
| Lesson on Ladybugs | R | DEFEAT Ladybug **1** |
| Rhino Rumble | B | DEFEAT Rhino Beetles **2** |
| Beetle Battle | RM | DEFEAT Rhino beetles **3**; DEFEAT Ladybugs **3** |
| Spider Slayer | M | DEFEAT Spider **1** |
| Ladybug Bonker | R | DEFEAT Ladybugs **15** |
| Spider Slayer 2 | M | DEFEAT Spiders **5** |
| Rhino Wrecking | B | DEFEAT Rhino Beetles **20** |
| Final Showdown | RBM | DEFEAT Rhino Beetles **20**; DEFEAT Ladybugs **20**; DEFEAT Spiders **10** |

#### Panda Bear: Gold Egg Quests (4)

| Quest | AI | Objectives |
| --- | --- | --- |
| Werewolf Hunter | M | DEFEAT Werewolf **1** |
| Skirmish with Scorpions | R | DEFEAT Scorpions **15** |
| Mantis Massacre | B | DEFEAT Mantises **20** |
| The REAL Final Showdown | RBM | DEFEAT Rhino Beetles **10**; DEFEAT Ladybugs **10**; DEFEAT Scorpions **10**; DEFEAT Mantises **10**; DEFEAT Spiders **10**; DEFEAT Werewolves **5** |

#### Panda Bear: Diamond Egg Quest/Star Egg/Star Treat Quests/Ant Quests (15)

| Quest | AI | Objectives |
| --- | --- | --- |
| Ant Arrival | M | DEFEAT Ants **10** |
| Winged Wack Attack | M | DEFEAT Ants **15**; DEFEAT Flying Ants **10** |
| Fire Fighter | R | DEFEAT Fire Ants **15** |
| Army Ant Assault | BM | DEFEAT Ants **25**; DEFEAT Army Ants **15** |
| Colossal Combat | M | DEFEAT Giant Ants **10**; ANTS Score of in the Ant Challenge **50** |
| Eager Exterminator | RM | DEFEAT Ants **50**; DEFEAT Ladybugs **15**; DEFEAT Spiders **5**; DEFEAT Werewolf **1** |
| Leaper Lickin' | BM | DEFEAT Flying Ants **30**; DEFEAT Mantises **15**; DEFEAT Werewolves **3** |
| Colossal Combat 2 | RBM | DEFEAT Ants **50**; DEFEAT Giant Ants **20**; DEFEAT Scorpions **20**; DEFEAT Rhino Beetles **40** |
| Outrageous Onslaught | RBM | DEFEAT Ants **100**; DEFEAT Army Ants **50**; DEFEAT Ladybugs **30**; DEFEAT Mantises **20**; DEFEAT Werewolves **5** |
| Royal Rumble | RM | DEFEAT Fire Ants **100**; DEFEAT Giant Ants **30**; DEFEAT King Beetle **1**; ANTS Score of in the Ant Challenge **75** |
| Ultimate Ant Annihilation 1 | M | DEFEAT Ants **250**; DEFEAT Spiders **10**; DEFEAT Werewolves **5** |
| Ultimate Ant Annihilation 2 | RM | DEFEAT Ants **250**; DEFEAT Flying Ants **150**; DEFEAT Scorpions **50**; DEFEAT King Beetle **1** |
| Ultimate Ant Annihilation 3 | BM | DEFEAT Ants **500**; DEFEAT Army Ants **150**; DEFEAT Mantises **75**; DEFEAT King Beetle **1** |
| Ultimate Ant Annihilation 4 | RBM | DEFEAT Fire Ants **500**; DEFEAT Flying Ants **250**; DEFEAT Ladybugs **250**; DEFEAT Rhino Beetles **250**; DEFEAT King Beetle **1** |
| Ultimate Ant Annihilation 5 | BM | DEFEAT Ants **1,000**; DEFEAT Army Ants **500**; DEFEAT Giant Ants **100**; DEFEAT King Beetles **3**; DEFEAT Tunnel Bear **1**; ANTS Score of in the Ant Challenge **100** |

#### Panda Bear: Red Drive Quest

| Quest | AI | Objectives |
| --- | --- | --- |
| Ready For The Red Drive? | RM | HIVE reach Total Red Pollen Collected **500,000,000**; ANTS Diamond Amulet in the Ant Challenge **1**; ITEM Bronze Amulet in the Stick Bug Challenge **1**; HIT Get Blown Away by Windy Bee **50**; DEFEAT King Beetle **1** |

#### Polar Bear

| Quest | AI | Objectives |
| --- | --- | --- |
| Polar Bear: Spooky Stew | RM | POLLEN Spider **90,000**; POLLEN Mushroom **65,000**; DEFEAT Spiders **2**; DEFEAT Werewolf **1** |
| Polar Bear: Scorpion Salad | R | POLLEN Rose **300,000**; DEFEAT Scorpions **12** |
| Polar Bear: Strawberry Skewers | RB | POLLEN Strawberry **120,000**; POLLEN Bamboo **90,000**; DEFEAT Scorpions **8** |
| Polar Bear: Trail Mix | M | POLLEN Sunflower **50,000**; POLLEN Pineapple **160,000** |
| Polar Bear: Pumpkin Pie | BM | POLLEN Pumpkin **150,000**; POLLEN Sunflower **60,000**; DEFEAT Mantises **8** |
| Polar Bear: Beetle Brew | RBM | POLLEN Pineapple **140,000**; POLLEN Dandelion **40,000**; DEFEAT Ladybugs **8**; DEFEAT Rhino Beetles **8** |
| Polar Bear: Aromatic Pie | RB | POLLEN Rose **120,000**; POLLEN Pine Tree **120,000**; DEFEAT Mantises **6**; DEFEAT Ladybugs **6** |
| Polar Bear: Spiced Kebab | BM | POLLEN Clover **50,000**; POLLEN Bamboo **120,000**; DEFEAT Werewolfs **2** |
| Polar Bear: Candied Beetles | RB | POLLEN Strawberry **150,000**; POLLEN Blue Flower **25,000**; DEFEAT Rhino Beetles **16** |
| Polar Bear: Mantis Meatballs | B | POLLEN Pine Tree **300,000**; DEFEAT Mantises **12** |
| Polar Bear: Spider Pot-Pie | RM | POLLEN Mushroom **160,000**; DEFEAT Spiders **3** |
| Polar Bear: Exotic Salad | RBM | POLLEN Cactus **80,000**; POLLEN Rose **60,000**; POLLEN Blue Flower **40,000**; POLLEN Clover **40,000** |
| Polar Bear: High Protein Bug Bar | RBM | POLLEN Sunflower **180,000**; DEFEAT Mantises **4**; DEFEAT Scorpions **4**; DEFEAT Spider **1** |
| Polar Bear: Teriyaki Jerky | M | POLLEN Pineapple **110,000**; POLLEN Spider **80,000**; DEFEAT Werewolf **1** |
| Polar Bear: Thick Smoothie | RM | POLLEN Strawberry **85,000**; POLLEN Pumpkin **85,000** |
| Polar Bear: Ladybug Poppers | RB | POLLEN Blue Flower **220,000**; DEFEAT Ladybugs **30** |
| Polar Bear: Extreme Stir-Fry | RBM | POLLEN Cactus **220,000**; POLLEN Bamboo **160,000**; POLLEN Dandelion **80,000**; DEFEAT Spiders **2**; DEFEAT Scorpions **6**; DEFEAT Werewolves **2** |
| Polar Bear: Prickly Pears | M | POLLEN Cactus **430,000** |
| Polar Bear: Mashed Blooms | BM | POLLEN Pumpkin **90,000**; PETAL White **100**; PETAL Cyan **10**; DEFEAT Spider **1** |
| Polar Bear: Petal Tabbouleh | BM | PETAL Green **50**; PETAL Pink **10**; DEFEAT Rhino Beetles **4** |

#### Black Bear: Quests to Silver Egg (6)

| Quest | AI | Objectives |
| --- | --- | --- |
| Sunflower Start | M | POLLEN Sunflower **100** |
| Dandelion Deed | M | POLLEN Dandelion **250** |
| Pollen Fetcher | M | POLLEN any **500** |
| Red Request | R | POLLEN Red **600** |
| Into The Blue | B | POLLEN Blue **1000** |
| Variety Fetcher | RBM | POLLEN Mushroom **1,000**; POLLEN Blue Flower **1,000**; POLLEN Clover **1,000** |

#### Robo Bear: Main Quest - Repairing Robo Bear

| Quest | AI | Objectives |
| --- | --- | --- |
| Main Quest - Repairing Robo Bear | M | ROBO Red Drive **1**; ROBO White Drive **1**; ROBO Blue Drive **1**; ROBO Glitched Drive **1** |

#### Science Bear: Initial Quest List (16)

| Quest | AI | Objectives |
| --- | --- | --- |
| Preliminary Research | RBM | DISCOVER Bee Types **5**; POLLEN White **20,000**; POLLEN Strawberry **10,000**; POLLEN Bamboo **10,000** |
| Biology Study | RBM | DISCOVER Bee Types **6**; POLLEN Red **30,000**; POLLEN Clover **20,000**; DEFEAT Ladybugs **8**; DEFEAT Rhino Beetles **8** |
| Proving The Hypothesis | BM | DISCOVER Bee Types **7**; POLLEN Blue **35,000**; POLLEN Pineapple **35,000**; DEFEAT Rhino Beetles **9**; DEFEAT Mantises **3** |
| Bear Botany | BM | DISCOVER Bee Types **8**; POLLEN Dandelion **25,000**; POLLEN Sunflower **25,000**; POLLEN Blue Flower **25,000**; DEFEAT Spiders **2** |
| Kingdom Collection | RBM | DISCOVER Bee Types **9**; POLLEN Bamboo **75,000**; POLLEN Mushroom **35,000**; DEFEAT Spiders **2** |
| Defensive Adaptions | RBM | DISCOVER Bee Types **10**; POLLEN Cactus **60,000**; POLLEN Rose **60,000**; DEFEAT Rhino Beetles **6**; DEFEAT Scorpions **4** |
| Benefits Of Technology | BM | DISCOVER Bee Types **11**; POLLEN Pumpkin **75,000**; POLLEN Pine Tree **75,000**; DEFEAT Mantises **2**; DEFEAT Werewolf **1** |
| Spider Study | M | DISCOVER Bee Types **12**; POLLEN White **120,000**; DEFEAT Spiders **4** |
| Roses And Weeds | RM | DISCOVER Bee Types **13**; POLLEN Rose **100,000**; POLLEN Dandelion **30,000**; DEFEAT Ladybugs **10**; DEFEAT Werewolf **1** |
| Blue Review | BM | DISCOVER Bee Types **14**; POLLEN Pine Tree **115,000**; POLLEN Blue Flower **35,000**; DEFEAT Rhino Beetles **12**; DEFEAT Mantises **8** |
| Ongoing Progress | RM | DISCOVER Bee Types **15**; POLLEN White **125,000**; POLLEN Strawberry **65,000**; POLLEN Cactus **65,000**; DEFEAT Scorpions **3**; DEFEAT Spiders **3** |
| Red / Blue Duality | RBM | DISCOVER Bee Types **16**; POLLEN Red **240,000**; POLLEN Blue **240,000**; POLLEN Clover **240,000**; TOKEN Red Boost Tokens **100**; TOKEN Blue Boost Tokens **100** |
| Costs Of Computation | RBM | DISCOVER Bee Types **17**; POLLEN Red **240,000**; POLLEN Blue **240,000**; POLLEN Pumpkin **422,000**; POLLEN Spider **244,000**; DEFEAT Rhino Beetles **16**; DEFEAT Scorpions **8**; DEFEAT Werewolves **2** |
| Pollination Practice | BM | DISCOVER Bee Types **18**; POLLEN any **870,000**; POLLEN Pineapple **435,000**; DEFEAT Mantises **13** |
| Optimizing Abilities | BM | DISCOVER Bee Types **19**; POLLEN Blue **820,020**; POLLEN White **720,020**; POLLEN Sunflower **320,020**; TOKEN Haste Tokens **100**; TOKEN Focus Tokens **100**; DEFEAT Spiders **3** |
| Ready For Infrared | RM | DISCOVER Bee Types **20**; POLLEN Red **1,818,181**; POLLEN Strawberry **636,363**; POLLEN Mushroom **424,242**; TOKEN Red Boost Tokens **313**; DEFEAT Ladybugs **16**; DEFEAT Scorpions **10** |

#### Science Bear: Translator Quest List (15)

| Quest | AI | Objectives |
| --- | --- | --- |
| Breaking Down Badges | BM | DISCOVER Bee Types **21**; BADGE Sunflower Badge **1**; BADGE Battle Badges **2**; BADGE Bamboo Badges **2**; POLLEN Bamboo **2,525,252**; TOKEN Blue Boost Tokens **524**; DEFEAT Rhino Beetles **24** |
| Subsidized Agriculture | RM | DISCOVER Bee Types **22**; TOKEN Sprout Tokens **150**; TOKEN Strawberry Tokens **100**; TOKEN Pineapple Tokens **100** |
| Meticulously Crafted | M | DISCOVER Bee Types **23**; BADGE Badges **15**; CRAFT Ingredients with the Blender **10**; POLLEN Pumpkin **3,333,333**; POLLEN Cactus **3,333,333** |
| Smart, Not Hard | RBM | DISCOVER Bee Types **24**; USE Field Booster **1**; USE Red Field Booster **1**; USE Blue Field Booster **1**; CRAFT Ingredients with the Blender **14**; POLLEN White **4,444,444**; POLLEN Blue **4,444,444**; POLLEN Red **4,444,444** |
| Limits of Language | M | DISCOVER Bee Types **25**; BADGE Hotshot Badges **10**; TOKEN Token Link Tokens **250**; POLLEN Dandelion **5,000,000**; CRAFT Ingredients with the Blender **50**; DEFEAT Ants **50** |
| Patterns and Probability | M | DISCOVER Bee Types **26**; TOKEN Sparkles Tokens **77**; POLLEN Clover **7,777,777**; DEFEAT Vicious Bees **7**; CRAFT Ingredients with the Blender **7**; USE Royal Jellies **7** |
| Chemical Analysis | RBM | DISCOVER Bee Types **27**; GOO White Flowers **270,000**; GOO Red Flowers **270,000**; GOO Blue Flowers **270,000**; GOO Sunflower **270,000**; POLLEN Sunflower **2,700,000**; POLLEN Blue Flower **2,700,000**; CRAFT Ingredients with the Blender **27**; DEFEAT Ladybugs **27** |
| Mark Mechanics | RBM | DISCOVER Bee Types **28**; TOKEN Mark Tokens **282**; POLLEN Pine Tree **28,282,828**; POLLEN Mushroom **2,828,282**; DEFEAT Fire Ants **28**; CRAFT Ingredients with the Blender **28**; DEFEAT Werewolves **2** |
| Meditating On Phenomenon | RBM | DISCOVER Bee Types **29**; TOKEN Red Ability Tokens **2,000**; TOKEN Blue Ability Tokens **2,000**; TOKEN Red Boost Tokens **200**; TOKEN Blue Boost Tokens **200**; POLLEN Clover **2,000,000**; POLLEN Spider **2,000,000**; POLLEN Bamboo **2,000,000**; POLLEN Strawberry **2,000,000**; POLLEN Pineapple **2,000,000**; POLLEN Pumpkin **2,000,000**; POLLEN Cactus **2,000,000**; POLLEN Rose **2,000,000**; POLLEN Pine Tree **2,000,000**; POLLEN Mountain Top **2,000,000**; POLLEN Red **20,000,000**; POLLEN Blue **20,000,000**; CRAFT Ingredients with Blender **20**; DEFEAT Rhino Beetles **20**; DEFEAT Ladybugs **20** |
| Beesperanto | RBM | DISCOVER Bee Types **30**; ITEM Carpenter Bee **1**; TOKEN Sunflower Seed Tokens **200**; TOKEN Pineapple Tokens **400**; POLLEN White **40,000,000**; GOO Strawberry **800,000**; GOO Bamboo **800,000**; GOO Pineapple **800,000**; TOKEN Ability Tokens **16,000**; USE Royal Jellies **32**; CRAFT Ingredients with the Blender **64**; TOKEN Focus Tokens **1,280** |
| Hive Minded Bias | RM | DISCOVER Bee Types **31**; POLLEN Cactus **44,444,444**; POLLEN Spider **44,444,444**; POLLEN Ant **444,444**; FEED Moon Charms **44**; USE Stingers **4**; USE Enzymes **1**; USE Oil **1**; TOKEN Inspire Tokens **44**; DEFEAT Fire Ants **44**; CRAFT Ingredients with the Blender **44**; DEFEAT King Beetle **1** |
| Mushroom Measurement Monotony | RM | DISCOVER Bee Types **32**; POLLEN Mushroom **150,000,000** |
| The Power Of Information | RBM | DISCOVER Bee Types **33**; POLLEN White **330,000,000**; GOO any **11,000,000**; DEFEAT Army Ants **110**; TOKEN Bomb Tokens **5,500**; TOKEN Token Link Tokens **3,300**; TOKEN Mark Tokens **880**; TOKEN Tokens from Sparkles **440**; USE Strawberry Dispenser **3**; USE Blueberry Dispenser **3**; USE Glue Dispenser **1**; CRAFT Ingredients with the Blender **22**; DEFEAT Vicious Bees **5**; DEFEAT Tunnel Bear **1** |
| Testing Teamwork | M | DISCOVER Bee Types **34**; GOO Clover **50,000,000**; TOKEN Sprout Tokens **500**; TOKEN Tokens from Stick Bug Defense Totems **50**; TOKEN Tokens from Stick Nymphs **500**; TOKEN Tokens from Festive Gifts **500** |
| Epistemological Endeavor | RBM | DISCOVER Bee Types **35**; POLLEN Sunflower **268,435,456**; POLLEN Pineapple **268,435,456**; POLLEN Pumpkin **268,435,456**; TOKEN Honey Tokens **4,096**; TOKEN Boost Tokens **4,096**; TOKEN Focus Tokens **4,096**; TOKEN Melody Tokens **512**; TOKEN Rage Tokens **512**; FEED Moon Charms **101**; USE Glue **10**; USE Blue Extracts **10**; USE Red Extracts **10**; CRAFT Ingredients with the blender **101**; DEFEAT Rhino Beetles **101**; DEFEAT Werewolves **10**; DEFEAT Tunnel Bear **1** |

#### Science Bear: Drive Quest List

| Quest | AI | Objectives |
| --- | --- | --- |
| Repairing The White Drive | M | HIVE reach Total White Pollen **268,435,456**; POLLEN any via Spark Staff **16,777,216**; TOKEN Mark Tokens **512**; ANOMALY chase Fireflies **256**; USE Field Booster **4**; ITEM Soft Waxes **12**; ITEM Micro-Converters **4**; ITEM Glue **1** |
| Corrupting The Glitched Drive  | M | TOKEN Duped Ability Tokens **1,024**; POLLEN any via Bombs **134,217,728**; POLLEN any via Porcelain Dipper Beams **67,108,864**; POLLEN any via Spark Staff **33,554,432**; CRAFT Ingredients with the Blender **128**; DEFEAT Tunnel Bears **2**; ITEM Hard Waxes **12**; ITEM Micro-Converters **8**; ITEM Glue **4** |

#### Spirit Bear: Quests (30)

| Quest | AI | Objectives |
| --- | --- | --- |
| Spirit's Starter (1) | M | POLLEN White **20,000,000**; POLLEN Mountain Top **50,000,000**; POLLEN Dandelion **10,000,000**; GOO White Flowers **1,000,000**; TOKEN Honey Tokens **300**; TOKEN Sunflower Seed Tokens **100** |
| The First Offering (2) | BM | POLLEN White **30,000,000**; POLLEN Pumpkin **30,000,000**; POLLEN Clover **30,000,000**; GOO Blue Flowers **2,000,000**; TOKEN Blueberry Tokens **100**; TOKEN Inspire Tokens **25**; DONATE Cloud Vial **1** |
| Rules of The Road (3) | RM | POLLEN White **40,000,000**; POLLEN Pineapple **40,000,000**; POLLEN Rose **40,000,000**; GOO Red Flowers **3,000,000**; TOKEN Strawberry Tokens **150**; TOKEN Tokens from Leaves **50**; DONATE Sunflower Seeds **100** |
| QR Quest (4) | BM | POLLEN White **50,000,000**; POLLEN Bamboo **50,000,000**; POLLEN Spider **30,000,000**; GOO any **6,000,000**; TOKEN Gumdrops Tokens **5**; TOKEN Tokens from Sparkles **25**; DONATE Blueberries **150** |
| Pleasant Pastimes (5) | RM | BADGE Ace Badges **15**; POLLEN White **60,000,000**; POLLEN Pepper **80,000,000**; POLLEN Sunflower **30,000,000**; GOO White Flowers **4,000,000**; TOKEN Honey Tokens **500**; TOKEN Jelly Bean Tokens **50**; MEMORY Pairs in Memory Match Games **5** |
| Nature's Lessons (6) | RBM | BADGE Master Badge **1**; POLLEN White **80,000,000**; POLLEN Pine Tree **100,000,000**; POLLEN Mushroom **50,000,000**; GOO Blue Flowers **10,000,000**; USE Magic Bean **1**; FEED Blueberries **250**; TOKEN Moon Charm Tokens **25**; DONATE Sunflower Seeds **250** |
| The Gifts Of Life (7) | RM | BADGE Master Badges **2**; POLLEN White **100,000,000**; POLLEN Cactus **120,000,000**; POLLEN Strawberry **80,000,000**; GOO Dandelion **3,000,000**; TOKEN Inspire Tokens **50**; TOKEN Tokens from Festive Gifts **100**; TOKEN Treat Tokens **300**; TOKEN Royal Jelly Tokens **10**; DONATE Pineapples **300** |
| Out-Questing Questions (8) | BM | BADGE Master Badges **4**; POLLEN White **120,000,000**; POLLEN Pumpkin **100,000,000**; POLLEN Blue Flower **80,000,000**; GOO any **25,000,000**; TOKEN Pineapple Tokens **200**; TOKEN Tokens from Sparkles **80**; DONATE Oils **5**; MEMORY Pairs in Memory Match Games **10** |
| Forcefully Friendly (9) | RBM | BADGE Master Badges **6**; POLLEN White **140,000,000**; POLLEN Rose **160,000,000**; POLLEN Pineapple **60,000,000**; POLLEN Stump **20,000,000**; GOO Red Flowers **15,000,000**; USE Field Dice **10**; FEED Treats **500**; QUESTS Polar Bear Quest **1**; TOKEN Tokens from Sprouts **200**; DONATE Blue Extracts **3**; DONATE Red Extracts **3** |
| Sway Away (10) | RBM | BADGE Master Badges **10**; POLLEN White **150,000,000**; POLLEN Mountain Top **150,000,000**; POLLEN Clover **50,000,000**; POLLEN Sunflower **50,000,000**; GOO White Flowers **20,000,000**; TOKEN Tokens from Wild Windy Bee **250**; TOKEN Jelly Bean Tokens **100**; DONATE Red Extracts **5**; DONATE Blue Extracts **5** |
| Memories of Memories (11) | BM | BADGE Master Badges **11**; POLLEN White **180,000,000**; POLLEN Bamboo **150,000,000**; POLLEN Spider **90,000,000**; GOO Blue Flowers **20,000,000**; TOKEN Honey Tokens **1,000**; TOKEN Tokens from Leaves **100**; DONATE Sunflower Seeds **500**; USE Wealth Clock **3**; MEMORY Pairs in Memory Match Games **10** |
| Beans Becoming (12) | RM | BADGE Master Badges **12**; POLLEN White **200,000,000**; POLLEN Pumpkin **160,000,000**; POLLEN Mushroom **120,000,000**; GOO Mushroom **15,000,000**; TOKEN Inspire Tokens **100**; USE Magic Bean **1**; TOKEN Tokens from Sprouts **400**; TOKEN Jelly Bean Tokens **50**; DONATE Red Extracts **10** |
| Do You Bee-lieve in Magic? (13) | BM | BADGE Master Badges **13**; POLLEN White **230,000,000**; POLLEN Pine Tree **220,000,000**; POLLEN Pineapple **200,000,000**; GOO any **40,000,000**; TOKEN Tokens from Sparkles **150**; USE Moon Amulet Generator **1**; USE Special Sprout Summoner **1**; USE Honeystorm Summoner **1**; DONATE Blue Extracts **10** |
| The Ways Of The Winds / The Wind And Its Ways (14) | RBM | BADGE Master Badges **14**; POLLEN White **250,000,000**; POLLEN Cactus **260,000,000**; POLLEN Blue Flower **180,000,000**; GOO Red Flowers **25,000,000**; TOKEN Blueberry Tokens **400**; USE Cloud Vials **3**; DONATE Gold Egg **1** |
| Beauty Duty (15) | RM | BADGE Master Badges **15**; POLLEN White **300,000,000**; POLLEN Coconut **150,000,000**; POLLEN Rose **150,000,000**; POLLEN Dandelion **100,000,000**; GOO Dandelion **15,000,000**; TOKEN Treat Tokens **500**; TOKEN Royal Jelly Tokens **25**; TOKEN Tokens from Leaves **250**; TOKEN Jelly Bean Tokens **150** |
| Witness Grandeur (16) | BM | POLLEN White **350,000,000**; POLLEN Mountain Top **300,000,000**; POLLEN Spider **150,000,000**; GOO White Flowers **30,000,000**; TOKEN Inspire Tokens **150**; TOKEN Honey Tokens **1,500**; DONATE Blueberries **500**; DONATE Oil **1** |
| Beeternity (17) | RM | POLLEN White **400,000,000**; POLLEN Pepper **300,000,000**; POLLEN Pumpkin **250,000,000**; GOO Red Flowers **50,000,000**; USE Red Extracts **5**; ITEM Falling Coconuts **20**; TOKEN Sunflower Seed Tokens **300**; TOKEN Pineapple Tokens **300**; USE Wealth Clock **3**; MEMORY Pairs in Memory Match Games **10**; DONATE Tropical Drinks **5** |
| A Breath Of Blue (18) | BM | POLLEN White **450,000,000**; POLLEN Pine Tree **400.000.000**; POLLEN Bamboo **300,000,000**; GOO Stump **25,000,000**; USE Blue Extracts **5**; USE Field Dice **10**; TOKEN Tokens from Sprouts **600**; DONATE Basic Egg **1**; DONATE Treats **5,000** |
| Glory Of Goo (19) | RM | POLLEN White **500,000,000**; POLLEN Mushroom **300,000,000**; POLLEN Sunflower **250,000,000**; GOO any **150,000,000**; GOO White Flowers **50,000,000**; TOKEN Sunflower Seed Tokens **300**; TOKEN Gumdrops Tokens **30**; TOKEN Tokens from Sparkles **200**; DONATE Glues **3**; DONATE Sunflower Seeds **300** |
| Tickle The Wind (20) | M | POLLEN White **500,000,000**; POLLEN Mountain Top **1,000,000,000**; POLLEN Coconut **250,000,000**; POLLEN Dandelion **150,000,000**; GOO any **100,000,000**; TOKEN Honey Tokens **2,000**; TOKEN Tokens from Wild Windy Bee **500**; TOKEN Jelly Bean Tokens **200** |
| Rhubarb That Could Have Been (21) | BM | POLLEN White **700,000,000**; POLLEN Pineapple **500,000,000**; POLLEN Clover **400,000,000**; GOO Blue Flowers **60,000,000**; TOKEN Oil Token **1**; TOKEN Tokens from Sprouts **800**; FEED Blueberries **250**; DONATE Gold Egg **1**; DONATE Oils **10**; MEMORY Pairs in Memory Match Games **15** |
| Dreams Of Being A Bee (22) | RM | POLLEN White **1,000,000,000**; POLLEN Strawberry **800,000,000**; POLLEN Cactus **700,000,000**; GOO Red Flowers **100,000,000**; TOKEN Red Extract Token **1**; TOKEN Tokens from Leaves **300**; USE Field Dice **10**; USE Moon Amulet Generator **1**; USE Wealth Clock **5**; DONATE Royal Jellies **50**; DONATE Red Extracts **10** |
| The Sky Over The Stump (23) | RBM | POLLEN White **1,300,000,000**; POLLEN Rose **1,000,000,000**; POLLEN Stump **700,000,000**; GOO White Flowers **200,000,000**; TOKEN Gumdrop Tokens **50**; TOKEN Glue Token **1**; USE Cloud Vials **3**; DONATE Cloud Vials **3**; DONATE Glues **10** |
| Space Oblivion (24) | RBM | POLLEN White **1,600,000,000**; POLLEN Pumpkin **800,000,000**; POLLEN Blue Flower **700,000,000**; GOO Mountain Top **100,000,000**; TOKEN Treat Tokens **1,000**; TOKEN Tokens from Sparkles **250**; TOKEN Inspire Tokens **250**; DONATE Sunflower Seeds **1,000**; DONATE Red Extracts **10** |
| Pollenpalooza (25) | M | POLLEN White **2,000,000,000**; POLLEN Clover **1,200,000,000**; POLLEN Coconut **1,000,000,000**; POLLEN Sunflower **500,000,000**; GOO Sunflower **80,000,000**; ITEM Falling Coconuts **50**; FEED Sunflower Seeds **1,000**; TOKEN Tokens from Leaves **350**; TOKEN Jelly Bean Tokens **250**; DONATE Basic Egg **1** |
| Dancing With Stick Bug (26) | BM | BADGE Grandmaster Badge **1**; POLLEN White **3,000,000,000**; POLLEN Pine Tree **2,000,000,000**; POLLEN Cactus **1,300,000,000**; POLLEN Spider **1,000,000,000**; GOO Blue Flowers **300,000,000**; TOKEN Tokens from Stick Nymphs **2,000**; TOKEN Honey Tokens **3,000**; FEED Pineapples **1,000**; DONATE Oils **25**; MEMORY Pairs in Memory Match Games **25** |
| Bear Without Despair (27) | RBM | BADGE Grandmaster Badges **2**; POLLEN White **4,000,000,000**; POLLEN Strawberry **2,400,000,000**; POLLEN Pineapple **1,800,000,000**; POLLEN Stump **1,000,000,000**; GOO Red Flowers **400,000,000**; FEED Strawberries **1,000**; TOKEN Enzymes Tokens **5**; TOKEN Gumdrops Tokens **100**; TOKEN Tokens from Sprouts **1,000**; USE Moon Amulet Generator **1**; USE Wealth Clock **5**; DONATE Blue Extracts **25** |
| Spirit Spree (28) | RM | BADGE Grandmaster Badges **3**; POLLEN White **6,000,000,000**; POLLEN Pumpkin **3,000,000,000**; POLLEN Mushroom **3,000,000,000**; POLLEN Rose **2,000,000,000**; GOO Pumpkin **300,000,000**; FEED Sunflower Seeds **1,000**; TOKEN Oil Tokens **5**; ITEM Falling Coconuts **100**; TOKEN Inspire Tokens **500**; DONATE Strawberries **1,500**; DONATE Basic Egg **1**; DONATE Silver Egg **1**; DONATE Gold Egg **1** |
| Echoing Call (29) | RBM | BADGE Grandmaster Badges **4**; POLLEN White **8,000,000,000**; POLLEN Pepper **6,000,000,000**; POLLEN Bamboo **5,000,000,000**; POLLEN Blue Flower **2,000,000,000**; GOO any **1,000,000,000**; FEED Blueberries **1,000**; USE Field Dice **20**; TOKEN Red Extract Tokens **5**; TOKEN Blue Extract Tokens **5**; TOKEN Tokens from Leaves **500**; DONATE Glues **25**; DONATE Tropical Drinks **25**; MEMORY Pairs in Memory Match Games **25** |
| Spring Out Of The Mountain (30) | BM | BADGE Grandmaster Badges **5**; POLLEN White **10,000,000,000**; POLLEN Mountain Top **10,000,000,000**; POLLEN Coconut **6,000,000,000**; POLLEN Stump **4,000,000,000**; POLLEN Dandelion **3,000,000,000**; GOO White Flowers **1,000,000,000**; TOKEN Jelly Bean Tokens **500**; TOKEN Royal Jelly Tokens **100**; TOKEN Tokens from Wild Windy Bee **1000**; DONATE Cloud Vials **50** |

#### Sticker-Seeker: Seeker Stickers requirement

| Quest | AI | Objectives |
| --- | --- | --- |
| Seeker Stickers requirement | M | STICKER Seeker Stickers Hidden in the 5 Bee Zone **2** |
| Seeker Stickers requirement | M | STICKER Seeker Stickers Hidden in the 10 Bee Zone **2** |
| Seeker Stickers requirement | M | STICKER Seeker Stickers Hidden in the Starter Zone **2** |
| Seeker Stickers requirement | M | STICKER Seeker Stickers Hidden in the 20 Bee Zone or the 5 Bee Zone **2** |
| Seeker Stickers requirement | M | STICKER Seeker Stickers Hidden in the 10 Bee Zone or the Starter Zone **3** |
| Seeker Stickers requirement | M | STICKER Seeker Stickers Hidden in the 5 Bee Zone or the 10 Bee Zone **3** |
| Seeker Stickers requirement | M | STICKER Seeker Stickers Hidden in HQs **3** |
| Seeker Stickers requirement | M | STICKER Seeker Stickers Hidden in the 5 Bee Zone or the 20 Bee Zone **3** |
| Seeker Stickers requirement | M | STICKER Seeker Stickers Hidden in the Starter Zone or 10 Bee Zone **3** |
| Seeker Stickers requirement | M | STICKER Seeker Stickers Hidden in Zones that require 10 Bees or less **3** |
| Seeker Stickers requirement | M | STICKER Seeker Stickers Hidden in the 25 Bee Zone **4** |
| Seeker Stickers requirement | M | STICKER Seeker Stickers Hidden in the 10 Bee Zone or the 15 Bee Zone **4** |
| Seeker Stickers requirement | M | STICKER Seeker Stickers Hidden in Shops **4** |
| Seeker Stickers requirement | M | STICKER Seeker Stickers Hidden in the 15 Bee Zone or the 20 Bee Zone **4** |
| Seeker Stickers requirement | M | STICKER Seeker Stickers Hidden in Zones that require 15 Bees or less **4** |
| Seeker Stickers requirement | M | STICKER Seeker Stickers Hidden in the Starter Zone or the 25 Bee Zone **4** |
| Seeker Stickers requirement | M | STICKER Seeker Stickers Hidden in the 15 Bee Zone or HQs **4** |
| Seeker Stickers requirement | M | STICKER Seeker Stickers Hidden in the 5 Bee Zone, the 10 Bee Zone, or the 25 Bee Zone **4** |
| Seeker Stickers requirement | M | STICKER Seeker Stickers Hidden in the Starter Zone or the 20 Bee Zone **4** |
| Seeker Stickers requirement | M | STICKER Seeker Stickers Hidden in Zones that require up to 20 Bees **4** |
| Seeker Stickers requirement | M | STICKER Seeker Stickers Hidden in the 25 Bee Zone or the 30 Bee Zone **5** |
| Seeker Stickers requirement | M | STICKER Seeker Stickers Hidden in Zones that require 15 Bees or less **4** |
| Seeker Stickers requirement | M | STICKER Seeker Stickers Hidden in the 20 Bee Zone, the 25 Bee Zone, or HQs **4** |
| Seeker Stickers requirement | M | STICKER Seeker Stickers Hidden in the Starter Zone **5** |
| Seeker Stickers requirement | M | STICKER Seeker Stickers Hidden in the 5 Bee Zone or the 10 Bee Zone **5** |
| Seeker Stickers requirement | M | STICKER Seeker Stickers Hidden in Zones that require up to 30 Bees **5** |

#### Sticker-Seeker: Other requirements

| Quest | AI | Objectives |
| --- | --- | --- |
| Other requirements | M | STICKER Stickers (without Trading) **6 or 20** |
| Other requirements | M | STICKER Stickers to the Public Sticker Board **1 or 7** |
| Other requirements | M | STICKER Sticker Tokens **3 or 12** |
| Other requirements | M | STICKER Stickers from Sprouts **1 or 3** |
| Other requirements | M | STICKER Hidden Stickers on Surfaces around the Map **7 or 8** |
| Other requirements | M | STICKER Stickers spawned by your Tool while Gathering **1 or 5** |
| Other requirements | M | STICKER Sticker from Leaves **1** |
| Other requirements | M | STICKER Stickers found by your Bees while Gathering **1 or 3** |
| Other requirements | M | STICKER Stickers with the Sticker Printer **1 or 3** |
| Other requirements | M | STICKER Stickers from Puffshrooms **1 or 2** |
| Other requirements | M | STICKER Sticker from Wild Windy Bee **1** |
| Other requirements | M | STICKER Stickers **5 or 25** |
| Other requirements | M | STICKER Stickers from Planters **1 or 3** |
| Other requirements | M | STICKER Sticker from Fireflies **1** |
| Other requirements | M | STICKER Sticker from the Public Sticker Board **1** |

## 3. Beesmas pattern set

### 3.1 Quests


#### 2026, recorded so far

| Giver | AI | Objectives |
| --- | --- | --- |
| Black Bear | M | HONEY any **5,000**; POLLEN White **2,500**; PETAL any **25**; TOKEN Honey Tokens **25**; TOKEN Tokens from Leaves **10**; TOKEN Snowflakes **10** |
| Brown Bear | M | POLLEN Clover **1,000,000**; TOKEN Ability Tokens **500**; TOKEN Tokens from Sprouts **250**; ITEM Bitterberries **25**; ITEM Field Dice **5**; ITEM Micro-Converters **5** |
| Dapper Bear | BM | POLLEN Blue **25,000,000**; NECTAR Hours of Refreshing Nectar **8**; NECTAR Hours of Comforting Nectar **8**; PLANTER collect Tokens from Planters **500**; PETAL Green **50**; COMBO "Leafy Landmines" Hive Combo **1**; STICKER Stickers to give to Dapper Bear. Sticker requirements may vary between players **1**; STICKER one of 2 options* **5** |
| Bucko Bee | BM | POLLEN Bamboo **500,000,000**; TOKEN Snowflakes **1,000**; PETAL Blue **500**; PETAL Cyan **100**; ANOMALY grow Bamboo Shoots **50**; ANOMALY collect Blue Extracts from Bamboo Shoots **10**; COMBO "Explosively Cool" Hive Combo **1**; COMBO "Blue Team Go!" Hive Combo **1** |
| Riley Bee | RM | POLLEN Rose **500,000,000**; ITEM Soft Waxes **100**; ANOMALY collect Hour of Flame Heat **1**; DEFEAT Fire Ants **10**; DEFEAT Brambles **500**; ANOMALY collect Red Extracts from the Rosebud **10**; COMBO "Mischief Maker" Hive Combo **1**; COMBO "Red Team Go!" Hive Combo **1** |
| Mother Bear | RBM | POLLEN Sunflower **10,000**; TOKEN Treat Tokens **100**; ITEM Strawberries **100**; ITEM Blueberries **100**; ITEM Gumdrops **100**; ITEM Moon Charms **10** |
| Onett | M | POLLEN Mountain Top **100,000,000**; TOKEN Stacks of Inspire **250**; TOKEN Lobs **250**; ANOMALY activate Anomalies **25**; RETRO Hive Combo in the Retro Swarm Challenge, then complete Round or higher **10**; COMBO Hive Combo Hotshot Badge **1**; STICKER Shining Star, Black Star, or Cyan Star Sticker to give to Onett **1** |
| Panda Bear | BM | DEFEAT Spiders **5**; DEFEAT Vicious Bees **5**; ITEM Gingerbread Bears **5**; TOKEN Snowflake Tokens **100**; BADGE Battle Badge **1**; ITEM Blueberries to give to Panda Bear **6** |
| Science Bear | M | POLLEN any via Pulsar **400,000**; POLLEN any via Electro-Magnet **150,000**; HIVE level up the Sunflower Beams **10**; HIVE give Bee a Mutation **5**; COMBO Hive Combo **1**; ANOMALY chase Fireflies **77**; STICKER one of 5 options* **1** |
| Spirit Bear | RM | POLLEN White **4,000,000,000**; GOO Rose **40,000,000**; PETAL White **4,000**; TOKEN Tokens from Wild Windy Bee **1,100**; TOKEN Lob bounces **400**; TOKEN Jelly Bean Tokens **400**; MEMORY Pairs in Memory Match Games **80**; ANOMALY grow Rosebud to Level **10**; DONATE Star Jelly **1**; STICKER one of 1 options* **1** |
| Stick Bug | BM | POLLEN Pineapple **5,000,000,000**; POLLEN Bamboo **2,000,000,000**; TOKEN Tokens from Stick Bug **5,000**; TOKEN Tokens from Stick Bug Defense Totems **4,000**; DEFEAT Tenacious Brambles **50**; HIVE "donate" "Donate" Beequips to the Nymphs by discarding them **50**; DEFEAT Cogmowers **10**; STICKER Walking Stick Nymph Sticker to give to Stick Bug **1** |

#### 2025 values, for reference only

| Giver | AI | Objectives |
| --- | --- | --- |
| Bee Bear: Beesmas Begins (1) | RM | POLLEN any **4,000**; POLLEN Dandelion **200**; POLLEN Red **200**; TOKEN Snowflakes **5** |
| Bee Bear: Blooms For Beesmas (2) | BM | POLLEN Blue **2,500**; TOKEN Ability Tokens **25**; PETAL Petals **50** |
| Bee Bear: Time To Decorate (3) | M | POLLEN Clover **20,000**; POLLEN White **10,000**; POP Level 3+ Blooms **10**; PETAL Green **10**; DEFEAT Spider **1**; HIVE give Present to NPCs **1** |
| Bee Bear: A Season For Stickers (4) | RM | PETAL any **250**; PETAL Pink **50**; ITEM Strawberries **50**; STICKER Sticker (without Trading) **1**; STICKER Sticker to your Hive **1**; POLLEN Red **100,000**; TOKEN Bomb Tokens **100** |
| Bee Bear: Searching for Snowflakes (5) | BM | POP Level 4+ Blooms **10**; PETAL Petals in the Spider Field **50**; PETAL Petals in the Pineapple Patch **50**; TOKEN Snowflakes **100**; DEFEAT Mantis **3**; USE Gift Boxes **2**; VISIT Admire Black Bear's Honey Wreath **2**; SHOP Bee Bear's Catalog item **1**; POLLEN White **100,000**; GOO any **5,000** |
| Bee Bear: Let Beesmas Joy Sprout (6) | M | PETAL Yellow **300**; PETAL Violet **50**; ITEM Gumdrops **10**; DEFEAT Spiders **3**; DEFEAT Level Snowbear **5**; POLLEN Sunflower **250,000**; TOKEN Tokens from Sprouts **50** |
| Bee Bear: The Presents of Planters (7) | RBM | POLLEN Bamboo **800,000**; POLLEN Mushroom **500,000**; NECTAR Hours of Nectar **2**; PLANTER collect Tokens from Planters in the Bamboo Field **25**; PLANTER collect Tokens from Planters in the Mushroom Field **25**; TOKEN Tokens from Sparkles **200**; TOKEN Snowflakes **50**; POP Level + Bloom **7**; DEFEAT Werewolfs **2**; VISIT Admire Black Bear's Honey Wreath **3** |
| Bee Bear: Slaying the Slimey Scrooges (8) | BM | DAMAGE Deal Damage with the Slingshot **10,000**; RETRO Bloxiade in the Retro Swarm Challenge **1**; RETRO Round in the Retro Swarm Challenge **8**; PETAL Cyan Petals **50**; SHOP Bee Bear's Catalog items **2**; POLLEN Blue **2,000,000**; POLLEN Brick **300,000**; TOKEN Brick Bloom Tokens **100** |
| Bee Bear: Festive Fetching Frolic (9) | M | PETAL Petals in the Hub Field **250**; PETAL Marigold **50**; PETAL Periwinkle **25**; TOKEN Snowflake Tokens **100**; ITEM Sunflower Seeds **100**; ITEM Magic Beans **10**; DEFEAT Giant Ants **5**; VISIT Check Mother Bear's Gingerbread House **2**; ITEM Falling Beesmas Lights **10**; HONEY any **25,000,000** |
| Bee Bear: An Extra Merry Mission (10) | RM | POLLEN White **15,000,000**; POLLEN Strawberry **10,000,000**; POP Level + Bloom **7**; PETAL Red **500**; PETAL Scarlet **100**; TOKEN Tokens from Festive Gifts **100**; TOKEN Snowflakes **250**; ITEM Honeysuckles **10**; FEED Treats **100**; FEED Pineapples **50**; USE Soft Wax **10**; FEED Gingerbread Bear **1**; STICKER Stickers (without Trading) **5**; TOKEN Tokens from Brown Bear's Stockings **10**; DEFEAT Level Snowbear **7** |
| Bee Bear: The Night Before Beesmas (11) | RM | POLLEN Red **25,000,000**; NECTAR Hours of Invigorating Nectar **3**; POP Level 5+ Blooms **500**; PETAL Grey in Rose **50**; PETAL Violet in Strawberry **5**; TOKEN Tokens from Sprouts **150**; ITEM Moon Charms **100**; ITEM Gingerbread Bears **5**; USE Moon Amulet Generator **3**; DEFEAT Scorpions **4**; DEFEAT Werewolves **2**; DEFEAT Vicious Bees **8**; DELIVER Deliver Presents **5** |
| Bee Bear: Family Festivities (12) | M | POLLEN Pumpkin **40,000,000**; POLLEN any via Bomb **40,000,000**; PETAL Yellow **750**; ITEM Pumpkin Patch **3**; PLANTER collect Sunflower Seeds from Planters **100**; TOKEN Focus Tokens **500**; TOKEN Jelly Bean Tokens **100**; POP Puffshrooms in the Pumpkin Patch **10**; QUESTS Polar Bear Quests **6**; USE in to Polar Bear's Beesmas Feast **3** |
| Bee Bear: Black Beesmas (13) | RBM | PETAL Black **1,500**; PETAL Black in Dandelion **20**; PETAL Black in Bamboo **15**; PETAL Black in Mushroom **10**; PETAL Black in Pine Tree **5**; DEFEAT Spiders **5**; SHOP Bee Bear's Catalog items **4**; POLLEN any **50,000,000** |
| Bee Bear: Stocking Up On Stickers (14) (before nerf) | M | PETAL Pink **1,000**; PETAL Green in Hub **50**; STICKER Tokens from Sticker Sprouts **5**; TOKEN Tokens from Brown Bear's Stockings **5**; TOKEN Snowflakes **400**; ITEM Soft Waxes **20**; ITEM Glues **10**; STICKER Stickers (without Trading) **20**; POLLEN White **100,000,000**; STICKER Stickers to the Public Sticker Board **3**; USE Dapper Bear's Samovar **2**; STICKER one of 7 options* **1** |
| Bee Bear: Festive Bee's Trial (15) | RBM | PETAL Honey from **25,000,000**; POP Level 8+ Blooms **100**; PETAL Periwinkle **250**; PETAL Periwinkle in Stump **25**; PETAL Red in Spider **25**; PETAL Merigold in Mountain Top **5**; RETRO Round in the Retro Swarm Challenge **15**; DAMAGE Deal Damage with the Illumina **100,000**; POLLEN Red **150,000,000**; TOKEN Red Bomb Tokens **1000**; TOKEN Tokens from Festive Gifts **100**; TOKEN Tokens from Snowbear **250**; ITEM Micro-Converters **10**; ITEM Glitters **10**; TOKEN Mythic Meteors **40**; VISIT Check Mother Bear's Gingerbread House **3**; DEFEAT Level + Snowbear **9**; VISIT Admire Black Bear's Honey Wreath **3** |
| Bee Bear: Presents for Petal Cub (1/5): Daisies (16) | RM | POLLEN any **250,000,000**; GOO any **50,000,000**; NECTAR Hours of Satisfying Nectar **4**; PETAL White **3,000**; PETAL Grey **500**; PETAL White in Sunflower **1**; PETAL White in Strawberry **1**; PETAL White in Mountain Top **1**; TOKEN Mark Tokens **1,000**; ITEM Gingerbread Bears **10**; TOKEN Stacks of Mondo Chick Blessing **50**; TOKEN Tokens from Cub Buddy **250**; POP Rare Puffshroom in the Dandelion Field **1**; TOKEN Hours of Cool Breeze from Snowflakes **3**; STICKER Small White Daisy Sticker to give to Petal Cub **1** |
| Bee Bear: Presents for Petal Cub (2/5): Forget-Me-Nots (17) | BM | POLLEN any **1,000,000,000**; NECTAR Hours of Comforting Nectar **8**; PETAL Blue **4,000**; PETAL Cyan in Blue Flower **50**; PETAL Blue in Cactus **1**; PETAL Blue in Coconut **1**; PETAL Blue in Stump **1**; TOKEN Sparkles Tokens **500**; POP Bubbles **2,500**; MEMORY Pairs in Memory Match **50**; ITEM Blue Extracts **50**; ITEM Enzymes **25**; ITEM Whirligigs **10**; USE Bucko Bee's Snow Machine **4**; SHOP Bee Bear's Catalog Items **7**; STICKER one of 4 options* **1** |
| Bee Bear: Presents for Petal Cub (3/5): Tulips (18) | RM | POLLEN any **5,000,000,000**; NECTAR Hours of Refreshing Nectar **12**; PETAL Yellow **3,000**; PETAL Pink **500**; PETAL Pink in Mountain Top **1**; PETAL Pink in Coconut **1**; PETAL Pink in Pepper **1**; ITEM Red Extracts **50**; ITEM Oils **50**; ITEM Honeysuckles **50**; POP Stacks of Puffshroom Blessing **50**; DEFEAT Rare Puffshroom in the Sunflower Field **1**; ITEM Falling Beesmas Lights **50**; VISIT Admire Riley Bee's Honeyday Candles **3**; STICKER Small Pink Tulip sticker to give to Petal Cub **1** |
| Bee Bear: Presents for Petal Cub (4/5): Lilacs (19) | BM | POLLEN any **10,000,000,000**; PETAL Honey from **500,000,000**; NECTAR Hours Motivating Nectar **16**; PETAL Violet **2,000**; PETAL Green **500**; PETAL Violet in Bamboo **1**; PETAL Violet in Pineapple **1**; PETAL Violet in Stump **1**; TOKEN Melody Tokens **250**; ITEM Falling Coconuts **250**; ITEM Neonberry **50**; ITEM Purple Potions **25**; DEFEAT Rhino Beetles **25**; ROBO Help Complete 25 Robo Parties **25**; VISIT Gander at Onett's Lid Art **2**; STICKER one of 5 options* **1** |
| Bee Bear: Presents for Petal Cub (5/5): The Final Bouquet (20) | RBM | POLLEN any **25,000,000,000**; NECTAR Hours of Nectar **48**; ITEM Flowers **2,500**; POP Level 10+ Blooms **500**; PETAL Petals in the Hub Field **1,000**; PETAL Red **500**; PETAL White **500**; PETAL Blue **500**; PETAL Yellow **500**; PETAL Merigold **500**; PETAL Green **500**; PETAL Pink **500**; PETAL Violet **500**; PETAL Cyan **500**; PETAL Periwinkle **500**; PETAL Scarlet **500**; PETAL Grey **500**; PETAL Black **500**; TOKEN Brick Bloom Tokens **1,000**; ITEM Jelly Beans **250**; ITEM Bitterberries **250**; ITEM Hard Waxes **50**; ITEM Gingerbread Bears **25**; HIVE apply Stacks of Field Boosts **500**; ITEM Mountain Top Field **10**; DEFEAT Epic Puffshroom in the Rose Field **1**; SHOP Bee Bear's Catalog Items **9**; ITEM Robo Party Rank **18**; USE Dapper Bear's Samovar **4**; DEFEAT Level + Snowbear **12**; HIVE give Presents **10**; STICKER one of 6 options* **1**; STICKER Small Tickseed sticker to give to Petal Cub **1** |
| Gummy Bear | RBM | GOO White Flowers **1,000,000,000,000**; USE Gumdrops **2,500**; TOKEN Tokens from Gummy Bee **1,000**; TOKEN Battle Tokens **10,000**; ROBO “Collect Goo” Quests in Robo Bear's Challenge **10**; ROBO Fluid Simulation Upgrade in Robo Bear's Challenge **1**; DAMAGE Deal Damage with the Rocket Launcher **2,500,000**; DEFEAT Slimes **2,000**; DEFEAT Party Cogmowers **500**; DEFEAT Level Snowbear **16**; POP Legendary Puffshroom **1**; USE Blue Cannon **25**; USE Yellow Cannon **25**; USE Red Cannon **25**; STICKER one of 6 options* **1**; STICKER one of 2 options* **1** |
| Honey Bee | M | PETAL Honey from **99,999,999**; TOKEN Honey Conversion Links **99,999**; TOKEN Honey Tokens **99,999**; TOKEN Tokens from Honeystorms **9,999**; TOKEN Honey Tokens in the Hub Field **999**; TOKEN Honey Tokens in the Sunflower Field **999**; TOKEN Honey Gift Tokens **999**; TOKEN Honey Tokens **99**; PETAL Merigold **99** |
| Polar Bear | M | POLLEN Pumpkin **10,000,000**; PETAL any in Pumpkin **50**; DEFEAT Ants **50**; POP Puffshrooms **10**; POP Rare Puffshroom **1**; ITEM Sunflower Seeds **500**; ITEM Bitterberries **50** |
| Robo Bear | M | GOO any **134,217,728**; ITEM Cogs **512**; ROBO Round + in Robo Bear’s Challenge 64 **5**; ROBO Common Bees in Robo Bear’s Challenge **8**; DEFEAT Golden Cogmowers **8**; ROBO "Collect Mountain Top Field Pollen" Quests in Robo Bear’s Challenge **2**; ROBO "Collect Strawberry Field Pollen" Quests in Robo Bear’s Challenge **2**; ROBO "Collect Spider Field Pollen" Quests in Robo Bear’s Challenge **2**; ROBO "Collect Bamboo Field Pollen" Quests in Robo Bear’s Challenge **2**; ROBO White Noise Upgrade in Robo Bear's Challenge **1**; ROBO Fission Upgrade in Robo Bear's Challenge **1**; ROBO beeBay Upgrade in Robo Bear's Challenge **1**; ROBO RGB Upgrade in Robo Bear's Challenge **1** |

#### Bubble Bee Man, Winter 2024 (his most recent)

| Giver | AI | Objectives |
| --- | --- | --- |
| Bubble Bee Man | RBM | HONEY any **19,999,911,999,911**; POLLEN Blue Mountain Top **1,800,237,627,929**; POLLEN White Stump **777,931,111,111**; POLLEN any via Gifted Bees **3,628,448,966,423**; POLLEN any via Rare Bees **777,666,555,443**; POLLEN any via Bubble Bees **222,111,000,456**; POLLEN any via Brave Bees **17,000,000,000**; POLLEN any via Rascal Bees **17,000,000,000**; POLLEN any via Bumble Bees **17,000,000,000**; POLLEN any via Looker Bees **17,000,000,000**; POLLEN any via Rad Bees **17,000,000,000**; POLLEN any via Cool Bees **17,000,000,000**; POLLEN any via Stubborn Bees **17,000,000,000**; POLLEN any via Bomber Bees **17,000,000,000**; POLLEN any via Hasty Bees **17,000,000,000**; GOO any **1,800,737,368,669**; GOO Red Flowers **439,282,446,968**; GOO Blue Flower **404,404,404**; GOO Brick **404,404,404**; NECTAR Days 7 Hours 38 Mins 7 Seconds of Motivating Nectar **23**; TOKEN Beesmas Cheer Tokens **239**; TOKEN Duped Ability Tokens **3,210**; TOKEN Epic Bee Ability Tokens **4,321**; TOKEN Brick Tokens **4,568**; TOKEN Tokens from Snowbears **3,457**; POP Bubbles **123,457**; POP Gold Bubbles **1,989**; TOKEN Marks in Triangulates **1,111**; TOKEN Precise Marks **333**; TOKEN Stacks of Coconut Combo **10,001**; TOKEN Stacks of Mechsquito Toxin **1,001**; USE Glitched Drives **14**; DEFEAT Beequips with Caustic Waxes **49**; HIVE grant Bee a Mutation **48**; POP Legendary Puffshrooms in the Pine Tree Forest **4**; POP Level 20+ Puffshrooms **20**; HIT Die to a Ladybug **38**; HIT Die to a Festive Nymph **9**; HIT Die to a Cogturret's Cog **4**; HIT Die to a Party Cogmower **4**; HIT Die to a Golden Cogmower **1**; STICKER (randomised) Field Stamp Stickers to give to BBM **2**; STICKER Right Shining Diamond Fleuron Stickers, OR 2 Right Mythic Gem Fleuron Stickers to give to BBM **2**; STICKER Left Shining Diamond Fleuron Stickers, OR 2 Left Mythic Gem Fleuron Stickers to give to BBM **2**; STICKER Flying Bee Bear Stickers to give to BBM **3**; STICKER Ant Field Stamp Sticker, OR 1 Festive Pea Sticker to give to BBM **1**; STICKER Flying Festive Bee Sticker to give to BBM **1**; STICKER Tadpole Sticker to give to BBM **1**; STICKER Prismatic Mushroom Sticker to give to BBM **1**; DEFEAT Level Snowbear **21** |

Dapper Bear, Spirit Bear, Science Bear and Onett ask for stickers that vary between players. Read the log for the exact one.

### 3.2 Knowing when Beesmas is on

The assistant decides once per session, and again after a rejoin.

| Evidence | Weight |
| --- | --- |
| An active quest in the log matches a Beesmas entry | 3 |
| Snowflake tokens or Festive Gifts are recognised in a field | 2 |
| The date is between 15 December and 15 February | 1 |

- **3 points or more:** switch to the Beesmas set. Fewer: use the normal set. The date alone is never enough, because the event's dates change and there was a summer Beesmas in 2024.
- **Switching back:** when no event quest and no event token has been seen for two sessions.
- **Override:** Beesmas can be set to Auto, On or Off, and your choice always wins.

### 3.3 Event machines

Each needs its quest finished first. Times are from the wiki.

| Machine | Unlocked by | Use every |
| --- | --- | --- |
| Honey Wreath | Black Bear | 30 min |
| Gingerbread House | Mother Bear | collect 1 Gingerbread Bear per 2 h played |
| Stockings | Brown Bear | 1 h |
| Snowbear Summoner | Panda Bear | 90 min; ignores respawn bonuses |
| Beesmas Feast | Polar Bear | 90 min |
| Beesmas Lights | Science Bear | lights fall after 25 ability tokens; 30 s apart |
| Snow Machine | Bucko Bee | 2 h |
| Robo Party Cake | Robo Bear | 3 h |
| Honeyday Candles | Riley Bee | 4 h |
| Samovar | Dapper Bear | 6 h |
| Onett's Lid Art | Onett | 8 h |
| Gummy Beacon | Gummy Bear | 8 h |
| Naughty List | Bubble Bee Man | 8 h |

### 3.4 Gifts and presents

**Gift boxes, 2026.** Each opens after helping this many characters:

| Box | Helped | Where |
| --- | --- | --- |
| Flamingo | 3 | between Black Bear and the Sunflower Field |
| Pistachio | 4 | top of Blue HQ |
| Lilac | 5 | by the Brave Bee Gate and Pro Shop |
| Saffron | 6 | above Dapper Bear's shop |
| Azure | 7 | Cloud Obby, behind Polar Bear |
| Puffy | 8 | Ant Challenge back ladder |
| Pectin | 9 | cave by the Gummy Bee egg |
| Rainbow | 10 | by Spirit Bear and the Coconut Field |
| Forest | 11 | between the Badge Bearer's Guild and the Sticker Stack |
| Mythic | 12 | Red HQ |
| Festive | 13 | behind Onett's Lid Art |
| Corrugated | 14 | Hive Hub obby |
| Mondo | 16 | above the Mountain Top Shop |

**Presents.** One per character. Some must be earned first: Robo Bear must be repaired; Riley Bee, Bucko Bee and Stick Bug need a Translator; Honey Bee needs the Honey Mask worn; Gummy Bear needs his Beacon quest done; Bubble Bee Man comes after everyone else. Presents are limited at the moment, so they cannot all be delivered yet.

### 3.5 Event patterns

| Pattern | What it does | Built from |
| --- | --- | --- |
| Snowflake sweep | In every field, raises Snowflakes and Festive Gifts above ordinary tokens | TOKEN |
| Machine round | Visits unlocked machines whose timer has ended, nearest first | VISIT, USE |
| Gift round | One trip per unopened box, on built-in or recorded routes; ticks each off | VISIT |
| Present round | Checks the gates above, then delivers; asks before the first one | DELIVER |
| Snowbear run | Summons it, fights in the Spider Field, picks up the loot | USE, DEFEAT |
| Storm gather | After the Snow Machine, gathers in the field for its 30-second storm | USE, TOKEN |
| Catalog stop | Shows what the quest needs from Bee Bear's Catalog and asks before buying | SHOP |

## 4. Shared pattern library

Every objective in this document, permanent or event, is one of these types. A new event needs new *data*, not new *patterns*.

**Runs:** *Auto* = no input needed. *Assisted* = needs a route that is not built in, or a limit from you. *Ask* = stops for your decision.
**Today:** what Diamond Bee Macro could already do on 29 December 2026.

| Type | Meaning | Pattern | Runs | Today |
| --- | --- | --- | --- | --- |
| POLLEN | Pollen by field, colour or tool | Gather in the best matching field; for a named tool, check it is equipped first | Auto | Yes, by field or colour; does not check the tool |
| GOO | Pollen covered in goo | Gather, and use Gumdrops up to your limit | Assisted | Timed items only |
| TOKEN | Collect ability or item tokens | Gather with that token's priority raised | Auto | Yes, for tokens with a colour set |
| PETAL | Catch bloom petals | Gather near blooms, chase the petal colour | Assisted | No |
| POP | Pop bubbles, blooms, sprouts, puffshrooms | Go to it, gather until it bursts, sweep the loot | Assisted | No |
| ANOMALY | Fireflies, sparkles, leaves, anomalies | Go to each spot in view, stand on it, then resume | Assisted | No |
| DEFEAT | Defeat mobs | Go when the respawn timer ends, circle, then loot | Assisted | Yes, with a matching row on Bugs or Bosses |
| DAMAGE | Damage with one weapon | As DEFEAT, after checking the weapon is equipped | Ask | No |
| HIT | Be hit or defeated by something | Stand in its area for a set time | Ask | No |
| PLANTER | Tokens from planters | Plant in the named field, harvest when grown | Assisted | Timed planters |
| NECTAR | Hours of a nectar | Rotate planters through that nectar's fields | Assisted | Part: planters rotate by goal; the level is calculated |
| FEED | Feed treats to bees | Feed the cheapest matching item, within your limit | Ask | No |
| USE | Use an item or machine | Press its slot, or walk there and press E | Assisted | Yes, with a matching row on Collect that spends nothing |
| ITEM | Own or collect an item | Collect from its source: dispenser, planter or shop | Assisted | Dispensers only |
| CRAFT | Blender | Queue the item, return when done | Ask | Part: own rows on Machines, with a limit; never started by a quest |
| SHOP | Buy something | Walk there and ask | Ask | No |
| DONATE | Wind Shrine | Walk there and ask before giving | Ask | Part: own rows on Machines, with a limit; never started by a quest |
| DELIVER | Hand over presents or ornaments | Check the gate, walk there and ask once | Ask | No |
| VISIT | Talk to, admire or check something | Walk there, press E, close the box | Assisted | As a Collect trip |
| HONEY | Make honey | Gather and convert | Auto | Yes |
| MEMORY | Match pairs | Play Memory Match | Assisted | Part: timed trips; matches tiles, does not aim for prizes |
| ROBO | Robo Bear Challenge | Follow a round plan | Ask | Part: on a timer with a pass limit; never started by a quest |
| RETRO | Retro Swarm Challenge | Follow a round plan | Ask | No |
| ANTS | Ant Challenge score | Enter with a pass, fight, repeat | Assisted | Collecting passes only |
| HIVE | Level, mutate or equip bees | Show what is needed | Ask | No |
| DISCOVER | Own a number of bee types | Show progress | Ask | No |
| COMBO | Find a Hive Combo | Show the combo | Ask | No |
| BADGE | Earn a badge | Break it down into its own objective, such as pollen | Ask | No |
| STICKER | Find or hand in stickers | Search known spots; ask before handing one in | Ask | No |
| QUESTS | Finish quests for someone | Work through that giver's quests | Auto | Part: works on all open quests together |

Each pattern has the same five parts, so the planner can treat them alike:

1. **Needs:** route, item, tool or gate that must be ready.
2. **Go:** how to get there.
3. **Do:** the loop that makes progress.
4. **Check:** what on screen shows progress, normally the quest log.
5. **Give up:** the time or cost limit, and what to tell you.

**Combining.** Patterns in the same place run together. Collecting 1,000,000 Rose pollen, 500 red boost tokens and 5 Scorpions is one visit to Rose.

## 5. Execution logic

### 5.1 The loop

```
read the quest log                       -> active quests and what is left
match each line to a quest in the data   -> objectives with type, target, amount
decide Beesmas on or off                 -> section 3.2
drop objectives that are finished
pause objectives whose needs are missing -> list them for the user
group the rest by place
score each group, take the best
load that persona, run the pattern
convert, re-read the log, repeat
turn in finished quests, take the next one
```

### 5.2 Matching the log

- Compare the text after removing punctuation, commas and plural endings.
- Accept a match only if the type, target and amount all fit. For growing amounts, compare the type and target only.
- An unknown line is still parsed: the verb gives the type ("Collect", "Defeat", "Feed"), and the rest gives the target and number. This is how a quest from a future event works on day one.
- If it still cannot be read, show the line to the user. Never guess.

### 5.3 Choosing what is next

```
score = (progress per minute × objectives served) × colour match × deadline
```

| Part | Value |
| --- | --- |
| Progress per minute | share of the objective finished per minute, from your own past trips |
| Objectives served | how many active objectives this one visit moves forward |
| Colour match | 1.0 if your hive suits the field, otherwise 0.6 |
| Deadline | 3 if a machine or mob is ready now, 2 for event quests, otherwise 1 |

Order within a visit: place the sprinkler, use boosts, gather and fetch tokens, fight mobs that appear, then loot.

Order between patterns:

1. Timers that are due (planters, mobs, machines).
2. Event quests, because they end.
3. Main quests, because they unlock other things.
4. Repeatable quests.
5. Normal gathering in your chosen fields.

### 5.4 Switching persona

- Switch only at the hive, with an empty bag.
- Stay with a persona for at least 10 minutes, unless its objectives are finished.
- Switch when the best group of another persona scores at least 25% higher.
- Running a single persona turns switching off.

### 5.5 Limits and failures

| Situation | What it does |
| --- | --- |
| Anything that spends an item | Uses a limit you set. The default is 0, which means ask. |
| Handing over stickers, or buying | Always asks |
| No progress after two visits | Pauses that objective for an hour, then reports it |
| A route is missing | Pauses the objective and names the route to record |
| The log cannot be read | Falls back to normal gathering and says so |
| Disconnected | Rejoins, reads the log again and rebuilds the queue. Nothing is remembered as done unless the log shows it. |

### 5.6 Worked example

Riley Bee: Tango, on the 4th quest (X = 4), with Red AI alone:

| Objective | Amount | Pattern | Where |
| --- | --- | --- | --- |
| Red pollen | 2,500,000 × 4 = 10,000,000 | POLLEN | Rose |
| Red ability tokens | 500 + 5 × 3 = 515 | TOKEN | Rose |
| Scorpions | 5 | DEFEAT | Rose |

All three happen in Rose, so they form one group. Red AI gathers there with red tokens raised, and fights Scorpions whenever their timer ends. With 5 Scorpions and a 20-minute respawn, the mobs may be what takes longest.

## 6. Suggested build order

1. Read the quest log and show it in the app, without acting on it.
2. POLLEN, TOKEN, HONEY and DEFEAT, which cover most repeatable quests.
3. Persona scoring and switching.
4. Beesmas detection and the machine round.
5. NECTAR, PLANTER, MEMORY and VISIT.
6. The patterns that ask.
