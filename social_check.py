#!/usr/bin/env python3
# Author: Minakus
"""Re-encode a Pausegone video the way a social network might, then measure what survives."""
import argparse
import subprocess
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np

from mask import text_mask
from measure import auc, decode, motion_map, still_auc
from pausegone import GRAINS, PRESETS, SIZES, render

# (short side in px, video bit rate in kbit/s): our own guesses, not published platform settings
LEVELS = {"720p mild": (720, 2000), "720p harsh": (720, 800), "480p harsh": (480, 400), "360p harsh": (360, 250)}
READABLE, HIDDEN = 0.90, 0.60  # motion at least, still at most; above that a frozen frame shows a dirtier patch


def recompress(src, dst, size, short, kbps):
    scale = short / min(size)
    w, h = (int(round(v * scale / 2)) * 2 for v in size)
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(src), "-vf", f"scale={w}:{h}", "-c:v", "libx264",
                    "-preset", "veryfast", "-b:v", f"{kbps}k", "-maxrate", f"{kbps}k", "-bufsize", f"{2 * kbps}k",
                    str(dst)], check=True)
    return w, h


def score(path, mask, w, h, hold):
    """(motion AUC from a quarter second or so, still AUC over the clip)."""
    rows, cols = mask.shape
    moving = decode(path, cols, rows, hold)
    windows = [moving[i:i + 5] for i in range(5, len(moving) - 5, 10)]
    motion = np.mean([auc(motion_map(win), mask) for win in windows])
    big = mask[np.arange(h) * rows // h][:, np.arange(w) * cols // w]
    stills = decode(path, w, h, hold * 6)
    return float(motion), float(still_auc(stills, big, max(1, round(2 * w / cols))))


def check(text, ratio, grain, hold, seconds=8, seed=1):
    """Rows of (level, motion, still, megabytes) for the original and each re-encode."""
    size = SIZES[ratio]
    mask = text_mask(text, size[0] // grain, size[1] // grain)
    with tempfile.TemporaryDirectory() as folder:
        src = Path(folder) / "source.mp4"
        render(mask, str(src), size, hold, PRESETS["social"]["crf"], seconds=seconds, seed=seed)
        rows = [("original", *score(src, mask, *size, hold), src.stat().st_size / 1e6)]
        for name, (short, kbps) in LEVELS.items():
            dst = Path(folder) / f"{short}_{kbps}.mp4"
            w, h = recompress(src, dst, size, short, kbps)
            rows.append((name, *score(dst, mask, w, h, hold), dst.stat().st_size / 1e6))
    return rows


def verdict(motion, still):
    if motion < READABLE:
        return "text lost"
    return "clean" if still <= HIDDEN else "smudge in stills"


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("text", nargs="?", default="HELLO")
    p.add_argument("--ratio", choices=SIZES, default="9:16")
    p.add_argument("--grain", type=int, nargs="+", default=[6, 8, 12, 20], choices=GRAINS)
    p.add_argument("--hold", type=int, default=PRESETS["social"]["hold"])
    a = p.parse_args()
    print("| grain | encode | motion | still | MB | verdict |\n|---|---|---|---|---|---|")
    with ThreadPoolExecutor(4) as pool:
        for grain, rows in zip(a.grain, pool.map(lambda g: check(a.text, a.ratio, g, a.hold), a.grain)):
            for name, motion, still, mb in rows:
                print(f"| {grain} px | {name} | {motion:.2f} | {still:.2f} | {mb:.1f} | {verdict(motion, still)} |")


if __name__ == "__main__":
    main()
