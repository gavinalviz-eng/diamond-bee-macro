"""Honey over time: keeping the readings, working out the rate, and drawing the graph."""
import re

from .win import Frame

KEEP = 3000                 # readings, one a minute: about two days
SHORT = " KMBTQ"


def read_honey(lines):
    """The largest whole number on show, or None. '1,234,567' and '1.23B' both work."""
    best = None
    for text in lines:
        for m in re.finditer(r"(\d[\d,. ]*\d|\d)\s?([KMBTQ]?)\b", text, re.I):
            digits, unit = m.group(1).replace(" ", ""), m.group(2).upper()
            if unit:
                try:
                    value = float(digits.replace(",", "")) * 1000 ** SHORT.index(unit)
                except ValueError:
                    continue
            else:
                value = float(re.sub(r"\D", "", digits))
            best = value if best is None else max(best, value)
    return best


def agree(a, b):
    """Two readings moments apart must match, or one of them was misread."""
    return a is not None and b is not None and abs(a - b) <= 0.02 * max(a, b, 1)


def add(points, now, honey):
    points.append([now, honey])
    del points[:-KEEP]


def clean(raw):
    out = []
    for p in raw if isinstance(raw, list) else ():
        try:
            out.append([float(p[0]), float(p[1])])
        except (TypeError, ValueError, IndexError):
            pass
    return out[-KEEP:]


def recent(points, hours, now):
    return [p for p in points if now - p[0] <= hours * 3600]


def per_hour(points):
    """Honey made per hour. Spending is left out, so a purchase is not a loss."""
    if len(points) < 2 or points[-1][0] - points[0][0] < 60:
        return 0.0
    made = sum(max(0.0, b[1] - a[1]) for a, b in zip(points, points[1:]))
    return made * 3600 / (points[-1][0] - points[0][0])


def short(value):
    n = 0
    while value >= 1000 and n < len(SHORT) - 1:
        value, n = value / 1000, n + 1
    return ("%.0f" if n == 0 else "%.2f") % value + SHORT[n].strip()


def picture(points, w=720, h=260):
    """The graph as a picture for Discord, or None with too little to draw."""
    if len(points) < 2:
        return None
    back, grid, line = b"\x16\x1d\x21\xff", b"\x27\x34\x3a\xff", b"\x3d\xb8\xf5\xff"
    rows = [bytearray((grid if y % 52 == 0 else back) * w) for y in range(h)]
    t0, t1 = points[0][0], points[-1][0]
    low, high = min(p[1] for p in points), max(p[1] for p in points)
    pad = 12

    def spot(p):
        x = pad + (p[0] - t0) / max(1.0, t1 - t0) * (w - 2 * pad)
        y = h - pad - (p[1] - low) / max(1.0, high - low) * (h - 2 * pad)
        return x, y
    spots = [spot(p) for p in points]
    for (x0, y0), (x1, y1) in zip(spots, spots[1:]):
        steps = int(max(abs(x1 - x0), abs(y1 - y0))) + 1
        for i in range(steps + 1):
            x, y = int(x0 + (x1 - x0) * i / steps), int(y0 + (y1 - y0) * i / steps)
            for yy in (y, y + 1, y + 2):
                if 0 <= yy < h:
                    rows[yy][x * 4:x * 4 + 8] = line * 2
    return Frame(w, h, b"".join(bytes(r[:w * 4]) for r in rows))
