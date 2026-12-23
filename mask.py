# Author: Minakus
"""Turn text or a logo into a boolean mask with one cell per noise grain."""
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageOps

FONTS = ("arialbd.ttf", "Arial Bold.ttf", "DejaVuSans-Bold.ttf", "LiberationSans-Bold.ttf")
FILL_W, FILL_H = 0.88, 0.80  # share of the frame the shape may occupy


def load_font(size, path=None):
    if path:
        return ImageFont.truetype(path, size)
    for name in FONTS:
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            continue
    return ImageFont.load_default(size)


def check_glyphs(text, font):
    """A missing glyph would silently become a box, so refuse it instead."""
    def draw(ch):
        m = font.getmask(ch)
        return m.size, bytes(m)
    missing = draw("\U0010fffe")
    bad = sorted({c for c in text if not c.isspace() and draw(c) == missing})
    if bad:
        raise ValueError(f"the font has no glyph for {' '.join(bad)}; pass another one with --font")


def wrap(text, font, width):
    """Greedy word wrap. Returns None when a single word is wider than the frame."""
    lines = []
    for paragraph in text.splitlines():
        line = ""
        for word in paragraph.split():
            if font.getlength(word) > width:
                return None
            joined = f"{line} {word}".strip()
            if line and font.getlength(joined) > width:
                lines.append(line)
                joined = word
            line = joined
        lines.append(line)
    return "\n".join(lines)


def text_mask(text, cols, rows, font_path=None):
    """Largest text that fits, drawn straight onto the grain grid."""
    text = text.strip()
    if not text:
        raise ValueError("nothing to draw: the text is empty")
    check_glyphs(text, load_font(40, font_path))
    img = Image.new("L", (cols, rows))
    draw = ImageDraw.Draw(img)
    best, low, high = None, 4, rows
    while low <= high:
        size = (low + high) // 2
        font = load_font(size, font_path)
        lines = wrap(text, font, cols * FILL_W)
        box = lines and draw.multiline_textbbox((0, 0), lines, font=font, align="center", spacing=size * 0.15)
        if box and box[2] - box[0] <= cols * FILL_W and box[3] - box[1] <= rows * FILL_H:
            best, low = (font, lines, box, size), size + 1
        else:
            high = size - 1
    if not best:
        raise ValueError("the text is too long for this frame: shorten it or use a smaller grain")
    font, lines, box, size = best
    at = ((cols - box[0] - box[2]) / 2, (rows - box[1] - box[3]) / 2)
    draw.multiline_text(at, lines, fill=255, font=font, align="center", spacing=size * 0.15)
    return np.asarray(img) > 127


def image_mask(path, cols, rows):
    """Transparent images use their alpha; flat ones use whatever differs from the corner."""
    with Image.open(path) as src:
        img = src.convert("RGBA")
    img = ImageOps.contain(img, (int(cols * FILL_W), int(rows * FILL_H)))
    rgba = np.asarray(img).astype(float)
    if rgba[..., 3].min() < 128:
        shape = rgba[..., 3] > 127
    else:
        luma = rgba[..., :3] @ [0.299, 0.587, 0.114]
        shape = abs(luma - luma[0, 0]) > max(np.ptp(luma) / 2, 8)
    mask = np.zeros((rows, cols), bool)
    top, left = (rows - shape.shape[0]) // 2, (cols - shape.shape[1]) // 2
    mask[top:top + shape.shape[0], left:left + shape.shape[1]] = shape
    if not mask.any():
        raise ValueError("no shape found: use a logo with transparency or a plain background")
    return mask


def thin_share(mask):
    """Share of the shape that is lost when one grain is shaved off every edge."""
    p = np.pad(mask, 1)
    core = p[1:-1, 1:-1] & p[:-2, 1:-1] & p[2:, 1:-1] & p[1:-1, :-2] & p[1:-1, 2:]
    return 1 - core.sum() / mask.sum()
