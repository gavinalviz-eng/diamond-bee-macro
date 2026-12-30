"""What the macro notices by itself while it runs: buffs, speed, pop-ups, dying, whether a trip
really worked, and what a boost item did. Mixed into Engine. hud.py does the looking.

When the interface cannot be seen, everything goes on as it would without these checks.
"""
import re

from .hud import DEFEATED, Hud
from .log import plain

SPEED_LOOK = 0.2        # seconds between looks at the speed buffs
SPEED_AGAIN = 0.05      # the same, to make sure of a change
BUFF_LOOK = 1.0         # seconds between looks at all buffs
BOOST_LOOK = 4.0        # seconds between looks at boosted fields
POPUP_LOOK = 3.0        # seconds between looks for Roblox's own boxes
DEATH_LOOK = 1.0
ROOM = 0.15             # seconds that a slower look needs, so it never holds a key too long
AGAIN = 15 * 60         # seconds until a trip that failed twice is tried again
BUSY = 10 * 60          # seconds until a machine in use is tried again
BLESSING = 45 * 60      # the balloon's blessing lasts an hour, so refill before that
TROUBLE = ("disconnect", "errorcode", "reconnect", "kicked", "lostconnection", "sameaccount",
           "shutdown", "teleportfailed", "rejoin")
EFFECT = 3.0            # seconds before the result of a boost item shows
ITEM_BUFFS = {"oil": "Oil", "super smoothie": "Super Smoothie"}


class Died(Exception):
    """The character died on the way."""


def seconds_in(text):
    """A waiting time written as 1:02:03, 4:05, or 1h 2m 3s. None without one."""
    m = re.search(r"(?:(\d+):)?(\d{1,2}):(\d{2})(?!\d)", text)
    if m:
        return int(m[1] or 0) * 3600 + int(m[2]) * 60 + int(m[3])
    parts = re.findall(r"(\d+)\s*(h|m|s)(?:[a-z]*)\b", text.lower())
    return sum(int(n) * {"h": 3600, "m": 60, "s": 1}[u] for n, u in parts) if parts else None


