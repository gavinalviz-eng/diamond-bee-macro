"""Counting the bees in your hive from a picture of it.

Every slot with a bee has a raised amber rim; an empty one does not. The slots are a honeycomb of five
columns, filled from the bottom row up and from the left in each row. The second and fourth column stand half
a slot higher. So for any number of bees it is known where rims must be, and the number that fits best wins.
"""
WIDE = 1280                     # pixels across, for the picture look() is given
COLUMNS, ROWS = 5, 10
MISSING = 0.3                   # what an edge that does not show costs: a bee or a combo may cover it
GREEN, BLUE = 0.8, 0.45
LIGHT = 125                     # how bright a rim is at least; it is darker at night
# Cut-outs with the hive in them when you face it: half the width in picture heights, and the top.
CUTS = ((0.15, 0.02), (0.15, 0.10), (0.187, 0.02))


def _rims(frame, box):
    """Rows of booleans: where the colour of a rim shows."""
    x0, x1 = int(box[0] * frame.w), int(box[2] * frame.w)
    d, out = frame.data, []
    for y in range(int(box[1] * frame.h), int(box[3] * frame.h)):
        row = d[(y * frame.w + x0) * 4:(y * frame.w + x1) * 4]
        out.append([r >= LIGHT and 0.55 * r <= g <= GREEN * r and b <= BLUE * g
                    for b, g, r in zip(row[0::4], row[1::4], row[2::4])])
    return out


def _line(points):
    """The middle slope and height through (y, x) points, so a few wrong ones do not matter."""
    slopes = sorted((b[1] - a[1]) / (b[0] - a[0]) for i, a in enumerate(points) for b in points[i + 1:])
    slope = slopes[len(slopes) // 2] if slopes else 0.0
    return slope, sorted(x - slope * y for y, x in points)[len(points) // 2]


def _sides(rims):
    """(left edge, right edge) of the comb as lines, and the first and last row with rims."""
    w = len(rims[0])
    seen = [y for y, row in enumerate(rims) if sum(row) >= 0.03 * w]
    if len(seen) < 25:
        return None
    top, bottom = seen[0], seen[-1]
    band, left, right = max(8, w // 10), [], []
    for y in range(top, bottom - band // 2, band // 2):
        count = [sum(col) for col in zip(*rims[y:y + band])]
        there = [x for x, n in enumerate(count) if n >= 3]
        if there:
            left.append((y + band / 2, there[0]))
            right.append((y + band / 2, there[-1]))
    if len(left) < 3:
        return None
    return _line(left), _line(right), top, bottom


def _edges(rims, sides):
    """How much of each column's flat edge is rim in every row, and each row's place in slot widths."""
    (ls, l0), (rs, r0), _, _ = sides
    w, across, places, total = len(rims[0]), [[] for _ in range(COLUMNS)], [], 0.0
    for y, row in enumerate(rims):
        wide = max(20.0, (rs - ls) * y + r0 - l0)
        total += 1 / wide               # so that every slot is equally tall, however the picture narrows
        places.append(total)
        for c, out in enumerate(across):
            mid, half = ls * y + l0 + wide * (1 + 1.5 * c) / 8, max(2, wide / 8 * 0.42)
            a, b = max(0, int(mid - half)), min(w, int(mid + half) + 1)
            out.append(sum(row[a:b]) / max(1, b - a))
    # An edge is a thin line. A lit wall is the same colour but thick, so what lies above and below is taken off.
    far, thin = max(3, round(w / 28)), []
    for at in across:
        near = [max(at[max(0, y - 1):y + 2]) for y in range(len(at))]
        thin.append([max(0.0, near[y] - (at[max(0, y - far)] + at[min(len(at) - 1, y + far)]) / 2) for y in range(len(at))])
    return thin, places


def heights(bees):
    return [bees // COLUMNS + (c < bees % COLUMNS) for c in range(COLUMNS)]


def fit(frame, box):
    """[(how well it fits, bees), ...], the best first. Empty when no comb is in view."""
    rims = _rims(frame, box)
    sides = _sides(rims)
    if not sides:
        return []
    (ls, l0), (rs, r0), top, bottom = sides
    wide, mid = (rs - ls) * (top + bottom) / 2 + r0 - l0, (top + bottom) / 2
    if not 0.2 * len(rims[0]) <= wide <= 0.98 * len(rims[0]) or bottom - top < 0.35 * wide:
        return []
    if sum(map(sum, rims[top:bottom + 1])) > 0.55 * (bottom - top + 1) * wide:
        return []                       # the wall itself is this colour in this light
    edges, places = _edges(rims, sides)
    # row for a place, looked up in small steps
    step = (places[-1] - places[0]) / (3 * len(places))
    rows, y = [], 0
    for i in range(3 * len(places) + 1):
        while y + 1 < len(places) and places[y] < places[0] + i * step:
            y += 1
        rows.append(y)

    def rim(c, place):
        i = int((place - places[0]) / step)
        return edges[c][rows[i]] if 0 <= i < len(rows) else None

    best = {}
    for tall in range(150, 220, 3):                     # a slot's height in widths of the comb: the view is slanted
        tall /= 1000
        for lean in (-0.012, -0.006, 0.0, 0.006, 0.012):    # and slots further up look a little taller or flatter
            for shift in range(-15, 7):
                floor = places[bottom] + shift * tall / 12
                sums = []
                below = sum(rim(c, floor + tall) or 0.0 for c in (0, COLUMNS - 1))
                for c in range(COLUMNS):
                    raised, run, col = c % 2 / 2, 0.0, []
                    for n in range(ROWS + 2):
                        up = n + raised
                        seen = rim(c, floor - up * tall * (1 + lean * up))
                        run += 0.0 if seen is None else seen - MISSING
                        col.append((run, (col[-1][1] if col else 0.0) + (seen or 0.0)))
                    sums.append(col)
                for bees in range(COLUMNS, COLUMNS * ROWS + 1):
                    score = -below
                    for col, high in zip(sums, heights(bees)):
                        score += col[high][0] - (col[-1][1] - col[high][1])     # no rims above the top
                    if score > best.get(bees, -99):
                        best[bees] = score
    return sorted(((round(v, 2), n) for n, v in best.items()), reverse=True)


def look(frame):
    """How many bees the hive has, or None when this picture does not surely say.

    Several cut-outs are read on their own, and at least two must agree with none against.
    """
    if not frame:
        return None
    sure, tall = [], frame.h / frame.w
    for half, top in CUTS:
        found = fit(frame, (0.5 - half * tall, top, 0.5 + half * tall, 0.64))
        if not found or found[0][0] <= 4:
            continue
        score, bees = found[0]
        edges = bees + COLUMNS                  # every bee has one on top, and the lowest have one below too
        clear = score / edges + MISSING >= 0.93     # nearly all of them show, so one that does not says a lot
        if score - found[1][0] >= (0.2 if clear else 0.5):
            sure.append(bees)
    return sure[0] if len(sure) >= 2 and len(set(sure)) == 1 else None
