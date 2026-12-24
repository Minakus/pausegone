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


def split_logo(ink):
    """Return (shape, left out). `ink` says how much each cell differs from the background, 0 to 255.

    Half of the strongest color is the limit that puts soft edges in the right place. Paler colors
    count when they stand apart from it or when they are flat; a slope next to it is an edge or a shadow.
    """
    half = max(ink.max() / 2, 8)
    rim = np.concatenate([ink[0], ink[-1], ink[:, 0], ink[:, -1]])
    ground = max(12, 2 * rim[rim <= half].max(initial=0))  # paper in a photo is not one even color
    joined, before = ink > half, None
    while before is None or (joined != before).any():
        before, joined = joined, grow(joined) & (ink > ground)
    flat = (ink > ground) & (ink <= half) & (abs(around(ink) - ink).max(0) < 12)
    pale = flat | (ink > max(ground, 24)) & ~joined
    shape = (ink > half) | flat | grow(pale, 2) & (ink > max(ground, (ink * pale).max() / 2))
    return shape, (ink > 8) & ~grow(shape, 2)


def thin_share(mask):
    """Share of the shape that is lost when one grain is shaved off every edge."""
    return 1 - (mask & around(mask).all(0)).sum() / mask.sum()
