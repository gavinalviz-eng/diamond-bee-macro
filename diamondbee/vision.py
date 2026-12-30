"""Comparing two small pictures. hud.py reads the game's own interface."""


def difference(a, b):
    """Average change between two small frames of the same size, 0-255."""
    if a.w != b.w or a.h != b.h:
        return 255.0
    return sum(abs(x - y) for x, y in zip(a.data, b.data)) / max(1, len(a.data) * 3 // 4)
