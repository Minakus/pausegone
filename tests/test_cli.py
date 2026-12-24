# Author: Minakus
"""Masks, bad input, and real files through ffmpeg."""
import shutil

import numpy as np
import pytest
from PIL import Image, ImageDraw, ImageOps, features

from mask import image_mask, text_mask
from pausegone import main
from shape import thin_share
from social_check import HIDDEN, READABLE, check, combine, verdict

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


@pytest.mark.parametrize("orientation", range(1, 9))
def test_photo_orientation_is_applied(tmp_path, orientation):
    img = Image.new("RGB", (400, 200), "white")
    ImageDraw.Draw(img).polygon([(40, 20), (360, 180), (40, 180)], fill="black")
    exif = Image.Exif()
    exif[0x0112] = orientation
    img.save(tmp_path / "tagged.png", exif=exif)
    with Image.open(tmp_path / "tagged.png") as tagged:
        turned = ImageOps.exif_transpose(tagged)
    turned.info.clear()
    turned.save(tmp_path / "turned.png")
    assert (image_mask(tmp_path / "tagged.png", 90, 90) == image_mask(tmp_path / "turned.png", 90, 90)).all()


SHAPED = {"arabic": "\u0645\u0631\u062d\u0628\u0627", "hebrew": "\u05e9\u05dc\u05d5\u05dd",
          "persian": "OK \u06af\u0644", "syriac": "\u072b\u0720\u0721", "nko": "\u07d2\u07de\u07cf",
          "hindi": "\u0939\u093f\u0928\u094d\u0926\u0940", "thai": "\u0e17\u0e35\u0e48",
          "mongolian": "\u182e\u1823\u1829", "arabic digits": "\u0661\u0662"}


@pytest.mark.parametrize("text", SHAPED.values(), ids=SHAPED)
def test_scripts_that_need_shaping_are_refused_without_raqm(monkeypatch, text):
    monkeypatch.setattr(features, "check", lambda name: False)
    with pytest.raises(ValueError, match="index.html"):
        text_mask(text, 90, 90)


@pytest.mark.parametrize("text", ["\u015e\u011e\u0130 \u00e7ay", "\u041f\u0440\u0438\u0432\u0435\u0442", "\u0393\u03b5\u03b9\u03ac"])
def test_simple_scripts_need_no_raqm(monkeypatch, text):
    monkeypatch.setattr(features, "check", lambda name: False)
    assert text_mask(text, 90, 90, None).any()


def test_split_accents_are_joined_first(monkeypatch):
    monkeypatch.setattr(features, "check", lambda name: False)
    assert (text_mask("E\u0301", 90, 90) == text_mask("\u00c9", 90, 90)).all()


def test_verdict_needs_every_still_to_be_clean():
    assert verdict(1, 0.55, 0.60) == "clean"
    assert verdict(1, 0.55, 0.65) == "some stills above limit"
    assert verdict(1, 0.65, 0.70) == "smudge in stills"
    assert verdict(0.5, 0.5, 0.5) == "text lost"


def test_several_seeds_keep_the_worst_still():
    runs = [[("a", 1, 0.5, 0.55, 2)], [("a", 0.8, 0.6, 0.75, 4)]]
    assert list(combine(runs)) == [("a", 0.9, 0.55, 0.75, 3)]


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
    rows = {row[0]: row[1:4] for row in check("HELLO", "1:1", 12, 3)}
    for level in ("original", "720p mild", "720p harsh"):
        motion, still, worst = rows[level]
        assert motion >= READABLE and still <= HIDDEN and still <= worst < 0.75, level
    assert all(motion >= READABLE for motion, _, _ in rows.values())
    assert np.isfinite(list(rows.values())).all()
