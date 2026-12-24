# Author: Minakus
"""Grid logic: which cells of a picture are the shape, and is that shape thick enough?"""
import numpy as np


def around(a):
    """The four neighbours of every cell; outside the picture they count as 0."""
    p = np.pad(a, 1)
    return np.stack([p[:-2, 1:-1], p[2:, 1:-1], p[1:-1, :-2], p[1:-1, 2:]])


def grow(mask, steps=1):
    for _ in range(steps):
        mask = mask | around(mask).any(0)
    return mask


def spread(cells, step):
    """Add every cell that can be reached from `cells`. step says from which of its neighbours a cell may be entered."""
    while True:
        more = cells | (around(cells) & step).any(0)
        if (more == cells).all():
            return cells
        cells = more


def split_logo(ink):
    """Return (shape, left out). `ink` says how much each cell differs from the background, 0 to 255.

    An edge belongs where half of its own color is reached, and a logo can have several colors. So every cell looks
    up the slope it is on: it counts when it has more than half of the ink at the top. A gap ends the climb, so a
    stronger color next to it does not matter. A soft shadow leads up to the shape that casts it and stays out.
    """
    near, half, edge = around(ink), ink.max() / 2, np.ones(ink.shape, bool)
    edge[1:-1, 1:-1] = False
    rim = np.sort(np.where(ink > half, 0, ink)[edge])
    paper = min(3 * rim[rim.size // 2], half)  # in a photo it is uneven and has specks
    top = ink
    for _ in range(max(2, int(max(ink.shape) / 20 + 0.5))):
        top = np.maximum(top, (around(top) * (near > ink)).max(0))
    shape = (ink > max(6, paper)) & (top > 12) & (2 * ink > top)
    shape = spread(shape, near <= ink)  # where two colors touch, the paler one is on a slope as well
    return shape, (ink > 8) & ~grow(shape, 2)


def thin_share(mask):
    """Share of the shape that is lost when one grain is shaved off every edge."""
    return 1 - (mask & around(mask).all(0)).sum() / mask.sum()
