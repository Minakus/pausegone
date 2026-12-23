# Author: Minakus
"""Two questions, answered with numbers: is the shape in a still, and is it in the motion?

Scores are AUC values: 0.5 means "no better than guessing", 1.0 means "perfectly visible".
"""
import subprocess

import numpy as np


def box(a, r):
    """Mean over a (2r+1) square, edges repeated."""
    n = 2 * r + 1
    c = np.pad(np.pad(a.astype(float), r, mode="edge").cumsum(0).cumsum(1), ((1, 0), (1, 0)))
    return (c[n:, n:] - c[:-n, n:] - c[n:, :-n] + c[:-n, :-n]) / n ** 2


def auc(score, mask):
    """Chance that a random shape cell scores higher than a random ground cell."""
    order = score.ravel().argsort(kind="stable")
    hit = mask.ravel()[order]
    n1, n0 = hit.sum(), (~hit).sum()
    return float((np.nonzero(hit)[0].sum() - n1 * (n1 - 1) / 2) / (n1 * n0))


def still_clues(gray, r):
    """What an eye could use in one frozen frame: tone, contrast and sharpness."""
    tone = box(gray, r)
    contrast = np.sqrt(np.maximum(box(gray ** 2, r) - tone ** 2, 0))
    edges = np.abs(np.diff(gray, axis=0, prepend=gray[:1])) + np.abs(np.diff(gray, axis=1, prepend=gray[:, :1]))
    return {"tone": tone, "contrast": contrast, "sharpness": box(edges, r)}


def still_auc(frames, mask, r):
    """Worst clue. Averaged over frames so that one lucky pattern does not decide."""
    runs = [{k: auc(v, mask) for k, v in still_clues(f, r).items()} for f in frames]
    means = {k: np.mean([run[k] for run in runs]) for k in runs[0]}
    return 0.5 + max(abs(v - 0.5) for v in means.values())


def motion_map(frames, axis=0, sign=-1, r=2):
    """Positive where the picture follows the shape's direction, negative where it follows the ground's."""
    total = 0
    for a, b in zip(frames, frames[1:]):
        total = total + np.abs(b - np.roll(a, -sign, axis)) - np.abs(b - np.roll(a, sign, axis))
    return box(total, r)


def decode(path, width, height, every=1, count=None, flags="area"):
    """Gray frames of a video at the given size, taking one frame out of `every`."""
    vf = f"select=not(mod(n-{every // 2}\\,{every})),scale={width}:{height}:flags={flags},format=gray"
    cmd = ["ffmpeg", "-v", "error", "-i", str(path), "-vf", vf, "-fps_mode", "passthrough"]
    cmd += ["-frames:v", str(count)] if count else []
    raw = subprocess.run([*cmd, "-f", "rawvideo", "-"], check=True, capture_output=True).stdout
    return np.frombuffer(raw, np.uint8).reshape(-1, height, width).astype(float)
