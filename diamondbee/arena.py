"""What the Coconut Crab fight looks like on screen, turned into places on the ground. No AI model needed.

The game paints a red circle where a coconut will land. Sizes and the camera were measured from
pictures of real fights: zoomed out by the macro, looking down 22 degrees, with you in the middle.
All places here are studs from you: (sideways, forward).
"""
import math

LENS = 0.714                # the picture's height, times this, is one stud wide at a distance of one stud
DOWN = math.radians(21.8)   # how far the camera looks down
HIGH, BACK = 22.7, 45.5     # how high above the ground it is, and how far behind you
ROUND = 19.0                # studs from the middle of a red circle to its edge
CELL = 5                    # studs between the places looked at
BAR = 6.56                  # the crab's health bar: its width over the picture's height, times its distance
SIN, COS = math.sin(DOWN), math.cos(DOWN)
CELLS = [(i, j) for j in range(-6, 18) for i in range(-16, 17)]
REACH = range(-4, 5)
DISC = [(i, j) for i in REACH for j in REACH if math.hypot(i, j) * CELL <= ROUND]


def on_screen(x, z, aspect):
    """Where a place on the ground is in the picture, as fractions of it, or None if out of view."""
    d = BACK + z
    depth = d * COS + HIGH * SIN
    if depth <= 1:
        return None
    sx = 0.5 + LENS * x / depth / aspect
    sy = 0.5 + LENS * (HIGH * COS - d * SIN) / depth
    return (sx, sy) if 0 <= sx < 1 and 0.3 < sy < 0.88 else None


def is_red(r, g, b):
    """The see-through red of a circle, over flowers. Pink flames and orange lights are not it."""
    return r >= 185 and r > 1.7 * g and r > 1.7 * b and abs(g - b) < 40


def circles(frame):
    """[(sideways, forward)] of the middle of every red circle on the ground, clearest first."""
    if not frame:
        return []
    w, h, data, aspect, red, clear = frame.w, frame.h, frame.data, frame.w / frame.h, set(), set()
    for i, j in CELLS:
        hits = known = 0
        for a, b in ((-1, -1), (1, -1), (-1, 1), (1, 1)):
            at = on_screen(i * CELL + a, j * CELL + b, aspect)
            if at:
                k = (int(at[1] * h) * w + int(at[0] * w)) * 4
                known += 1
                hits += is_red(data[k + 2], data[k + 1], data[k])
        if known:
            (red if hits * 2 >= known else clear).add((i, j))
    out = []
    while len(red) >= 8 and len(out) < 8:
        votes = {}
        for cells, worth in ((red, 1.0), (clear, -0.7)):
            for i, j in cells:
                for a, b in DISC:
                    votes[i + a, j + b] = votes.get((i + a, j + b), 0) + worth
        (ti, tj), top = max(votes.items(), key=lambda v: v[1])
        # The middle of equally good ones, but never halfway to another circle.
        best = [c for c, v in votes.items() if v > top - 0.5 and math.dist(c, (ti, tj)) <= 2]
        ci, cj = (sum(c[n] for c in best) / len(best) for n in (0, 1))
        inside = {(i, j) for i, j in red if math.hypot(i - ci, j - cj) * CELL <= ROUND + 2}
        if top < 3 or len(inside) < 8:
            break
        out.append((ci * CELL, cj * CELL))
        red = {(i, j) for i, j in red if math.hypot(i - ci, j - cj) * CELL > ROUND + CELL}
    return out


def crab_place(x, width, aspect):
    """The crab from you, from where its health bar is and how wide it looks, all as fractions."""
    depth = BAR / max(width * aspect, 1e-6)
    return (x - 0.5) * aspect / LENS * depth, depth / COS - BACK


def my_health(frame):
    """Your own health as a fraction, from the bar in the top right corner, or None. It hides when full."""
    if not frame:
        return None
    best = 0
    for y in range(6, min(frame.h, 36)):
        run = 0
        for x in range(frame.w):
            r, g, b = frame.px(x, y)
            run = run + 1 if b < 60 and max(r, g) > 170 else 0
            best = max(best, run)
    return min(1.0, best / 120) if best >= 3 else None
