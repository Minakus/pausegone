#!/usr/bin/env python3
# Author: Minakus
"""Make a video whose text is visible only while it plays."""
import argparse
import re
import shutil
import subprocess
import sys

import numpy as np
from PIL import Image

from mask import image_mask, text_mask
from shape import thin_share

FPS = 30
# every size below is a whole number of these, so the edge never cuts a grain
GRAINS = (4, 5, 6, 8, 10, 12, 15, 20, 24, 30)
SIZES = {"9:16": (1080, 1920), "1:1": (1080, 1080), "16:9": (1920, 1080)}
# hold = video frames per one-grain step, crf = x264 quality
PRESETS = {
    "social": {"grain": 12, "hold": 3, "crf": 20},
    "fine": {"grain": 6, "hold": 2, "crf": 20},
}
DIRECTIONS = {"up": (0, -1), "down": (0, 1), "left": (1, -1), "right": (1, 1)}


def make_noise(rows, cols, rng):
    """Two independent coin-flip fields: one for the shape, one for the ground.

    Each is exactly one frame long on the moving axis, so it wraps without a seam and
    no pattern repeats inside a frame (a repeat would give the shape away in a still).
    """
    return rng.integers(0, 2, (2, rows, cols), dtype=np.uint8).astype(bool)


def frame(noise, mask, step, axis=0, sign=-1):
    """The shape slides one way, the ground slides the other way. Nothing else differs."""
    shape = np.roll(noise[0], sign * step, axis)
    ground = np.roll(noise[1], -sign * step, axis)
    return np.where(mask, shape, ground)


def parse_color(text):
    if not re.fullmatch(r"#?[0-9a-fA-F]{6}", text):
        raise argparse.ArgumentTypeError(f"{text!r} is not a color like #1b2a41")
    return tuple(bytes.fromhex(text.lstrip("#")))


def contrast(a, b):
    """WCAG contrast ratio of two colors, as in web/core.js."""
    v = np.array([a, b]) / 255
    low, high = sorted(np.where(v <= 0.04045, v / 12.92, ((v + 0.055) / 1.055) ** 2.4) @ [0.2126, 0.7152, 0.0722])
    return (high + 0.05) / (low + 0.05)


def need_ffmpeg():
    if not shutil.which("ffmpeg"):
        raise ValueError("ffmpeg was not found on PATH")


def encode(frames, cols, rows, size, hold, crf, out):
    """Pipe one pixel per grain; ffmpeg enlarges it with hard edges."""
    need_ffmpeg()
    grow = (f"scale={size[0]}:{size[1]}:flags=neighbor:out_color_matrix=bt709,"
            f"fps={FPS},format=yuv420p")
    codec = (["-c:v", "libvpx-vp9", "-b:v", "0", "-crf", str(crf + 10), "-row-mt", "1"]
             if out.lower().endswith(".webm") else
             ["-c:v", "libx264", "-preset", "medium", "-crf", str(crf), "-movflags", "+faststart"])
    cmd = ["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{cols}x{rows}",
           "-r", f"{FPS}/{hold}", "-i", "-", "-vf", grow, *codec, "-colorspace", "bt709",
           "-color_primaries", "bt709", "-color_trc", "bt709", out]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stderr=subprocess.PIPE)
    try:
        for f in frames:
            proc.stdin.write(f.tobytes())
    except (BrokenPipeError, OSError):
        pass  # ffmpeg stopped early; its own message is reported below
    error = proc.communicate()[1].decode(errors="replace").strip()
    if proc.returncode:
        raise ValueError(f"ffmpeg failed: {error}")


def render(mask, out, size, hold, crf, direction="up", colors=((27, 42, 65), (244, 211, 94)),
           seconds=None, seed=None):
    axis, sign = DIRECTIONS[direction]
    rows, cols = mask.shape
    noise = make_noise(rows, cols, np.random.default_rng(seed))
    loop = mask.shape[axis]
    steps = loop if seconds is None else max(2, round(seconds * FPS / hold))
    palette = np.array(colors, np.uint8)
    frames = (palette[frame(noise, mask, t % loop, axis, sign).astype(int)] for t in range(steps))
    encode(frames, cols, rows, size, hold, crf, out)
    return steps * hold / FPS


def parse_args(argv):
    p = argparse.ArgumentParser(description=__doc__)
    what = p.add_mutually_exclusive_group(required=True)
    what.add_argument("text", nargs="?", help="text to hide in the motion")
    what.add_argument("--image", help="logo: transparent PNG, or a shape on a plain background")
    p.add_argument("-o", "--out", default="pausegone.mp4", help=".mp4 or .webm (default: %(default)s)")
    p.add_argument("--ratio", choices=SIZES, default="9:16")
    p.add_argument("--preset", choices=PRESETS, default="social")
    p.add_argument("--grain", type=int, choices=GRAINS, help="grain size in pixels")
    p.add_argument("--hold", type=int, help="frames between steps; higher is slower and calmer")
    p.add_argument("--direction", choices=DIRECTIONS, default="up")
    p.add_argument("--colors", nargs=2, type=parse_color, metavar=("DARK", "LIGHT"),
                   default=[(27, 42, 65), (244, 211, 94)])
    p.add_argument("--seconds", type=float, help="default: one seamless loop")
    p.add_argument("--font", help="path to a .ttf/.otf file")
    p.add_argument("--seed", type=int)
    a = p.parse_args(argv)
    preset = PRESETS[a.preset]
    a.grain = a.grain or preset["grain"]
    a.hold = preset["hold"] if a.hold is None else a.hold  # 0 is a mistake to report, not a missing value
    if not 1 <= a.hold <= 15 or not (a.seconds is None or 0 < a.seconds <= 600):
        p.error("use --hold 1..15, --seconds up to 600")
    if not a.out.lower().endswith((".mp4", ".webm")):
        p.error("--out must end in .mp4 or .webm")
    return a


def main(argv=None):
    a = parse_args(argv)
    size = SIZES[a.ratio]
    cols, rows = size[0] // a.grain, size[1] // a.grain
    try:
        mask = text_mask(a.text, cols, rows, a.font) if a.image is None else image_mask(a.image, cols, rows)
        if thin_share(mask) > 0.9:  # above this, letters were unreadable in our motion maps
            print("warning: the strokes are thin for this grain; use fewer words or a smaller --grain", file=sys.stderr)
        if contrast(*a.colors) < 3:
            print("warning: the two colors are too close; the text will be hard to see even in motion", file=sys.stderr)
        length = render(mask, a.out, size, a.hold, PRESETS[a.preset]["crf"], a.direction,
                        a.colors, a.seconds, a.seed)
    except (OSError, ValueError, Image.DecompressionBombError) as error:
        sys.exit(f"pausegone: {error}")
    print(f"{a.out}: {length:.1f} s, {size[0]}x{size[1]}, grain {a.grain} px")


if __name__ == "__main__":
    sys.stdout.reconfigure(errors="backslashreplace")  # the terminal may lack characters of the file name
    main()
