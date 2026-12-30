"""Memory Match. Remembers every tile it has seen and never wastes a chance on purpose.

It is told how to flip a tile and gets back a small picture of it. Somebody else says which
prizes are not wanted.
"""
ALIKE = 18      # average colour difference (0-255) below which two tiles are the same


def alike(a, b):
    return len(a) == len(b) and sum(abs(x - y) for x, y in zip(a, b)) / max(1, len(a)) < ALIKE


def play(count, chances, flip, settle, unwanted=lambda i: False):
    """flip(i) turns a tile over and returns its picture, or None when the game is over.
    settle() waits for the turn to end. Pairs that are unwanted are left for last.

    Returns one tile of every pair that was matched.
    """
    seen, done, won = {}, set(), []

    def known_pair(fussy=True):
        left = [i for i in seen if i not in done and not (fussy and unwanted(i))]
        for n, a in enumerate(left):
            for b in left[n + 1:]:
                if alike(seen[a], seen[b]):
                    return a, b
        return None

    for _ in range(chances):
        if len(done) >= count - 1:
            break
        fresh = [i for i in range(count) if i not in seen]
        pair = known_pair() or (None if fresh else known_pair(False))
        if pair:
            a, b = pair
            if flip(a) is None or flip(b) is None:
                break
        else:
            if not fresh:
                break
            a, look = fresh[0], flip(fresh[0])
            if look is None:
                break
            seen[a] = look
            b = next((i for i in seen if i != a and i not in done and not unwanted(i)
                      and alike(seen[i], seen[a])), None)
            if b is None and len(fresh) < 2:        # the last tile: its partner is one of those left for last
                b = next((i for i in seen if i != a and i not in done and alike(seen[i], seen[a])), None)
                if b is None or flip(b) is None:
                    break
            elif b is None:
                b = fresh[1]
                look = flip(b)
                if look is None:
                    break
                seen[b] = look
            elif flip(b) is None:
                break
        if alike(seen[a], seen[b]):
            done |= {a, b}
            won.append(a)
        settle()
    return won
