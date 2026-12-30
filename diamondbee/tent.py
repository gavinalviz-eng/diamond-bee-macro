"""Promo codes and the Ticket Tent. Mixed into Engine.

The places inside these two windows were not seen in a picture, so nothing is pressed blindly: a code is sent only
once it can be read in the box, and a bee is bought only while its own name and price are on screen. When something
is not where it should be, the macro leaves it, says so, and keeps a picture in data/help.
"""
import os
import re

from . import atlas, progress
from .log import alike, plain
from .senses import AGAIN

GEAR = 250                          # points from the left to the System button, in the row of the Quests button
PANEL = (0.0, 0.05, 0.45, 1.0)
WEEK = 7 * 24 * 3600
# From the cannon: (key, the opposite, tiles). The tent stands behind it, near the hives.
AROUND = (("s", "w", 10), ("d", "a", 12), ("w", "s", 8), ("d", "a", 8), ("s", "w", 16), ("a", "d", 24), ("w", "s", 8))
ARROWS = (0.10, 0.14, 0.18, 0.22, 0.27, 0.32)   # how far right of the buy button the next arrow may be
TURNS = 16                          # the tent has 11 things


def verdict(lines):
    """What the game said to a code: "done", "club", "bad", or None when it is not clear."""
    text = plain(" ".join(lines))
    if "alreadyredeemed" in text or "alreadyused" in text:
        return "done"
    if "invalid" in text or "expired" in text or "notvalid" in text or "doesntexist" in text:
        return "bad"
    if "jointhe" in text or "mustbeamember" in text or "clubmember" in text:
        return "club"
    return "done" if "redeemed" in text or "success" in text or "youreceived" in text else None


def offer(lines, name, price):
    """What the shop shows of this bee: "other", "owned", "short", "unsure", or where its buy button is."""
    text = [plain(t) for t, *_ in lines]
    if not any(plain(name) in t for t in text):
        return "other"
    if any(w in t for t in text for w in ("purchased", "alreadyown", "alreadybought", "soldout", "owned")):
        return "owned"
    if any("robux" in t for t in text):
        return "unsure"
    if any("cantafford" in t or "notenough" in t for t in text):
        return "short"
    if price not in [int(n.replace(",", "")) for t, *_ in lines for n in re.findall(r"\d[\d,]*", t)]:
        return "unsure"
    buttons = [(x, y) for (t, x, y), p in zip(lines, text) if p in ("purchase", "buy", "buynow")
               or re.fullmatch(r"(purchase|buy)(for)?%d(tickets?)?" % price, p)]
    return buttons[0] if len(buttons) == 1 else "unsure"


