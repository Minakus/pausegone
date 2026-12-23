# Author: Minakus
"""Rebuild docs/demo.gif and docs/motion.png: python docs/make_demo.py"""
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE.parent))
from mask import load_font, text_mask  # noqa: E402
from measure import motion_map  # noqa: E402
from pausegone import frame, make_noise  # noqa: E402

COLS, ROWS, GRAIN, BAR = 120, 64, 5, 44
DARK, LIGHT = (27, 42, 65), (244, 211, 94)
PLAY, HOLD = 100, 2500  # milliseconds per frame


def picture(cells, caption, icon):
    """Static on top, a player bar below. Two flat colors, so GIF keeps every grain exact."""
    pixels = np.zeros((ROWS * GRAIN + BAR, COLS * GRAIN), np.uint8)
    pixels[:ROWS * GRAIN] = np.kron(cells, np.ones((GRAIN, GRAIN), np.uint8))
    img = Image.fromarray(pixels)
    img.putpalette([*DARK, *LIGHT])
    draw = ImageDraw.Draw(img)
    draw.fontmode = "1"
    top = ROWS * GRAIN
    if icon == "play":
        draw.polygon([(16, top + 12), (16, top + 32), (33, top + 22)], fill=1)
    else:
        draw.rectangle((16, top + 12, 21, top + 32), fill=1)
        draw.rectangle((27, top + 12, 32, top + 32), fill=1)
    draw.text((48, top + BAR // 2), caption, fill=1, font=load_font(20), anchor="lm")
    return img


def main():
    mask = text_mask("HELLO", COLS, ROWS)
    noise = make_noise(ROWS, COLS, np.random.default_rng(4))
    cells = [frame(noise, mask, t) for t in range(ROWS)]
    images = [picture(c, "Playing", "play") for c in cells]
    images.append(picture(cells[-1], "Paused. Same video, nothing to read.", "pause"))
    images[0].save(HERE / "demo.gif", save_all=True, append_images=images[1:], loop=0,
                   duration=[PLAY] * ROWS + [HOLD], optimize=False, disposal=1)

    found = motion_map([c.astype(float) for c in cells[:4]], r=1)
    found = (np.clip(found / found.max(), 0, 1) * 255).astype(np.uint8)
    panels = [np.kron(p, np.ones((5, 5), np.uint8)) for p in (cells[0].astype(np.uint8) * 255, found)]
    gap = np.full((panels[0].shape[0], 12), 128, np.uint8)
    Image.fromarray(np.hstack([panels[0], gap, panels[1]])).save(HERE / "motion.png", optimize=True)


if __name__ == "__main__":
    main()
