"""Discord webhook reports."""
import json
import re
import threading
import urllib.error
import urllib.request
import uuid

WEBHOOK = re.compile(r"https://(?:ptb\.|canary\.)?discord(?:app)?\.com/api/(?:v\d+/)?webhooks/\d+/[\w-]+")
COLOURS = {"start": 0x8FD694, "report": 0xF5B83D, "end": 0xB9F2EC,
           "problem": 0xFF8A75, "alert": 0xF5B83D, "error": 0xFF8A75}


def valid(url):
    return bool(WEBHOOK.fullmatch(url))


def clock(seconds):
    return "%d:%02d" % (seconds // 3600, seconds % 3600 // 60)


def lines(stats, active):
    s = stats
    out = [("Running for", clock(active)), ("Time gathering", clock(s["gather_s"])),
           ("Field trips", str(s["trips"])), ("Bags filled", "%.1f" % s["bags"]),
           ("Bags per hour", "%.1f" % (s["bags"] / (active / 3600) if active > 60 else 0)),
           ("Tokens reached", str(s["tokens"])), ("Errands", str(s["errands"]))]
    if s["rejoins"]:
        out.append(("Rejoins", str(s["rejoins"])))
    return out


def build(kind, text, stats=None, active=0, ping="", picture=False, more=()):
    embed = {"title": "Diamond Bee Macro", "description": text[:1500],
             "color": COLOURS.get(kind, COLOURS["report"])}
    if stats:
        embed["fields"] = [{"name": k, "value": v, "inline": True}
                           for k, v in lines(stats, active) + list(more)]
    if picture:
        embed["image"] = {"url": "attachment://game.png"}
    body = {"username": "Diamond Bee", "embeds": [embed], "allowed_mentions": {"parse": []}}
    if ping.isdigit() and kind in ("problem", "error"):
        body["content"] = "<@%s>" % ping
        body["allowed_mentions"]["users"] = [ping]
    return body


def post(url, body, png=None):
    """Send it. Raises RuntimeError with a message that never contains the URL."""
    if not valid(url):
        raise RuntimeError("That is not a Discord webhook URL")
    data, ctype = json.dumps(body).encode(), "application/json"
    if png:
        mark = uuid.uuid4().hex.encode()
        data = (b"--" + mark + b'\r\nContent-Disposition: form-data; name="payload_json"\r\n'
                b"Content-Type: application/json\r\n\r\n" + data + b"\r\n--" + mark
                + b'\r\nContent-Disposition: form-data; name="files[0]"; filename="game.png"\r\n'
                b"Content-Type: image/png\r\n\r\n" + png + b"\r\n--" + mark + b"--\r\n")
        ctype = "multipart/form-data; boundary=" + mark.decode()
    req = urllib.request.Request(url, data, {"Content-Type": ctype,
                                             "User-Agent": "DiamondBeeMacro/1.0"})
    try:
        with urllib.request.urlopen(req, timeout=20):
            pass
    except urllib.error.HTTPError as err:
        raise RuntimeError("Discord refused the report (error %d)" % err.code) from None
    except OSError:
        raise RuntimeError("Could not reach Discord") from None


def send(cfg, kind, text, stats=None, active=0, frame=None, done=None, more=()):
    """Send in the background. done(error or None) runs on that thread."""
    def work():
        error = None
        try:
            png = frame.png() if frame else None
            post(cfg["url"], build(kind, text, stats, active, cfg["ping"], bool(png), more), png)
        except RuntimeError as err:
            error = str(err)
        if done:
            done(error)
    thread = threading.Thread(target=work, daemon=True)
    thread.start()
    return thread
