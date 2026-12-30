"""Errands that work by reading the game's text: hand-ins, machines, bosses, server
hopping, rolling, and the Robo Bear Challenge. Mixed into Engine.

Anything that spends items is off until the user switches it on, has a limit, and
stops when it cannot read what is on screen.
"""
import math
import os
import re
import threading
import time

from . import arena, autopilot, core, crab, judge, planters, progress
from .log import alike, plain
from .senses import AGAIN, BUSY

WINDOW = (0.0, 0.0, 1.0, 1.0)
UPPER = (0.15, 0.0, 0.85, 0.5)      # where boss names and announcements show
CRAB_TIME = 900.0           # seconds it gets at least; Natro Macro gives it the same
COOK = "plan-blender"        # the plan's own Blender trip
MOST_COOKED = 10            # made in one visit
CRAB_LOOK = 0.5             # seconds between looks at its health
CRAB_GLANCE = 0.2           # and between looks at where it is
CRAB_SHOTS = 400
LOWER = (0.15, 0.55, 0.85, 1.0)     # where people talk to you


class Extras:
    # ---- reading and clicking by text ----
    def _text(self, box=WINDOW):
        """Lines on screen as (text, x, y), with places as fractions of the window."""
        if not self.reader:
            return []
        self.wait(0)                    # never read or click while another window is in front
        frame = self.io.region(*box)
        if not frame:
            return []
        w, h = box[2] - box[0], box[3] - box[1]
        found = [(n.text, box[0] + (n.x + n.w / 2) / frame.w * w,
                  box[1] + (n.y + n.h / 2) / frame.h * h) for n in self.reader.read(frame)]
        self._count()
        return found

    def _shows(self, word, box=WINDOW):
        return any(plain(word) in plain(t) for t, *_ in self._text(box))

    def _press_text(self, word):
        """Click a button by what is written on it. False if it is not there."""
        hits = [n for n in self._text() if plain(word) in plain(n[0]) and len(n[0]) < 3 * len(word) + 6]
        if hits:
            self._press(*min(hits, key=lambda n: len(n[0]))[1:])
        return bool(hits)

    # ---- quests ----
    def quest_step(self):
        """Do one thing for the open quests. False when there is nothing it can do."""
        if not (self.cfg["quests"]["enabled"] and self.quests):
            return False

        def wait(kind, row):
            return next((s for s, _, t in self._waits([(kind, row)])), 0)
        step = judge.next_quest_step(self.quests, self.cfg, self.usable() if self.own else self.routes, wait)
        if not step:
            return False
        if step[0] == "hand in":
            self.hand_in(step[1])
        elif step[0] == "trip":
            self.log("For a quest: " + step[2]["name"])
            self.errand(step[1], step[2])
        else:
            self.log("Gathering in %s for: %s" % (step[1], ", ".join(step[2])))
            self.gather(self._row_for(step[1]))
        return True

    def hand_in(self, quest):
        self.travel(self.way(quest["giver"]))
        self.status, self.phase = "Talking to " + quest["giver"], None
        self.tap("e", 1.0)
        if not self._talk(self.cfg["quests"]["talk"]):
            self.log("%s did not answer, so nothing was handed in." % quest["giver"])
            quest["objectives"] = []    # until the log is read again
            self.reset()
            return
        self.log("Handed in: " + quest["name"])
        self.scanned_at = None          # read the log again: there may be a new quest
        quest["objectives"] = []        # and do not hand this one in twice
        self.reset()

    def _talk(self, most):
        """Click through what somebody says. False if nobody was talking."""
        spoke = False
        for i in range(most):
            spot = self.hud.dialog()
            if spot is None and self.hud.known():
                return spoke            # nobody is talking any more
            spoke = True
            self._press(*(spot or (0.5, 0.8)))
            self.wait(0.4)
            if spot is None and i % 4 == 3 and not self._text(LOWER):
                break
        return True

    # ---- Blender, Wind Shrine, Sticker Stacker ----
    def _have(self, item):
        """How many of an item the last scan counted, or None."""
        items = (self.quests or {}).get("items") or []
        return next((i["count"] for i in items if plain(i["name"]) == plain(item)), None)

    def plan_step(self):
        """Craft or gather for the next steps of the progression plan. False when there is nothing to do."""
        plan = self.cfg["progress"]
        if not (plan["farm"] or plan["craft"]) or not (self.quests or {}).get("items") or self.scanned_at is None:
            return False

        def have(item):
            made = self.brewing[1] if self.brewing and self.brewing[0] == item else 0
            return (self._have(item) or 0) + made
        makes, picks = progress.chores(self.cfg, have)
        makes = [m for m in makes if m[0] not in self.cant_cook]
        if plan["craft"] and makes and self.active >= self.cook_at and "Blender" in self.routes \
                and self.used.get(COOK, 0) < plan["craft_limit"]:
            item, count = makes[-1][0], min(makes[-1][1], MOST_COOKED)      # the last is what the others need
            row = dict(core.new_row("crafts", name="Blender: %d %s" % (count, item), route="Blender", machine="Blender",
                                    item=item, amount=count, limit=plan["craft_limit"]), id=COOK)
            before, self.cook_at = self.used.get(COOK, 0), self.active + 1800
            self.errand("crafts", row)
            if self.used.get(COOK, 0) > before:
                old, self.brewing = self.brewing, (item, count)
                if old:
                    self._tally(old[0], old[1])                             # taken out on this visit
                for part, per in progress.RECIPES[item].items():
                    self._tally(part, -per * count)
                self.cook_at = self.active + 300 * count                    # five minutes each
            elif not row["enabled"]:
                self.cant_cook.add(item)
            return True
        if not plan["farm"]:
            return False
        lack = [(n, name) for name, n in picks.items()
                if progress.FIELD_OF.get(name) in core.GAME_FIELDS and progress.FIELD_OF[name] in self.routes
                and (not self.own or self.avoid.get(progress.FIELD_OF[name], 0) <= self.active)
                and autopilot.is_open(progress.FIELD_OF[name], self.set["bees"])]
        if not lack:
            return False
        count, name = max(lack)
        field = progress.FIELD_OF[name]
        self.log("%s is next: the plan still needs %d %s." % (field, count, name))
        self.gather(self._row_for(field))
        return True

    def _tally(self, item, change):
        """Keep the last scan right after using or making something."""
        for i in self.quests["items"]:
            if plain(i["name"]) == plain(item):
                i["count"] = max(0, i["count"] + change)
                return
        if change > 0:
            self.quests["items"].append({"name": item, "count": change})

    def machine(self, t):
        """Use a machine. None when it worked, or ("later", seconds, why)."""
        if not self.hud.ready:
            return "later", AGAIN, "the game window cannot be read"
        have, need = self._have(t["item"]), t["amount"]
        if have is not None and have < need and t["machine"] != "Blender":
            return "later", 3600, "you have only %d %s" % (have, t["item"])
        self.tap("e")
        self.wait(1.2)
        return {"Blender": self._blend, "Wind Shrine": self._donate,
                "Sticker Stacker": self._stack}[t["machine"]](t)

    def _choose_item(self, look, t):
        """Press Next until the item shows. False if it never does."""
        for _ in range(60):
            place = look(t["item"])
            if place["right"] or (not place["right"] and any(
                    alike(line, t["item"]) >= 0.85 for line, *_ in self._text(place["text"]))):
                return True
            self._press(*place["next"])
            self.wait(0.3)
        self.log("%s was not found in the %s, so nothing was used." % (t["item"], t["machine"]))
        t["enabled"] = False
        return False

    def _blend(self, t):
        place = self.hud.blender()
        if place["busy"]:
            self._press(*place["close"])
            return "later", BUSY, "the Blender is still busy"
        if place["done"]:               # take what it made last time
            self._press(*place["take"])
            self.wait(0.8)
        if not self._choose_item(self.hud.blender, t):
            self._press(*place["close"])
            return "later", AGAIN, "the item was not found"
        self.wait(0.2)
        if self.hud.blender()["empty"]:
            self._press(*place["close"])
            return "later", 3600, "there are not enough ingredients"
        self._press(*place["menu"])
        self.wait(0.3)
        for _ in range(t["amount"] - 1):
            self._press(*place["more"])
        self._press(*place["go"])
        self._say_yes()
        self._spent(t)
        self._press(*place["close"])

    def _donate(self, t):
        place = self.hud.shrine()
        self.wait(0.8)
        self._press(*place["talk"])
        self.wait(0.4)
        if not self._choose_item(self.hud.shrine, t):
            return "later", AGAIN, "the item was not found"
        for _ in range(t["amount"] - 1):
            self._press(*place["more"])
        self._press(*place["go"])
        self._spent(t)
        self.wait(2)
        self._talk(40)
        self.wander("Honey Rows", 24, 24, 3, True, self._lasting(15))    # what the wind drops

    def _stack(self, t):
        look = self.hud.sticker_stack()
        spot = look["tickets"] if "ticket" in t["item"].lower() else look["sticker"]
        if not spot:                    # never a hive skin, cub skin or voucher
            self.tap("e")
            t["enabled"] = False
            self.log("No stickers were left to stack, so the Sticker Stack is off.")
            return "later", AGAIN, "nothing was used"
        self._press(*spot)
        if not self._say_yes():
            self.tap("e")
            return "later", AGAIN, "it did not ask to confirm"
        self._spent(t)
        if look["seconds"]:
            self.log("The Sticker Stack boost lasts %d min." % (look["seconds"] / 60))
            t["every"] = max(1.0, look["seconds"] / 60)     # for this run: again when it ends

    def _spent(self, t):
        self.used[t["id"]] = self.used.get(t["id"], 0) + 1

    # ---- bosses ----
    def wait_for_buff(self, t):
        """Gather in a field until the wanted token, such as Baby Love, was reached."""
        self.travel(self.way(t["wait_route"]))
        self.status = "Waiting for " + t["wait_for"]
        start = self.active
        self.wander("Diamond Rings", 32, 32, 3, True, lambda: self.active - start >= t["wait_max"] * 60
                    or self.got.get(plain(t["wait_for"]), -1) >= start)
        if self.got.get(plain(t["wait_for"]), -1) < start:
            self.log("%s did not come in time. Going anyway." % t["wait_for"])

    def fight(self, name, longest, loot):
        """Fight until it is beaten or gone. "won", "fled", "died", "over" or "unseen"."""
        self.status = "Fighting " + name
        if plain(name) == "coconutcrab":
            return self.crab_fight(name, max(longest, CRAB_TIME), loot)
        start, seen, check, end = self.active, [None], [0.0], []

        def over():
            if self.active - start >= longest:
                return True
            if self.active >= check[0]:
                check[0] = self.active + 1
                said = self._beaten(name)
                if said:
                    end.append(said)
                    return True
                health = self.hud.health()
                if health:
                    self.status = "Fighting %s, %d%% health left" % (name, max(health))
                if health or self._shows(name, UPPER) or (
                        name == "Vicious Bee" and self.hud.vicious() == "found"):
                    seen[0] = self.active
            since = seen[0] if seen[0] is not None else start
            return self.active - since > (12 if seen[0] is not None else 15)
        if self.set["use_tool"]:
            self._click(True)
        self.wander("Orbit", 20, 20, 1, False, over)
        if self.clicking:
            self._click(False)
        if self.dead:
            return "died"
        if seen[0] is None and not end:
            self.log(name + " was not seen.")
            return "unseen"
        if end == ["fled"]:
            self.log(name + " fled.")
            return "fled"
        self.wander("Honey Rows", 24, 24, 3, True, self._lasting(loot))
        self.stats["kills"] = self.stats.get("kills", 0) + bool(end)
        self.event("alert", ("Defeated " if end else "Fought ") + name)
        return "won" if end else "over"

    def heal_up(self, longest=120):
        """Before the Coconut Crab: wait until our own health is nearly full."""
        start = self.active
        while (self.hud.my_health() or 1.0) < 0.9 and self.active - start < longest:
            self.status = "Waiting for your health before the Coconut Crab"
            self.wait(1.0)

    def crab_fight(self, name, longest, loot):
        """Keep out of the way of the Coconut Crab while the bees fight it. Says the same as fight()."""
        start = self.active
        brain, seen, best, check, said, shots = crab.Brain(start), None, 100.0, 0.0, None, 0
        where, spots, hurt, glance = None, [], None, 0.0    # the crab, red circles, our own health
        self.sheltered += 1
        if self.set["use_tool"]:
            self._click(True)
        try:
            while not self.dead and self.active - start < longest:
                if self.active >= check:
                    check = self.active + CRAB_LOOK
                    said = self._beaten(name)
                    if said:
                        break
                    was, hurt = hurt, self.hud.my_health()
                    if hurt is not None and was is not None and max(hurt, was) <= crab.LEAVE:
                        self.log("Only %d%% health left, so we are leaving the crab to stay alive." % (hurt * 100))
                        said = "reset"
                        break
                    if self.active - (start if seen is None else seen) > (25 if seen is None else 60):
                        break
                if self.active >= glance:
                    glance = self.active + CRAB_GLANCE
                    bars, size = self.hud.health_places(0.05, 0.4), self.hud.size()
                    self._count()
                    before = where
                    if bars and size:
                        left, x, _, wide = min(bars, key=lambda b: b[2])    # it stands furthest away
                        if left > 97 and best < 90:
                            self.log("The crab has all its health back, so we must have left the field.")
                            said = "reset"
                            break
                        if seen is None:
                            brain.start = self.active       # its rhythm begins when it comes out
                        seen, best = self.active, min(best, left)
                        self.status = "Fighting %s, %d%% health left" % (name, left)
                        place = arena.crab_place(x, wide, size[0] / size[1])
                        where = self.pos[0] + place[0]
                        if self.active - brain.circle < 0.5 and before is not None and abs(where - before) < 2:
                            # It throws coconuts from the middle, so this tells us where we are.
                            self.pos[0] = max(-60.0, min(60.0, -place[0]))
                            self.pos[1] = max(-42.0, min(20.0, crab.STANDS - place[1]))
                            where, spots = 0.0, []
                seen_now, model = self._coconuts()
                where = where if model is None else model
                for x, z in self._circles():
                    seen_now.append((self.pos[0] + x, self.pos[1] + z))
                if seen_now:
                    brain.saw_circle(self.active)
                # A circle that bees or a palm tree cover for a moment is still there.
                spots = [(x, z, self.active) for x, z in seen_now] + [
                    s for s in spots if self.active - s[2] < 0.4
                    and all(math.hypot(s[0] - x, s[1] - z) > 12 for x, z in seen_now)]
                phase = brain.phase(self.active)
                self.steer(*brain.step(self.active, self.pos, max(1.0, self.speed()),
                                       [s[:2] for s in spots], where))
                if phase == "coconuts" and self.active - start > shots * 2 and shots < CRAB_SHOTS:
                    shots = int((self.active - start) / 2) + 1
                    self._keep_picture()
                self.wait(0.06)
        finally:
            self.sheltered -= 1
            if self.clicking:
                self._click(False)
        if said == "reset" and not self.dead:
            self.steer(0, -1)               # off the front of the field, where it cannot reach
            self.wait(2.0)
        self.steer(0, 0)
        if self.dead:
            return "died"
        if said == "reset":
            return "fled"
        if seen is None and not said:
            self.log(name + " was not seen.")
            return "unseen"
        if said == "fled":
            self.log(name + " fled.")
            return "fled"
        if not said:
            self.log("%s is still alive. It has %d%% of its health left." % (name, best))
            return "over"
        self.wander("Honey Rows", 60, 36, 4, True, self._lasting(loot))
        self.stats["kills"] = self.stats.get("kills", 0) + 1
        self.event("alert", "Defeated " + name)
        return "won"

    def _circles(self):
        """Where the red circles on the ground are from us: seen by their colour, without a model."""
        look = getattr(self.io, "frame", None)
        found = arena.circles(look(480)) if look else []
        self._count()
        return found

    def _coconuts(self):
        """([where coconuts will land], where the crab is) from AI detection, if a model knows them."""
        spots, where = [], None
        if self._live():
            items, aspect, (px, pz) = self._look()
            tall = self.set["view_studs"]
            for rule, sx, sy in items:
                kind, x = plain(rule["base"]), px + (sx - 0.5) * tall * aspect
                if kind in ("fallingcoconut", "coconutwarning", "coconutshadow"):
                    spots.append((x, pz + (0.5 - sy) * tall))
                elif kind in ("coconutcrab", "crab"):
                    where = x
        return spots, where

    def _keep_picture(self):
        """A picture of the coconuts coming down, kept on this computer to teach a model from."""
        frame = self.io.frame(960) if self.pictures else None
        self._count()
        if not frame:
            return

        def save(folder=self.pictures):
            try:
                os.makedirs(folder, exist_ok=True)
                with open(os.path.join(folder, "crab-%d.png" % (time.time() * 10)), "wb") as fh:
                    fh.write(frame.png())
                for old in sorted(os.listdir(folder))[:-60]:
                    if old.startswith("crab-"):
                        os.remove(os.path.join(folder, old))
            except OSError:
                pass
        threading.Thread(target=save, daemon=True).start()

    def pick_amulet(self):
        """Compare the two amulets on screen. Keeps the old one unless the new is clearly better."""
        self.wait(2)
        place = self.hud.amulets()
        if not place:
            return                      # no amulet was offered
        a, b = ([t for t, *_ in self._text(place[k])] for k in ("old", "new"))
        swap = judge.better(a, b, self.cfg["amulet"]["want"])
        self._press(*place["replace" if swap else "keep"])
        self.log("Took the new amulet." if swap else "Kept the old amulet.")
        self.log("Old: %s. New: %s." % (", ".join(a) or "not read", ", ".join(b) or "not read"))

    # ---- looking for a boss in other servers ----
    def hop(self):
        h, found = self.cfg["hop"], False
        self.hopped_at = self.active
        where = [f for f in judge.words(h["fields"]) if f in self.routes]
        for n in range(h["servers"]):
            self.log("Looking for %s, server %d of %d." % (h["target"], n + 1, h["servers"]))
            if n and not self.enter(core.server_url("")):
                break
            if h["target"] == "Vicious Bee" and self.hud.night() is False:
                self.log("It is day there.")
                continue                # this one comes at night
            for name in where:
                self.travel(self.way(name))
                self.wait(2)
                if self._shows(h["target"], UPPER) or (
                        h["target"] == "Vicious Bee" and self.hud.vicious() == "found"):
                    found = self.fight(h["target"], h["fight"], h["loot"]) in ("won", "over")
                    break
            if found:
                break
        if n or found:
            self.enter(core.server_url(self.set["private_server"]))
        self.log(("Found " if found else "Did not find ") + h["target"] + ".")

    # ---- rolling ----
    def roll(self):
        """Keep pressing Yes until the wanted bee or mutation shows, or the limit is reached."""
        cfg, rolls, blank = self.cfg["roller"], 0, 0
        if not self.hud.ready:
            return "The game window cannot be read"
        place = self.hud.roll_box()
        self.status = "Rolling"
        while True:
            self.wait(cfg["pause"])
            lines = [t for t, *_ in self._text(place["text"])]
            verdict = judge.roll(lines, cfg)
            if verdict == "keep":
                self.event("alert", "Rolled what you wanted: " + " ".join(lines)[:200])
                return "Got it after %d rolls: %s" % (rolls, " ".join(lines)[:80])
            if verdict == "unread":
                blank += 1
                if blank >= 4:
                    return "Stopped after %d rolls: the result could not be read" % rolls
                continue
            blank = 0
            if rolls >= cfg["limit"]:
                return "Reached your limit of %d rolls" % cfg["limit"]
            self._press(*(self.hud.yes() or place["yes"]))
            rolls += 1

    # ---- Robo Bear Challenge ----
    def robo(self):
        cfg = self.cfg["robo"]
        self.robo_at, self.robo_runs = self.active, self.robo_runs + 1
        self.travel("Robo Bear")
        self.status = "Robo Bear Challenge"
        self.tap("e", 1.0)
        self._say_yes()
        picks, rnd, idle, end = 0, 0, self.active, self.active + cfg["minutes"] * 60
        while self.active < end and self.active - idle < 120:
            lines = self._text()
            choice = judge.choose(lines, cfg["prefer"])
            now = max([int(m[1]) for t, *_ in lines for m in [re.search(r"(?i)\bround\s*(\d{1,2})", t)] if m] or [0])
            if now > rnd:
                rnd = now
                self.log("Robo Bear Challenge: round %d." % rnd)
            if choice:
                self._press(*choice[1:])
                picks, idle = picks + 1, self.active
                self.wait(1.5)
                continue
            field = judge.field_in(lines)
            if field in self.routes:
                self.travel(self.way(field))
                self.status, check = "Robo Bear: gathering in " + field, [self.active + 20]
                stop = self.active + cfg["round"] * 60

                def done():
                    if self.active >= check[0]:
                        check[0] = self.active + 5
                        if judge.choose(self._text(), cfg["prefer"]):
                            return True
                    return self.active >= stop
                if self.set["use_tool"]:
                    self._click(True)
                self.wander("Diamond Rings", 32, 32, 3, True, done)
                if self.clicking:
                    self._click(False)
                idle = self.active
            else:
                self.wait(3)
        self.log("Robo Bear Challenge ended after %d choices%s." % (
            picks, ", in round %d" % rnd if rnd else ""))
        self.reset()
        self.convert()

    # ---- nectar on screen ----
    def read_nectar(self):
        """Correct the levels from the nectar icons."""
        looks = []
        for _ in range(2):
            self.wait(0.2)
            looks.append(self.hud.nectar() or {})
        # With no icon at all the row may just be hidden, so only levels that show count.
        if any(looks[0].values()):
            for n, value in looks[0].items():
                if abs(value - looks[1].get(n, -99)) <= 5:
                    planters.set_level(self.garden, n, value, self.io.clock())
        self._count()
