# Changelog

## Unreleased

- `social_check.py` also reports the worst single frame and tries three noise patterns. "Clean" now means every sampled frame.
- The command line refuses scripts it cannot shape without Raqm instead of drawing them wrong.
- The command line turns JPEG and PNG photos the way their EXIF tag says, as the page already did.
- Damaged pictures and text without visible characters give a one-line message.
- Logos keep all their colors. Before, only the color farthest from the background survived, without a word. Colors that are
  too close to the background are still left out, and both versions now say so.
- The page refuses pictures that were cut short. Before, it used the part it could read.
- The command line reads 16-bit gray pictures, and explains when a picture is too long and thin for the frame.
- The command line warns about two colors that are too close, as the page already did.
- `--hold 0`, `--image ""` and `--font ""` are errors now instead of being ignored or ending in a traceback.
- A file name that the terminal cannot show no longer ends in a traceback after the video was written.
- `social_check.py` explains a missing or failing ffmpeg in one line.

## 0.1.0 (2026-12-23)

- Page: text or logo, live preview with Pause, three frame shapes, grain, speed, direction, colors, MP4 or WebM download.
- Command line: the same effect through numpy and ffmpeg.
- `social_check.py`: re-encodes a clip and scores what a still and the motion give away.
