# Author: Minakus
"""Masks, bad input, and real files through ffmpeg."""
import shutil

import numpy as np
import pytest
from PIL import Image

from mask import image_mask, text_mask, thin_share
from pausegone import main
from social_check import HIDDEN, READABLE, check

needs_ffmpeg = pytest.mark.skipif(not shutil.which("ffmpeg"), reason="ffmpeg is not installed")


def logo(path, ground, ink, mode="RGB", size=(400, 200)):
    img = Image.new(mode, size, ground)
    w, h = size
    img.paste(ink, (w // 4, h // 4, 3 * w // 4, 3 * h // 4))
    img.save(path)
    return path


@pytest.mark.parametrize("mode,ground,ink", [
    ("RGB", "white", "black"), ("RGB", "black", "white"), ("RGBA", (0, 0, 0, 0), (0, 0, 0, 255))])
def test_logo_polarity_is_found(tmp_path, mode, ground, ink):
    mask = image_mask(logo(tmp_path / "l.png", ground, ink, mode), 90, 90)
    assert mask[45, 45] and not mask[45, 8] and not mask[0, 0]


def test_small_and_huge_logos_fill_the_same_area(tmp_path):
    areas = [image_mask(logo(tmp_path / f"{w}.png", "white", "black", size=(w, w)), 90, 90).any(axis=0).sum()
             for w in (24, 4000)]
    assert min(areas) > 30 and abs(areas[0] - areas[1]) <= 3


def test_fewer_words_make_thicker_strokes():
    assert thin_share(text_mask("GO", 90, 90)) < 0.5 < 0.9 < thin_share(text_mask("SCREENSHOTTABLE", 90, 90))


@pytest.mark.parametrize("argv,message", [
    (["  "], "empty"), (["A" * 200], "too long"), (["\u4f60\u597d"], "no glyph"),
    (["--image", "missing.png"], "missing.png"), (["HI", "--font", "missing.ttf"], "cannot open")])
def test_bad_input_is_explained(argv, message, tmp_path):
    with pytest.raises(SystemExit, match=message):
        main([*argv, "-o", str(tmp_path / "x.mp4")])


def test_broken_and_blank_images(tmp_path):
    (tmp_path / "broken.png").write_text("not an image")
    Image.new("RGB", (50, 50), "red").save(tmp_path / "blank.png")
    for name, message in (("broken.png", "cannot identify"), ("blank.png", "no shape")):
        with pytest.raises(SystemExit, match=message):
            main(["--image", str(tmp_path / name)])


def test_output_can_not_overwrite_the_logo(tmp_path):
    path = logo(tmp_path / "l.png", "white", "black")
    before = path.read_bytes()
    with pytest.raises(SystemExit):
        main(["--image", str(path), "-o", str(path)])
    assert path.read_bytes() == before


@needs_ffmpeg
@pytest.mark.parametrize("name", ["with space \u015f\u0131.mp4", "clip.webm"])
def test_writes_a_video(tmp_path, name, capsys):
    out = tmp_path / name
    main(["HI", "--ratio", "1:1", "--seconds", "1", "-o", str(out)])
    assert out.stat().st_size > 10_000 and "1.0 s, 1080x1080" in capsys.readouterr().out


@needs_ffmpeg
def test_ffmpeg_errors_are_reported(tmp_path):
    with pytest.raises(SystemExit, match="ffmpeg failed"):
        main(["HI", "--seconds", "1", "-o", str(tmp_path / "no folder" / "x.mp4")])


@needs_ffmpeg
def test_social_preset_survives_720p():
    rows = {name: (motion, still) for name, motion, still, _ in check("HELLO", "1:1", 12, 3)}
    for level in ("original", "720p mild", "720p harsh"):
        motion, still = rows[level]
        assert motion >= READABLE and still <= HIDDEN, level
    assert all(motion >= READABLE for motion, _ in rows.values())
    assert np.isfinite(list(rows.values())).all()
