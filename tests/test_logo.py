# Author: Minakus
"""Logos with several colors, soft edges, uneven light, 16-bit files and extreme shapes."""
import numpy as np
import pytest
from PIL import Image, ImageDraw, ImageFilter

from mask import image_mask, load_font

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


def named(ground, left, right, box=None, gap=0):
    """A disc and a word. The word stands on the ground, or it is cut out of a box. gap=0 leaves no margin around it."""
    img = Image.new("RGB", (2400, 1200), ground)
    pen = ImageDraw.Draw(img)
    pen.ellipse((gap, 300, gap + 600, 900), fill=left)
    if box:
        pen.rectangle(box, fill=right)
    pen.text((2400 - gap, 600), "ACME", fill=ground if box else right, font=load_font(480), anchor="rm")
    img = img if gap else img.crop((0, 300, 2400, 900))
    return img.resize((img.width // 2, img.height // 2), Image.LANCZOS)


# How much the second color differs from the background, as a share of the first: 7 % to 95 %.
SECOND = [(255 - round(228 * share),) * 3 for share in (0.07, 0.1, 0.15, 0.25, 0.4, 0.45, 0.5, 0.55, 0.6, 0.7, 0.8, 0.95)]
LAYOUTS = {"word": dict(gap=100), "cut out of a box": dict(gap=140, box=(900, 300, 2320, 900)),
           "box that touches": dict(gap=140, box=(600, 300, 2320, 900)), "no margin": {}}


@pytest.mark.parametrize("grid", [(90, 160), (180, 320)], ids=["social", "fine"])
@pytest.mark.parametrize("layout", LAYOUTS.values(), ids=LAYOUTS)
def test_the_strength_of_a_second_color_does_not_matter(tmp_path, capsys, layout, grid):
    def found(color):
        named(WHITE, NAVY, color, **layout).save(tmp_path / "logo.png")
        return image_mask(tmp_path / "logo.png", *grid)
    whole = found(NAVY)
    second = whole & (np.arange(grid[0]) > grid[0] * 0.42)
    lost = {color[0]: round((second & ~found(color)).sum() / second.sum(), 2) for color in SECOND}
    assert max(lost.values()) < 0.08, lost  # a cell that an edge cuts in half may round either way
    assert not capsys.readouterr().err


@pytest.mark.parametrize("ground,left,right", [(WHITE, "black", (115, 115, 115)), (WHITE, "black", (128, 128, 128)),
                                               (WHITE, "black", (120, 190, 255)), ((20, 20, 20), WHITE, (130, 130, 130)),
                                               ((128, 128, 128), WHITE, (190, 190, 190))])
def test_a_weaker_wordmark_is_whole_in_a_jpeg(tmp_path, ground, left, right):
    whole = cells(named(ground, left, left, gap=100), tmp_path / "whole.png")
    found = cells(named(ground, left, right, gap=100), tmp_path / "logo.jpg")
    assert (found != whole).sum() < 0.04 * whole.sum()


def test_colors_that_touch_leave_no_seam(tmp_path):
    whole = cells(draw(WHITE, "black", "black", (300, 150, 1080, 450)), tmp_path / "whole.png")
    found = cells(draw(WHITE, NAVY, (200, 200, 200), (300, 150, 1080, 450)), tmp_path / "logo.png")
    assert (found != whole).sum() < 0.04 * whole.sum()


def test_a_gradient_that_fades_is_kept(tmp_path):
    ink = 255 - np.asarray(draw(WHITE, "black", "black").convert("L")).astype(float)
    fade = Image.fromarray((255 - ink * np.interp(np.arange(1200), [120, 1080], [1, 0.2])).astype(np.uint8))
    whole = cells(draw(WHITE, "black", "black"), tmp_path / "whole.png")
    assert (cells(fade, tmp_path / "logo.png") != whole).sum() < 0.04 * whole.sum()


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


@pytest.mark.parametrize("grid", [(90, 160), (180, 320), (270, 480)], ids=["social", "fine", "4 px"])
def test_a_soft_shadow_stays_out(tmp_path, grid):
    ink = draw("black", "white", "white").convert("L")
    shadow = Image.new("L", ink.size)
    shadow.paste(ink.point(lambda v: v * 2 // 5), (14, 14))
    img = Image.new("RGB", ink.size, "white")
    img.paste("black", mask=shadow.filter(ImageFilter.GaussianBlur(14)))
    img.paste(NAVY, mask=ink)
    img.save(tmp_path / "logo.png")
    draw(WHITE, "black", "black").save(tmp_path / "whole.png")
    whole, found = (image_mask(tmp_path / f"{name}.png", *grid) for name in ("whole", "logo"))
    assert (found != whole).sum() < 0.04 * whole.sum()


def test_uneven_light_on_paper_is_not_shape(tmp_path, capsys):
    y, x = np.mgrid[-1:1:600j, -1:1:1200j]
    light = 0.95 - 0.12 * (x ** 2 + y ** 2)
    img = Image.fromarray((np.asarray(draw(WHITE, NAVY, (255, 140, 0))) * light[..., None]).astype(np.uint8))
    whole = cells(draw(WHITE, "black", "black"), tmp_path / "whole.png")
    assert (cells(img, tmp_path / "photo.png") != whole).sum() < 0.08 * whole.sum()
    assert "left out" in capsys.readouterr().err


@pytest.mark.parametrize("grid", [(90, 160), (180, 320)], ids=["social", "fine"])
def test_specks_in_a_small_scan_are_not_shape(tmp_path, grid):
    def scan(right, noise):
        clean = np.asarray(draw(WHITE, NAVY, right).resize((360, 180), Image.LANCZOS)) * 0.92
        speck = np.random.default_rng(3).normal(0, noise, clean.shape)
        Image.fromarray((clean + speck).clip(0, 255).astype(np.uint8)).save(tmp_path / "scan.png")
        return image_mask(tmp_path / "scan.png", *grid)
    whole = scan(NAVY, 0)
    assert (scan((128, 128, 128), 8) != whole).sum() < 0.04 * whole.sum()


def test_a_pale_tile_that_fills_the_picture_leaves_its_symbol(tmp_path, capsys):
    tile = Image.new("RGB", (600, 600), "white")
    ImageDraw.Draw(tile).rounded_rectangle((0, 0, 599, 599), 120, fill=(215, 215, 215))
    ImageDraw.Draw(tile).ellipse((180, 180, 420, 420), fill=NAVY)
    found = cells(tile, tmp_path / "tile.png")
    assert found[80, 45] and found.sum() < 1000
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