class Senses:
    def _begin_senses(self, walk):
        self.hud, self._walk = Hud(self.io), walk
        self.speed_fix = 1.0
        self.faster, self.speed = (0.0, 1.0), self._fast
        self.faster_next = None                 # a change in speed that was seen only once so far
        self.buffs, self.boosted = {}, {}       # what was seen last, also for the page
        self.next_look = {}                     # when each kind of look is due
        self.dead, self.sheltered = False, 0    # died; how many loops that handle it are running
        self.tests, self.pressed = {}, {}       # boost items whose result is still to be seen; uses
        self.failed = {}                        # trips that did not work, times in a row
        self.no_plant, self.avoid = 0.0, {}     # when planting may go on; fields to leave out
        self.trouble = ""

    def _fast(self):
        """Your walk speed with the buffs that are on now."""
        add, times = self.faster
        base = self._walk() * self.speed_fix
        return (base + add) * times if base > 0 else base

    def _look_due(self, name, gap, room=1.0):
        """True when it is time. With little room before the next key it can wait a few seconds."""
        late = self.active - self.next_look.get(name, 0.0)
        if late < 0 or (room < ROOM and 0 < self.next_look.get(name, 0.0) and late < 5):
            return False
        self.next_look[name] = self.active + gap
        return True

    def _sense(self, room=1.0):
        """Called all the time while waiting or walking, `room` seconds before the next key."""
        if not self.hud.ready:
            return
        if self.set["haste"] and self._look_due("speed", SPEED_LOOK):
            now = self.hud.speed()
            if now == self.faster:
                self.faster_next = None
            elif now == self.faster_next:
                self._count()                   # the ground so far was covered at the old speed
                self.faster, self.faster_next = now, None
            else:                               # an icon that pops up or slides can fool one look
                self.faster_next = now
                self.next_look["speed"] = self.active + SPEED_AGAIN
        if self._look_due("buffs", BUFF_LOOK, room):
            now = self.hud.buffs() or {}
            for name, stacks in now.items():
                if stacks > self.buffs.get(name, 0):
                    self.got[plain(name)] = self.active     # just collected
            self.buffs = now
        if self._look_due("boosted", BOOST_LOOK, room):
            self.boosted = self.hud.boosted() or {}
        if self._look_due("death", DEATH_LOOK, room) and not self.dead and self.phase != "converting":
            if self.hud.said("died"):
                self.dead = True
                self.stats["deaths"] = self.stats.get("deaths", 0) + 1
                self.log("Your character died.")
            elif self.hud.said("tokenlink"):
                self.got[plain("Token Link")] = self.active
        if self._look_due("popup", POPUP_LOOK, room):
            self._popups()
        self._item_results()
        if self.dead and not self.sheltered:
            raise Died("Died on the way")

    def _popups(self):
        from .engine import Lost
        if self.hud.disconnected():
            raise Lost("Roblox lost its connection")
        box = self.hud.popup()
        if box and self.reader:
            frame = self.io.region(*box)
            text = " ".join(n.text for n in self.reader.read(frame)) if frame else ""
            if any(word in plain(text).replace(" ", "") for word in TROUBLE):
                raise Lost("Roblox says: " + " ".join(text.split())[:140])
        if self.phase in ("gathering", "travelling") and not self.asking:
            no = self.hud.no()
            if no and self.hud.yes():           # a warning nobody asked for, such as Hive Combo
                self.log("Answered No to a question on screen%s" % self._question())
                self._tick_click(no)

    def _question(self):
        if not self.reader:
            return "."
        frame = self.io.region(*self.hud.question_box())
        text = " ".join(n.text for n in self.reader.read(frame)) if frame else ""
        return ": " + " ".join(text.split())[:140] if text else "."

    def _tick_click(self, spot):
        """A click that may happen in the middle of a walk."""
        was = self.clicking
        self.io.mouse(False)
        self.io.point(*spot)
        self.io.sleep(0.05)
        self.io.mouse(True)
        self.io.sleep(0.05)
        self.io.mouse(False)
        if was:
            self.io.aim()
            self.io.mouse(True)

    # ---- boost items ----
    def _skip_item(self, b):
        """True when this item would be wasted: its buff is still on."""
        buff = ITEM_BUFFS.get(b["name"].lower())
        return bool(buff and buff in self.buffs)

    def _item_used(self, b):
        name, count = b["name"].lower(), self.pressed.get(b["id"], 0) + 1
        self.pressed[b["id"]] = count
        if not self.hud.ready:
            return
        if "dice" in name or "glitter" in name or name in ITEM_BUFFS:
            self.tests[b["id"]] = self.active + EFFECT, dict(self.boosted), b

    def _item_results(self):
        for key, (when, before, b) in list(self.tests.items()):
            if self.active < when:
                continue
            del self.tests[key]
            name = b["name"].lower()
            if name in ITEM_BUFFS:
                worked = ITEM_BUFFS[name] in (self.hud.buffs() or {})
            else:
                self.boosted = self.hud.boosted() or {}
                here = b["until"] if b["until"] != "No" else None
                worked = here in self.boosted if here else bool(self.boosted)
                if worked:
                    self.log("%s boosted %s." % (b["name"], ", ".join(self.boosted)))
            if worked:
                self.failed.pop(key, None)
                continue
            misses = self.failed[key] = self.failed.get(key, 0) + 1
            if b["until"] != "No" and "dice" in name:
                changed = self.boosted != before
                if changed:
                    self.failed[key] = misses = 0
                if misses < 3:
                    self.boost_used[key] = self.active - b["every"] + 1     # throw again
                    continue
            if misses >= 3:
                b["enabled"] = False
                self.log("%s did nothing three times, so it has probably run out. Stopped using it." % b["name"])
                self.event("problem", b["name"] + " has probably run out.")

    # ---- did the trip work? ----
    def _later(self, t, seconds, kind="collect"):
        """Make a trip due again after this many seconds, whatever its own timer is."""
        now = self.io.clock()
        full = t["every"] * 60 * (1 - self.set["respawn_bonus"] / 100 if kind == "bugs" else 1)
        self.last[t["id"]] = now if t.get("minute", -1) >= 0 else now - full + seconds
        self.save_last()

    def _take(self):
        """Press E at a dispenser. "done", "full", "cooldown", "none" or "missing"."""
        if not self.hud.ready:
            self.tap("e")
            return "done", None
        self.wait(0.3)
        there, text = self._button(), self._label()
        self.tap("e")
        self.wait(0.7)
        said = self.hud.dispenser()
        left = seconds_in(" ".join(t for t, *_ in self._text(self.hud.box(
            self.hud.size()[0] // 2 - 200, self.hud.offset(), 400, 125)))) if self.reader else None
        if not said and left and "cooldown" in text + self._label():
            said = "cooldown"
        return said or ("done" if there else "missing"), left

    def _harvest(self, early=False):
        """Press E at a planter. "done", "growing" or "missing"."""
        if not self.hud.ready:
            self.tap("e")
            if early:
                self._say_yes()
            self.wait(3)
            return "done"
        self.wait(0.3)
        there, grown = self._button(), self.hud.growth()
        self.asking = True
        self.tap("e")
        self.wait(0.8)
        asked = self.hud.yes()
        if asked and early:
            self._press(*asked)
        elif asked:
            no = self.hud.no()
            if no:
                self._press(*no)
            self.asking = False
            self.grown = grown
            return "growing"
        self.asking = False
        self.wait(2)
        return "done" if there and not self._button() else "missing"

    def _planted(self):
        """After using a planter: "done", "three", "already" or "standing"."""
        end = self.active + 2
        while self.hud.ready and self.active < end:
            said = self.hud.said("3planters", "planteralready", "standing")
            if said:
                return {"3planters": "three", "planteralready": "already"}.get(said, said)
            self.wait(0.25)
        return "done"

    def _beaten(self, name):
        """Whether the game says this mob is defeated, or fled."""
        image = DEFEATED.get(name.lower().strip())
        if name.lower().strip() == "vicious bee" and self.hud.vicious() == "dead":
            return "won"
        if not image:
            return None
        said = self.hud.said(*[image] + (["chickfled"] if image == "chickdead" else []))
        return "fled" if said == "chickfled" else "won" if said else None

    def _missed(self, t):
        """Count a trip that failed. True the first time, when it is worth trying again at once."""
        self.failed[t["id"]] = self.failed.get(t["id"], 0) + 1
        return self.failed[t["id"]] % 2 == 1

    # ---- for the page ----
    def seen(self):
        bag = self.bag
        return {"buffs": [[n, v] for n, v in self.buffs.items()], "speed": round(self._fast(), 1),
                "boosted": sorted(self.boosted), "bag": None if bag is None else round(bag),
                "known": self.hud.shift is not None, "slot": self.slot}
