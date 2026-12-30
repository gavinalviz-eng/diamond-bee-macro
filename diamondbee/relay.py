"""Messages between your own accounts, through your own Discord channel.

Each message is signed with a key only your copies know, and is too old after two
minutes. So nobody else in the channel can steer an alt, and no port is opened.
"""
import hashlib
import hmac
import time

MARK, FRESH = "db-relay", 120
ROLES = ("Off", "Main", "Alt")


def _seal(key, body):
    return hmac.new(key.encode(), body.encode(), hashlib.sha256).hexdigest()[:32]


def pack(key, order, now=None):
    body = "%d %s" % ((time.time() if now is None else now) * 1000, order)
    return "%s %s %s" % (MARK, _seal(key, body), body)


class Inbox:
    """Opens messages, each one once."""

    def __init__(self):
        self.newest = 0

    def open(self, key, text, now=None):
        """The order inside, or None if it is not ours, is old, or was seen before."""
        parts = text.split(" ", 2)
        if len(key) < 8 or len(parts) != 3 or parts[0] != MARK \
                or not hmac.compare_digest(parts[1].encode(), _seal(key, parts[2]).encode()):
            return None
        stamp, _, order = parts[2].partition(" ")
        now = (time.time() if now is None else now) * 1000
        if int(stamp) <= self.newest or abs(now - int(stamp)) > FRESH * 1000:
            return None
        self.newest = int(stamp)
        return order
