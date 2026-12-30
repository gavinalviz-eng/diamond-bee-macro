"""Commands from Discord, through the user's own bot in one channel.

Only messages from the owner's user ID count. Everything else is ignored, and the
bot token never appears in a log or an error.
"""
import json
import threading
import urllib.error
import urllib.request

from . import relay

API = "https://discord.com/api/v10/channels/%s/messages"
EVERY = 3.0
HELP = "Commands: status, start, pause, resume, stop, field NAME"


def ready(cfg):
    return bool(cfg["remote"] and cfg["token"] and cfg["channel"].isdigit()
                and cfg["owner"].isdigit())


def call(cfg, query="", body=None):
    """One request to Discord. Raises RuntimeError with a message safe to show."""
    req = urllib.request.Request(
        API % cfg["channel"] + query, json.dumps(body).encode() if body else None,
        {"Authorization": "Bot " + cfg["token"], "Content-Type": "application/json",
         "User-Agent": "DiscordBot (https://localhost, 1.0)"})
    try:
        with urllib.request.urlopen(req, timeout=15) as reply:
            return json.loads(reply.read() or b"null")
    except urllib.error.HTTPError as err:
        why = {401: "the bot token is wrong", 403: "the bot cannot read that channel",
               404: "that channel was not found"}.get(err.code, "error %d" % err.code)
        raise RuntimeError("Discord commands are not working: %s." % why) from None
    except (OSError, ValueError):
        raise RuntimeError("Discord commands are not working: Discord did not answer.") from None


class Remote:
    def __init__(self, settings, act, log, call=call, link=None, order=None):
        """settings() gives the report settings; act(word, rest) does it and returns a reply.

        link() gives the relay settings, and order(text) carries out the main account's message.
        """
        self.settings, self.act, self.log, self.call = settings, act, log, call
        self.link, self.order, self.inbox = link or (lambda: {"role": "Off"}), order, relay.Inbox()
        self.after = self.channel = None
        self.problem = ""
        self._stop = threading.Event()
        threading.Thread(target=self._run, daemon=True).start()

    def close(self):
        self._stop.set()

    def _run(self):
        while not self._stop.wait(EVERY):
            self.poll()

    def poll(self):
        cfg = self.settings()
        alt = self.link()["role"] == "Alt" and cfg["token"] and cfg["channel"].isdigit()
        if not ready(cfg) and not alt:
            self.after = None
            return
        try:
            self._read(cfg)
            self.problem = ""
        except RuntimeError as err:
            if str(err) != self.problem:        # say it once, not every three seconds
                self.problem = str(err)
                self.log(self.problem)

    def tell_alts(self, order):
        """Post a signed message for the other accounts, in the background."""
        cfg, link = self.settings(), self.link()
        if link["role"] != "Main" or len(link["key"]) < 8 or not cfg["token"] \
                or not cfg["channel"].isdigit():
            return

        def work():
            try:
                self.call(cfg, body={"content": relay.pack(link["key"], order),
                                     "allowed_mentions": {"parse": []}})
            except RuntimeError as err:
                self.log("The other accounts were not told: %s" % err)
        threading.Thread(target=work, daemon=True).start()

    def _read(self, cfg):
        if self.after is None or self.channel != cfg["channel"]:
            # Start from now, so old commands are never replayed.
            newest = self.call(cfg, "?limit=1")
            self.after = newest[0]["id"] if newest else "0"
            self.channel = cfg["channel"]
            return
        found = self.call(cfg, "?limit=20&after=" + self.after)
        for message in sorted(found or [], key=lambda m: int(m["id"])):
            self.after = message["id"]
            text = message.get("content", "").strip()
            link = self.link()
            if text.startswith(relay.MARK):
                order = self.inbox.open(link["key"], text) if link["role"] == "Alt" else None
                if order and self.order:
                    self.order(order)
                continue
            author = message.get("author", {})
            if not ready(cfg) or author.get("bot") or author.get("id") != cfg["owner"]:
                continue
            word, _, rest = text.lstrip("!").partition(" ")
            if word:
                reply = self.act(word.lower(), rest.strip())
                self.call(cfg, body={"content": reply[:1500], "allowed_mentions": {"parse": []}})
