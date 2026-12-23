# Author: Minakus
"""The claim itself: a still hides the shape, two frames reveal it."""
import numpy as np
import pytest

from measure import auc, motion_map, still_scores
from pausegone import DIRECTIONS, frame, make_noise

# a blocky H, so that the result does not depend on the installed fonts
MASK = np.zeros((90, 90), bool)
MASK[20:70, 25:33] = MASK[20:70, 57:65] = MASK[41:49, 25:65] = True


def frames(direction="up", steps=90, seed=1):
    axis, sign = DIRECTIONS[direction]
    noise = make_noise(*MASK.shape, np.random.default_rng(seed))
    return [frame(noise, MASK, t, axis, sign).astype(float) for t in range(steps)]


def neighbours(f, where):
    """Correlation between each cell and the next one down, inside one region only."""
    both = where[:-1] & where[1:]
    return np.corrcoef(f[:-1][both], f[1:][both])[0, 1]


def test_shape_and_ground_have_the_same_statistics():
    stats = [[(f[w].mean(), f[w].std(), neighbours(f, w)) for w in (MASK, ~MASK)]
             for seed in range(40) for f in frames(steps=1, seed=seed)]
    shape, ground = np.mean(stats, axis=0)
    assert np.abs(shape - ground).max() < 0.02


@pytest.mark.parametrize("direction", DIRECTIONS)
def test_still_hides_and_motion_reveals(direction):
    axis, sign = DIRECTIONS[direction]
    fs = frames(direction)
    assert still_scores(fs[::3], MASK, 2)[0] < 0.6
    found = motion_map(fs[:2], axis, sign)
    assert auc(found, MASK) > 0.98
    assert ((found > 0) == MASK).mean() > 0.95


@pytest.mark.parametrize("spoil", [lambda f: f + 0.15 * MASK, lambda f: f * (1 - 0.15 * MASK)])
def test_the_still_score_can_fail(spoil):
    """Control: a slightly brighter or paler shape is caught, so a low score means something."""
    assert still_scores([spoil(f) for f in frames()[::3]], MASK, 2)[0] > 0.6


def test_loop_has_no_seam():
    noise = make_noise(*MASK.shape, np.random.default_rng(0))
    assert (frame(noise, MASK, MASK.shape[0]) == frame(noise, MASK, 0)).all()


def test_no_row_repeats_inside_a_frame():
    f = frames(steps=1)[0]
    assert len(np.unique(f, axis=0)) == len(f)


def test_averaging_a_whole_loop_gives_the_shape_away():
    """The README says this is not protection. Keep that statement true."""
    mean = np.mean(frames(), axis=0)
    down = np.abs(np.diff(mean, axis=0))
    edge = MASK[1:] != MASK[:-1]
    assert down[~edge].max() < 1e-9 < down[edge].mean()
