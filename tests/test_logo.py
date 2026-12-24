# Author: Minakus
"""Logos with several colors, soft edges, uneven light, 16-bit files and extreme shapes."""
import numpy as np
import pytest
from PIL import Image, ImageDraw, ImageFilter

from mask import image_mask

NAVY, WHITE = (27, 42, 65), (255, 255, 255)
PAIRS = {"navy orange": (WHITE, NAVY, (255, 140, 0)), "navy yellow": (WHITE, NAVY, (244, 211, 94)),
         "black sky": (WHITE, (0, 0, 0), (120, 190, 255)), "white red on dark": ((20, 20, 20), WHITE, (200, 30, 30)),
         "navy cream": (WHITE, NAVY, (255, 250, 220)), "navy pale gray": (WHITE, NAVY, (230, 230, 230)),
         "same brightness": ((0, 130, 0), (255, 0, 0), (255, 0, 0)), "dark on dark": ((20, 20, 20), WHITE, (60, 60, 90))}


def draw(ground, left, right, box=(660, 150, 1080, 450), mode="RGB"):
    """A disc and a box with a hole in it, drawn large and then shrunk to get soft edges."""
    img = Image.new(mode, (2400, 1200), ground)
    pen = ImageDraw.Draw(img)
    pen.ellipse((240, 300, 840, 900), fill=left)
    pen.rectangle([2 * v for v in box], fill=right)
    pen.rectangle((1600, 500, 1900, 700), fill=ground)
    return img.resize((1200, 600), Image.LANCZOS)


def cells(img, path, **options):
    img.save(path, **options)
    return image_mask(path, 90, 160)


@pytest.mark.parametrize("ext", ["png", "jpg"])
@pytest.mark.parametrize("ground,left,right", PAIRS.values(), ids=PAIRS)
def test_every_color_becomes_shape(tmp_path, capsys, ground, left, right, ext):
    whole = cells(draw(WHITE, "black", "black"), tmp_path / "whole.png")
    found = cells(draw(ground, left, right), tmp_path / f"logo.{ext}")
    assert (found != whole).sum() < 0.04 * whole.sum()
    assert not capsys.readouterr().err


def test_colors_that_touch_leave_no_seam(tmp_path):
    whole = cells(draw(WHITE, "black", "black", (300, 150, 1080, 450)), tmp_path / "whole.png")
    found = cells(draw(WHITE, NAVY, (200, 200, 200), (300, 150, 1080, 450)), tmp_path / "logo.png")
    assert (found != whole).sum() < 0.04 * whole.sum()


def test_thin_pale_strokes_are_kept(tmp_path):
    def logo(color):
        img = draw(WHITE, NAVY, WHITE)
        for x in range(660, 1080, 60):
            ImageDraw.Draw(img).rectangle((x, 200, x + 20, 400), fill=color)
        return img
    whole = cells(logo(NAVY), tmp_path / "whole.png")
    assert (cells(logo((205, 205, 205)), tmp_path / "logo.png") != whole).sum() < 0.04 * whole.sum()


def test_a_translucent_color_counts(tmp_path):
    whole = cells(draw(WHITE, "black", "black"), tmp_path / "whole.png")
    found = cells(draw((0, 0, 0, 0), (*NAVY, 255), (255, 140, 0, 90), mode="RGBA"), tmp_path / "logo.png")
    assert (found != whole).sum() < 0.04 * whole.sum()


def test_a_soft_shadow_stays_out(tmp_path):
    ink = draw("black", "white", "white").convert("L")
    shadow = Image.new("L", ink.size)
    shadow.paste(ink.point(lambda v: v * 2 // 5), (14, 14))
    img = Image.new("RGB", ink.size, "white")
    img.paste("black", mask=shadow.filter(ImageFilter.GaussianBlur(14)))
    img.paste(NAVY, mask=ink)
    whole = cells(draw(WHITE, "black", "black"), tmp_path / "whole.png")
    assert (cells(img, tmp_path / "logo.png") != whole).sum() < 0.04 * whole.sum()


def test_uneven_light_on_paper_is_not_shape(tmp_path, capsys):
    y, x = np.mgrid[-1:1:600j, -1:1:1200j]
    light = 0.95 - 0.12 * (x ** 2 + y ** 2)
    img = Image.fromarray((np.asarray(draw(WHITE, NAVY, (255, 140, 0))) * light[..., None]).astype(np.uint8))
    whole = cells(draw(WHITE, "black", "black"), tmp_path / "whole.png")
    assert (cells(img, tmp_path / "photo.png") != whole).sum() < 0.08 * whole.sum()
    assert "left out" in capsys.readouterr().err


def test_a_color_that_can_not_be_told_from_the_background_is_reported(tmp_path, capsys):
    found = cells(draw(WHITE, NAVY, (245, 245, 245)), tmp_path / "logo.png")
    assert found[:, :40].any() and not found[:, 50:].any()
    assert "left out" in capsys.readouterr().err


@pytest.mark.parametrize("dtype", ["<u2", ">u2", "<i4"])
def test_16_bit_gray_works_like_8_bit(tmp_path, dtype):
    gray = np.asarray(draw(WHITE, NAVY, (120, 120, 120)).convert("L"))
    want = cells(Image.fromarray(gray), tmp_path / "eight.png")
    deep = Image.fromarray(gray.astype(dtype) * 257)
    assert (cells(deep, tmp_path / "deep.tif") == want).all()
    if dtype == "<u2":
        assert (cells(deep, tmp_path / "deep.png") == want).all()


@pytest.mark.parametrize("size", [(12000, 40), (3000, 1), (40, 12000), (1, 3000)])
def test_a_shape_too_flat_for_the_frame_is_explained(tmp_path, size):
    with pytest.raises(ValueError, match="long and thin"):
        cells(Image.new("RGB", size, "white"), tmp_path / "banner.png")
