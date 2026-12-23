# Changelog

## Unreleased

- `social_check.py` also reports the worst single frame and tries three noise patterns. "Clean" now means every sampled frame.
- The command line refuses scripts it cannot shape without Raqm instead of drawing them wrong.
- The command line turns JPEG and PNG photos the way their EXIF tag says, as the page already did.
- Damaged pictures and text without visible characters give a one-line message.

## 0.1.0 (2026-12-23)

- Page: text or logo, live preview with Pause, three frame shapes, grain, speed, direction, colors, MP4 or WebM download.
- Command line: the same effect through numpy and ffmpeg.
- `social_check.py`: re-encodes a clip and scores what a still and the motion give away.