class Tent:
    def _snapshot(self, name):
        """Keep a picture of what was on screen, to see later what went wrong."""
        frame = self.io.frame() if self.help_folder else None
        if not frame:
            return ""
        try:
            os.makedirs(self.help_folder, exist_ok=True)
            with open(os.path.join(self.help_folder, name + ".png"), "wb") as fh:
                fh.write(frame.png())
            return " A picture is in data/help/%s.png." % name
        except OSError:
            return ""

    # ---- promo codes ----
    def codes_due(self):
        now, out = self.io.clock(), []
        for code in progress.codes(self.cfg["progress"]["codes"]):
            tried = self.last.get("nocode:" + code)
            if "code:" + code not in self.last and (tried is None or not 0 <= now - tried < WEEK):
                out.append(code)
        return out

    def redeem_codes(self):
        """Type the codes that were not used yet into the System menu."""
        due = self.codes_due()
        if not due or not self.reader or not self.hud.known() or not hasattr(self.io, "text"):
            return
        self.status = "Redeeming codes"
        gear = self.hud.part(GEAR, self.hud.offset() + 120)
        self._press(*gear)
        self.wait(0.8)
        spot, got, club = None, [], []
        if not self._code_box():
            self.log("The promo code box was not found, so no codes were redeemed." + self._snapshot("codes"))
        else:
            for code in due:
                spot = self._type_code(code, spot)
                if not spot:
                    self.log("The code could not be typed into the box, so no codes were redeemed." + self._snapshot("codes"))
                    break
                button = [n for n in self._text(PANEL) if plain(n[0]) == "redeem"]
                if not button:
                    break
                self._press(*button[0][1:])
                self.wait(1.2)
                said = verdict([t for t, *_ in self._text()])
                if said in ("done", "bad"):
                    self.last[("code:" if said == "done" else "nocode:") + code] = self.io.clock()
                    self.save_last()
                {"done": got, "club": club}.get(said, []).append(code)
                self.wait(1.0)
            if got:
                self.log("Codes redeemed, or used before: %s." % ", ".join(got))
            if club:
                self.log("These codes need the Bee Swarm Simulator Club group on Roblox: %s." % ", ".join(club))
        self._press(*gear)
        self.wait(0.4)

    def _code_box(self):
        """Places that may be the box for a code, the likeliest first. Empty when the menu is not open."""
        lines = self._text(PANEL)
        button = next((n for n in lines if plain(n[0]) == "redeem"), None)
        if not button:
            return []
        heads = [n for n in lines if "code" in plain(n[0]) and n[2] <= button[2] + 0.02]
        out = [n[1:] for n in heads if plain(n[0]) not in ("promocodes", "promocode", "codes")]
        out += [(button[1] * share, button[2]) for share in (0.45, 0.65)]
        for head in heads:
            out.append((head[1], (head[2] + button[2]) / 2))
        return out

    def _type_code(self, code, spot):
        """The place where typing worked, or None. The text is sent as text, so it can never press the game's keys."""
        for place in [spot] if spot else self._code_box():
            self._press(*place)
            self.wait(0.2)
            self.quick("backspace", 25)
            self.io.text(code)
            self.wait(0.4)
            if any(alike(n[0], code) >= 0.8 for n in self._text(PANEL)):
                return place
        return None

    # ---- the Ticket Tent ----
    def ticket_step(self):
        """Buy the next event bee when there are enough tickets. False when there is nothing to do."""
        if not self.cfg["progress"]["tickets"] or self.tent_off or not self.reader or self.scanned_at is None:
            return False
        step = progress.next_event_bee(self.cfg)
        if not step or self.active < max(self.tent_at, self.avoid.get(progress.TENT, 0)):
            return False
        price = step.items["Tickets"]
        if (self._have("Ticket") or 0) < price:
            return False
        self.log("You have %d tickets, so it is off to the Ticket Tent for the %s." % (self._have("Ticket"), step.name))
        self.travel(progress.TENT)
        self.status, self.phase = "Looking for the Ticket Tent", None
        if atlas.built_in(self.routes[progress.TENT]) and not self._to_tent():
            self.log('The Ticket Tent was not found. Record a route called "%s" that ends at its E button.%s'
                     % (progress.TENT, self._snapshot("tent")))
            self.tent_off = True
        else:
            said = self._buy_bee(step.name, price)
            if said in ("bought", "owned"):
                self.own_bee(step)
                self.log("Bought the %s egg for %d tickets. Hatching it is up to you." % (step.name, price)
                         if said == "bought" else "You have the %s already." % step.name)
                if said == "bought":
                    self._tally("Ticket", -price)
                    self.event("alert", "Bought the %s egg" % step.name)
            elif said == "short":
                self._tally("Ticket", -10 ** 9)         # misread: wait for the next scan
            else:
                self.tent_tries += 1
                self.tent_at, self.tent_off = self.active + AGAIN, self.tent_tries >= 2
                self.log("The %s could not be bought for sure, so nothing more was pressed.%s"
                         % (step.name, self._snapshot("tent")))
        self.reset()
        self.convert()
        return True

    def own_bee(self, step):
        for cfg in (self.cfg, self.own):
            if cfg and step.id not in cfg["progress_done"]:
                cfg["progress_done"].append(step.id)
        self.event("step", step.id)

    def _at_tent(self):
        return self._button() and any(w in self._label() for w in ("ticket", "tent", "shop"))

    def _to_tent(self):
        return self._at_tent() or any(self._sweep(key, back, tiles, self._at_tent) for key, back, tiles in AROUND)

    def _buy_bee(self, name, price):
        """ "bought", "owned", "short" or "unsure"."""
        self.status = "At the Ticket Tent"
        self.tap("e", 1.2)
        try:
            arrow = None
            for _ in range(TURNS):
                lines = self._text()
                said = offer(lines, name, price)
                if not isinstance(said, str):
                    return self._pay(said, name, price)
                if said != "other":
                    return said
                arrow = self._turn_page(lines, arrow)
                if not arrow:
                    return "unsure"
            return "unsure"
        finally:
            self.tap("e", 0.6)          # leave the shop

    def _turn_page(self, lines, arrow):
        """Show the next thing. The place of the arrow that worked, or None."""
        button = next(((x, y) for t, x, y in lines if re.match(r"(purchase|buy|cantafford|notenough)", plain(t))), None)
        spots = [arrow] if arrow else [(button[0] + d, button[1]) for d in ARROWS] if button else []
        before = {plain(t) for t, *_ in lines}
        for spot in spots:
            if spot[0] >= 1:
                break
            self._press(*spot)
            self.wait(0.6)
            now = {plain(t) for t, *_ in self._text()}
            if any(w.endswith(("egg", "bee", "treat")) for w in now - before):
                return spot
        return None

    def _pay(self, spot, name, price):
        self._press(*spot)
        self.wait(0.8)
        yes = self.hud.yes()
        if yes:
            asked = plain(" ".join(t for t, *_ in self._text()))
            if "robux" in asked or plain(name) not in asked:
                no = self.hud.no()
                if no:
                    self._press(*no)
                return "unsure"
            self._press(*yes)
            self.wait(0.8)
        return "bought" if offer(self._text(), name, price) == "owned" else "unsure"
