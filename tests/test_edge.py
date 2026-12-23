# Author: Minakus
"""Odd text, damaged pictures and social_check arguments, as found by a second reader."""
import pytest
from PIL import Image, features

import pausegone
import social_check
from mask import image_mask, text_mask


@pytest.fixture(autouse=True)
def no_raqm(monkeypatch):
    monkeypatch.setattr(features, "check", lambda name: False)


@pytest.mark.parametrize("text", [
    "\u1112\u119e\u11ab", "\u1121\u1161", "\u202eABC", "\u2067ABC", "A\u200dB", "A\u200cB",
    "\U0001f468\u200d\U0001f469", "\U0001f44d\U0001f3fd", "\U0001f1f9\U0001f1f7"])
def test_joined_or_reordered_characters_are_refused(text):
    with pytest.raises(ValueError, match="index.html"):
        text_mask(text, 90, 90)


@pytest.mark.parametrize("text", ["ABC\u200e", "\u202aABC\u202c", "A\u200bBC", "AB\u00adC", "\ufeffABC", "A\u2060BC"])
def test_invisible_marks_from_copy_and_paste_are_dropped(text):
    assert (text_mask(text, 90, 90) == text_mask("ABC", 90, 90)).all()


def test_invisible_text_is_empty():
    with pytest.raises(ValueError, match="nothing to draw"):
        text_mask("\u200b \u200e", 90, 90)


@pytest.mark.parametrize("ext", ["png", "webp", "jpg"])
def test_damaged_exif_is_ignored(tmp_path, ext):
    img = Image.new("RGB", (400, 200), "white")
    img.paste("black", (100, 50, 300, 150))
    img.save(tmp_path / f"x.{ext}", exif=b"Exif\0\0GARBAGEGARBAGE")
    assert image_mask(tmp_path / f"x.{ext}", 90, 90)[45, 45]


def test_damaged_png_gives_one_line(tmp_path):
    path = tmp_path / "x.png"
    Image.effect_noise((300, 300), 90).save(path)
    data = bytearray(path.read_bytes())
    at = data.index(b"IDAT", data.index(b"IDAT") + 4)
    data[at:at + 4] = b"\0\1\2\3"
    path.write_bytes(data)
    with pytest.raises(SystemExit, match="pausegone: "):
        pausegone.main(["--image", str(path), "-o", str(tmp_path / "x.mp4")])


@pytest.mark.parametrize("argv", [["HI", "--hold", "24"], ["HI", "--hold", "0"], ["HI", "--seeds", "0"], [""], ["A" * 300]])
def test_social_check_explains_bad_input(argv, capsys):
    with pytest.raises(SystemExit) as stop:
        social_check.main([*argv, *(["--grain", "20"])])
    assert stop.value.code not in (0, None)


def test_verdict_matches_the_printed_numbers():
    assert social_check.verdict(float("nan"), 0.5, 0.5) == "text lost"
    assert social_check.verdict(1, 0.5, 0.6049) == "clean"
