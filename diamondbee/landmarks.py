"""Knowing a place by how it looks, and how far off we are standing.

Nobody has to mark anything. The macro keeps a small picture of each checkpoint from
trips that worked. Once two of them agree, later pictures are laid over them: the shift
that fits best says how many studs away we are. A picture that fits nothing says nothing,
and the walk simply goes on.
"""
import base64
import math
from operator import itemgetter, mul


# The part of the window where the field shows. The edges are game menus.
VIEW = (0.12, 0.17, 0.88, 0.82)

WIDE = 96               # pixels across the window
REACH = (12, 9)         # the furthest shift that is tried, in pixels
GOOD = 0.6              # this much alike or more (1 is identical) counts as the same place
POOR = 0.3              # less than this, in the same light, is somewhere else
AGREE = 6.0             # studs: two pictures of one checkpoint are never further apart
KEEP = 8                # pictures of one place


class Shot:
    """A small blurred picture as two layers: how bright, and how red or blue."""

    def __init__(self, w, h, layers):
        self.w, self.h, self.layers = w, h, layers
        self.bright = sum(layers[0]) / len(layers[0])


def _blur(px, w, h):
    rows = []
    for y in range(h):
        r = px[y * w:(y + 1) * w]
        rows.append([(a + b + c) for a, b, c in zip([r[0]] + r[:-1], r, r[1:] + [r[-1]])])
    out = bytearray()
    for y in range(h):
        out += bytes((a + b + c) // 9 for a, b, c in
                     zip(rows[max(0, y - 1)], rows[y], rows[min(h - 1, y + 1)]))
    return bytes(out)


def _spread(layer):
    mean = sum(layer) / len(layer)
    return math.sqrt(sum((v - mean) ** 2 for v in layer) / len(layer))


def take(frame):
    """A Shot of the part of the window where the ground shows, or None if it is blank."""
    if frame is None or frame.w < 40:
        return None
    x0, x1 = int(VIEW[0] * frame.w), int(VIEW[2] * frame.w)
    y0, y1 = int(VIEW[1] * frame.h), int(VIEW[3] * frame.h)
    d, light, warm = frame.data, [], []
    for y in range(y0, y1):
        a, b = (y * frame.w + x0) * 4, (y * frame.w + x1) * 4
        blue, green, red = d[a:b:4], d[a + 1:b:4], d[a + 2:b:4]
        light += [(2 * r + 5 * g + u) >> 3 for r, g, u in zip(red, green, blue)]
        warm += [(r - u + 256) >> 1 for r, u in zip(red, blue)]
    w, h = x1 - x0, y1 - y0
    if h < 2 * REACH[1] + 4:
        return None
    shot = Shot(w, h, (_blur(light, w, h), _blur(warm, w, h)))
    return shot if max(map(_spread, shot.layers)) >= 3 else None


_picks = {}


def _pick(w, h, sx, sy):
    """Which pixels lie over each other at a shift, leaving out the player in the middle."""
    key = (w, h, sx, sy)
    if key not in _picks:
        x0, x1, y0, y1 = 0.42 * w, 0.58 * w, 0.32 * h, 0.72 * h
        hidden = {y * w + x for y in range(h) for x in range(w) if x0 <= x < x1 and y0 <= y < y1}
        a = [y * w + x for y in range(max(0, -sy), min(h, h - sy)) for x in range(max(0, -sx), min(w, w - sx))]
        pairs = [(i, i + sy * w + sx) for i in a if i not in hidden and i + sy * w + sx not in hidden]
        _picks[key] = itemgetter(*(i for i, _ in pairs)), itemgetter(*(j for _, j in pairs)), len(pairs)
    return _picks[key]


def _alike(shot, ref, sx, sy):
    pa, pb, n = _pick(shot.w, shot.h, sx, sy)
    total = weight = 0.0
    for one, two in zip(shot.layers, ref.layers):
        a, b = pa(one), pb(two)
        sa, sb = sum(a), sum(b)
        va, vb = sum(map(mul, a, a)) - sa * sa / n, sum(map(mul, b, b)) - sb * sb / n
        if min(va, vb) < 4 * n:         # nothing to see in this layer
            continue
        total += (sum(map(mul, a, b)) - sa * sb / n) / math.sqrt(va * vb)
        weight += 1
    return total / weight if weight else 0.0


