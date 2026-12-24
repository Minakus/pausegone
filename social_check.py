#!/usr/bin/env python3
# Author: Minakus
"""Re-encode a Pausegone video the way a social network might, then measure what survives."""
import argparse
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np

from mask import text_mask
from measure import auc, decode, motion_map, still_scores
from pausegone import GRAINS, PRESETS, SIZES, need_ffmpeg, render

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
    """(motion, average still, worst still) as AUC."""
    rows, cols = mask.shape
    moving = decode(path, cols, rows, hold)
    windows = [moving[i:i + 5] for i in range(5, len(moving) - 5, 10)]
    motion = np.mean([auc(motion_map(win), mask) for win in windows])
    big = mask[np.arange(h) * rows // h][:, np.arange(w) * cols // w]
    stills = decode(path, w, h, 2 * hold + 1)  # lands on every phase of a step
    return float(motion), *still_scores(stills, big, max(1, round(2 * w / cols)))


def check(text, ratio, grain, hold, seed=1, seconds=8):
    """Rows of (level, motion, still, worst still, megabytes) for the original and each re-encode."""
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


def combine(runs):
    """Merge the same check over several random seeds: average everything, but keep the worst still."""
    for level in zip(*runs):
        motion, still, worst, mb = np.array([row[1:] for row in level]).T
        yield level[0][0], motion.mean(), still.mean(), worst.max(), mb.mean()


def verdict(motion, still, worst):
    motion, still, worst = (round(float(v), 2) for v in (motion, still, worst))  # judge what is printed
    if not motion >= READABLE:
        return "text lost"
    if still > HIDDEN:
        return "smudge in stills"
    return "clean" if worst <= HIDDEN else "some stills above limit"


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("text", nargs="?", default="HELLO")
    p.add_argument("--ratio", choices=SIZES, default="9:16")
    p.add_argument("--grain", type=int, nargs="+", default=[6, 8, 12, 20], choices=GRAINS)
    p.add_argument("--hold", type=int, default=PRESETS["social"]["hold"])
    p.add_argument("--seeds", type=int, default=3, help="how many different noise patterns to try")
    a = p.parse_args(argv)
    if a.seeds < 1 or not 1 <= a.hold <= 15:
        p.error("use --hold 1..15 and at least one seed")
    try:
        need_ffmpeg()
        for g in a.grain:
            text_mask(a.text, SIZES[a.ratio][0] // g, SIZES[a.ratio][1] // g)
        print("| grain | encode | motion | still | worst still | MB | verdict |\n|---|---|---|---|---|---|---|")
        with ThreadPoolExecutor(8) as pool:
            jobs = {g: [pool.submit(check, a.text, a.ratio, g, a.hold, seed) for seed in range(1, a.seeds + 1)]
                    for g in a.grain}
            for grain, runs in jobs.items():
                for name, motion, still, worst, mb in combine([job.result() for job in runs]):
                    print(f"| {grain} px | {name} | {motion:.2f} | {still:.2f} | {worst:.2f} | {mb:.1f} "
                          f"| {verdict(motion, still, worst)} |", flush=True)
    except (OSError, ValueError, subprocess.CalledProcessError) as error:
        sys.exit(f"social_check: {error}")


if __name__ == "__main__":
    main()
