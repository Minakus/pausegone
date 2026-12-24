# Author: Minakus
"""Turn text or a logo into a boolean mask with one cell per noise grain."""
import re
import sys
import unicodedata

import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageOps, features

from shape import split_logo

FONTS = ("arialbd.ttf", "Arial Bold.ttf", "DejaVuSans-Bold.ttf", "LiberationSans-Bold.ttf")
FILL_W, FILL_H = 0.88, 0.80  # share of the frame the shape may occupy


def load_font(size, path=None):
    if path is not None:
        return ImageFont.truetype(path, size)
    for name in FONTS:
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            continue
    return ImageFont.load_default(size)


def simple_text(text):
    """Without Raqm, Pillow draws one character after another. Refuse text for which that is wrong."""
    if features.check("raqm"):
        return text
    text = re.sub("[\u00ad\u200b\u200e\u202a\u202c\u2060\u2066\u2069\ufe0e\ufe0f\ufeff]", "", text)  # invisible, harmless

    def needs_shaping(c):
        return (unicodedata.bidirectional(c) in ("R", "AL", "AN") or unicodedata.category(c) in ("Mn", "Mc", "Me", "Cf")
                or unicodedata.name(c, "").startswith(("MONGOLIAN", "PHAGS-PA", "HANGUL CHOSEONG", "HANGUL JUNGSEONG",
                                                       "HANGUL JONGSEONG", "EMOJI MODIFIER", "REGIONAL INDICATOR")))
    if any(map(needs_shaping, text)):
        raise ValueError("this Pillow has no Raqm, so it cannot join or order these characters; "
                         "open index.html instead, the browser draws them correctly")
    return text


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
    text = simple_text(unicodedata.normalize("NFC", text)).strip()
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
    mask = np.asarray(img) > 127
    if not mask.any():
        raise ValueError("nothing to draw: the text has no visible characters")
    return mask


def upright(src):
    """Turn a photo the way its EXIF tag says. Pillow raises SyntaxError for damaged data."""
    try:
        src.load()
    except SyntaxError as error:
        raise ValueError(f"the image is damaged: {error}") from error
    try:
        return ImageOps.exif_transpose(src)
    except SyntaxError:
        return src  # an unreadable tag; browsers ignore it as well


def image_mask(path, cols, rows):
    """Transparent images use their alpha; flat ones use whatever differs from the corner."""
    with Image.open(path) as src:
        img = upright(src)
        if img.mode.startswith("I"):  # 16-bit gray, which convert() would clip to white
            deep = np.asarray(img)
            img = Image.fromarray((deep // (257 if deep.max() > 255 else 1)).clip(0, 255).astype(np.uint8))
        img = img.convert("RGBA")
    fit = min(int(cols * FILL_W) / img.width, int(rows * FILL_H) / img.height)
    size = round(img.width * fit), round(img.height * fit)
    if 0 in size:
        raise ValueError("the picture is too long and thin for this frame: crop it closer to the shape")
    rgba = np.asarray(img.resize(size, Image.HAMMING)).astype(int)  # the default filter draws faint halos
    clear = rgba[..., 3].min() < 128
    shape, left_out = split_logo(rgba[..., 3] if clear else abs(rgba - rgba[0, 0])[..., :3].max(-1))
    mask = np.zeros((rows, cols), bool)
    top, left = (rows - shape.shape[0]) // 2, (cols - shape.shape[1]) // 2
    mask[top:top + shape.shape[0], left:left + shape.shape[1]] = shape
    if not mask.any():
        raise ValueError("no shape found: use a logo with transparency or a plain background")
    if left_out.sum() > 0.05 * shape.sum():
        print("warning: parts of the picture are close to its background and were left out; "
              "if the logo is not whole, use stronger colors or a plain background", file=sys.stderr)
    return mask