def compare(shot, ref):
    """(likeness, right, down): how far, in pixels, `shot` was taken from `ref`."""
    if (shot.w, shot.h) != (ref.w, ref.h):
        return 0.0, 0.0, 0.0
    seen = {}

    def at(x, y):
        if abs(x) > REACH[0] or abs(y) > REACH[1]:
            return -1.0
        if (x, y) not in seen:
            seen[x, y] = _alike(shot, ref, x, y)
        return seen[x, y]
    for x in range(-REACH[0], REACH[0] + 1, 2):
        for y in range(-REACH[1] + 1, REACH[1], 2):
            at(x, y)
    peaks = []
    for spot in sorted(seen, key=seen.get, reverse=True)[:6]:
        while True:
            x, y = spot
            best = max(((x + i, y + j) for i in (-1, 0, 1) for j in (-1, 0, 1)), key=lambda p: at(*p))
            if at(*best) <= at(*spot):
                break
            spot = best
        if spot not in peaks:
            peaks.append(spot)
    top = max(at(*p) for p in peaks)
    # Flowers repeat, so several shifts can fit about as well. The smallest is the likely one.
    x, y = min((p for p in peaks if at(*p) >= top - 0.04), key=lambda p: math.hypot(*p))

    def between(before, mid, after):
        bend = before - 2 * mid + after
        return max(-0.5, min(0.5, (before - after) / (2 * bend))) if bend < -1e-9 and min(before, after) > -1 else 0.0
    score = at(x, y)
    return score, x + between(at(x - 1, y), score, at(x + 1, y)), y + between(at(x, y - 1), score, at(x, y + 1))


class Marks:
    """The pictures of every checkpoint. `table` is {place: [{shot, at, group}]}."""

    def __init__(self, table=None, save=None):
        self.table, self.save = table if table is not None else {}, save or (lambda: None)

    def find(self, key, shot, scale):
        """("near", right, ahead) in studs from the right spot, ("lost",), or ("unsure",)."""
        rows = [r for r in self.table.get(key, []) if r["group"] and (r["shot"].w, r["shot"].h) == (shot.w, shot.h)]
        best, close = (0.0,), 0.0
        for r in rows:
            score, x, y = compare(shot, r["shot"])
            best = max(best, (score, r["at"][0] + x * scale, r["at"][1] - y * scale))
            if abs(r["shot"].bright - shot.bright) < 0.2 * max(20.0, r["shot"].bright):
                close = max(close, score)
        if best[0] >= GOOD:
            return "near", best[1], best[2]
        alike = [r for r in rows if abs(r["shot"].bright - shot.bright) < 0.2 * max(20.0, r["shot"].bright)]
        if len(alike) >= 3 and close < POOR:
            return ("lost",)
        return ("unsure",)

    def add(self, key, shot, scale):
        """Remember a picture from a trip that worked."""
        rows = [r for r in self.table.get(key, []) if (r["shot"].w, r["shot"].h) == (shot.w, shot.h)]
        new, best = {"shot": shot, "at": [0.0, 0.0], "group": 0}, None
        for r in rows:
            score, x, y = compare(shot, r["shot"])
            if score >= GOOD and math.hypot(x, y) * scale <= AGREE and (best is None or score > best[0]):
                best = score, r, x * scale, -y * scale
        if best:
            _, r, right, ahead = best
            if not r["group"]:
                r["group"] = 1 + max(q["group"] for q in rows)
            size = sum(q["group"] == r["group"] for q in rows)
            if size >= 4:
                return                  # known well enough
            new["group"], new["at"] = r["group"], [r["at"][0] + right, r["at"][1] + ahead]
            rows.append(new)
            # The right spot is the middle one of the trips that worked.
            same = [q for q in rows if q["group"] == new["group"]]
            for axis in (0, 1):
                mid = sorted(q["at"][axis] for q in same)
                mid = (mid[(len(mid) - 1) // 2] + mid[len(mid) // 2]) / 2
                for q in same:
                    q["at"][axis] -= mid
        else:
            rows.append(new)
        while len(rows) > KEEP:
            rows.remove(next((r for r in rows if not r["group"]), rows[0]))
        self.table[key] = rows

    def known(self, name):
        """How many checkpoints of a route are known, for the Routes page."""
        return sum(1 for k, rows in self.table.items()
                   if k.rpartition("#")[0] == name and any(r["group"] for r in rows))

    def forget(self, name):
        for k in [k for k in self.table if k.rpartition("#")[0] == name]:
            del self.table[k]


# ---- saving ----
def pack(table):
    return {k: [{"w": r["shot"].w, "h": r["shot"].h, "at": [round(v, 2) for v in r["at"]], "group": r["group"],
                 "layers": [base64.b64encode(bytes(p)).decode() for p in r["shot"].layers]} for r in rows]
            for k, rows in table.items()}


def unpack(raw):
    if not isinstance(raw, dict):
        raise ValueError("Bad pictures")
    out = {}
    for k, rows in raw.items():
        good = []
        for r in rows if isinstance(rows, list) else []:
            try:
                w, h, group = int(r["w"]), int(r["h"]), int(r["group"])
                layers = tuple(base64.b64decode(p, validate=True) for p in r["layers"])
                right, ahead = (float(v) for v in r["at"])
            except (KeyError, TypeError, ValueError):
                continue
            if len(layers) == 2 and 30 <= w <= WIDE and 22 <= h <= 400 and all(len(p) == w * h for p in layers) \
                    and math.isfinite(right + ahead):
                good.append({"shot": Shot(w, h, layers), "at": [right, ahead], "group": max(0, group)})
        if good:
            out[str(k)] = good[:KEEP]
    return out
