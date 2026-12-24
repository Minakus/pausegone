# Author: Minakus
"""Odd text, damaged pictures and odd arguments, as found by a second reader."""
import os
import shutil
import subprocess
import sys
from pathlib import Path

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


@pytest.mark.parametrize("argv,message", [
    (["HI", "--hold", "0"], "--hold 1..15"), (["HI", "--hold", "-1"], "--hold 1..15"), (["HI", "--hold", "16"], "--hold 1..15"),
    (["HI", "--seconds", "0"], "--seconds"), (["HI", "--seconds", "nan"], "--seconds"),
    (["--image", ""], "No such file"), (["HI", "--font", ""], "cannot open")])
def test_zero_and_empty_are_not_the_same_as_not_given(argv, message, capsys, tmp_path):
    with pytest.raises(SystemExit) as stop:
        pausegone.main([*argv, "-o", str(tmp_path / "x.mp4")])
    assert message in f"{stop.value.code} {capsys.readouterr().err}"


def test_presets_still_fill_what_is_not_given():
    assert [(a.grain, a.hold) for a in (pausegone.parse_args(["HI"]), pausegone.parse_args(["HI", "--preset", "fine"]),
                                        pausegone.parse_args(["HI", "--hold", "1", "--grain", "4"]))] == [(12, 3), (6, 2), (4, 1)]


@pytest.mark.parametrize("colors,warned", [
    (["#808080", "#828282"], True), (["#1b2a41", "#1b2a41"], True), (["#ffffff", "#ffff00"], True),
    (["#0000ff", "#000000"], True), (["#f4d35e", "#1b2a41"], False), (["#5b1647", "#ffc2d1"], False)])
def test_colors_too_close_are_reported(monkeypatch, capsys, colors, warned):
    monkeypatch.setattr(pausegone, "render", lambda *args: 1.0)
    pausegone.main(["HI", "--colors", *colors])
    assert ("too close" in capsys.readouterr().err) == warned


@pytest.mark.skipif(not shutil.which("ffmpeg"), reason="ffmpeg is not installed")
@pytest.mark.parametrize("name", ["\u65e5\u672c.mp4", "\U0001f600.webm", "\u00e7.mp4"])
def test_a_name_the_terminal_can_not_show_is_no_failure(tmp_path, name):
    run = subprocess.run([sys.executable, pausegone.__file__, "HI", "--ratio", "1:1", "--seconds", "0.2", "-o", name],
                         cwd=tmp_path, env={**os.environ, "PYTHONIOENCODING": "ascii"}, capture_output=True, text=True)
    assert (run.returncode, run.stderr) == (0, "") and "1080x1080" in run.stdout
    assert (tmp_path / name).stat().st_size > 1000


@pytest.mark.parametrize("script", ["pausegone.py", "social_check.py"])
def test_missing_ffmpeg_gives_one_line(script):
    run = subprocess.run([sys.executable, Path(pausegone.__file__).with_name(script), "HI"],
                         env={**os.environ, "PATH": ""}, capture_output=True, text=True)
    assert run.returncode == 1 and not run.stdout
    assert run.stderr.strip().splitlines() == [f"{Path(script).stem}: ffmpeg was not found on PATH"]


def test_social_check_explains_a_failing_ffmpeg(monkeypatch):
    def fail(*args, **kwargs):
        raise ValueError("ffmpeg failed: Unknown encoder 'libx264'")
    monkeypatch.setattr(social_check, "need_ffmpeg", lambda: None)
    monkeypatch.setattr(social_check, "check", fail)
    with pytest.raises(SystemExit, match="social_check: ffmpeg failed"):
        social_check.main(["HI", "--grain", "12", "--seeds", "1"])
