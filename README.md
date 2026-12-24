# Pausegone

**Make a video whose text is visible only while it plays. Pause it, or take a screenshot, and only static is left.**

> [!WARNING]
> The image below moves. Moving static can cause dizziness or nausea, and flicker can trigger seizures in people with
> photosensitive epilepsy. Warn your viewers too.

![Static that spells HELLO while it moves. When the player bar says Paused, the word is gone.](docs/demo.gif)

Nothing is faded out when the bar says "Paused". It is the last frame of the same animation, held still.

## Start

**In the browser:** download this repository and open `index.html`. There is nothing to install or build, and nothing is
uploaded. Type a text or drop a logo, press Pause to test it, then press "Download video".

**On the command line:** you need Python 3.10+ and [ffmpeg](https://ffmpeg.org/) on your PATH.

```
pip install -r requirements.txt
python pausegone.py "PRESS PAUSE"
```

This writes `pausegone.mp4`, 1080x1920, one seamless loop of 16 seconds.

```
python pausegone.py "HELLO" --ratio 1:1 --seconds 6 -o hello.mp4
python pausegone.py "WAIT FOR IT" --ratio 16:9 --direction left --colors "#5b1647" "#ffc2d1"
python pausegone.py --image logo.png --preset fine -o logo.webm
```

| Setting | Values | Note |
|---|---|---|
| `--ratio` | `9:16`, `1:1`, `16:9` | 1080 px on the short side |
| `--preset` | `social`, `fine` | 12 px grain made to be re-encoded, or 6 px grain for more text |
| `--grain` | 4 to 30 px | bigger survives more, smaller fits more text |
| `--hold` | 1 to 15 | video frames per step; higher is slower. The default is 3, ten steps a second |
| `--direction` | `up`, `down`, `left`, `right` | where the text's static moves |

Short, thick words work best. Both versions warn you when the strokes get too thin to read, when the two colors
are too close, and when more than a small part of a logo is left out.

## How it works

Every grain is a coin flip between two colors. Inside the letters the static slides one way, around them it slides the
other way at the same speed. A single frame is therefore evenly random everywhere. Your eye groups grains that move
together, and that grouping is the only place where the text exists.

![Left: one frame, plain static. Right: what comparing four frames in a row recovers, the word HELLO.](docs/motion.png)

Three details keep a still clean:

- The letters are drawn on the grain grid, so no grain is ever cut by an outline.
- The static never repeats inside a frame. A repeat would line up inside the letters and break around them.
- Text and ground move at the same speed, so a video encoder has less reason to treat them differently.

## Does it survive social media?

`social_check.py` re-encodes clips with x264 and scores the result. A score of 0.5 is guessing and 1.0 is perfect.
**Motion** should be high: can two regions be told apart while it plays? **Still** should be low: can tone, contrast or
sharpness find the text in a frozen frame? "Still" is the average over many frames. "Worst still" is the worst
of about 100 sampled frames, close to what an unlucky pause shows. Our limit is 0.60. This is `python social_check.py HELLO`: 9:16, 8 seconds,
default speed, three noise patterns. Runs differ by about 0.02.

| Grain | Re-encoded to | Motion | Still | Worst still | Size | |
|---|---|---|---|---|---|---|
| **12 px** (`social`) | not re-encoded | 1.00 | 0.53 | 0.63 | 0.3 MB | some stills above limit |
| | 720p, 2000 kbit/s | 1.00 | 0.55 | 0.65 | 0.9 MB | some stills above limit |
| | 720p, 800 kbit/s | 1.00 | 0.55 | 0.65 | 0.4 MB | some stills above limit |
| | 480p, 400 kbit/s | 1.00 | 0.70 | 0.88 | 0.3 MB | smudge in stills |
| | 360p, 250 kbit/s | 1.00 | 0.66 | 0.96 | 0.2 MB | smudge in stills |
| 6 px (as in `fine`) | not re-encoded | 1.00 | 0.54 | 0.60 | 1.1 MB | clean |
| | 720p, 2000 kbit/s | 1.00 | 0.54 | 0.63 | 0.9 MB | some stills above limit |
| | 720p, 800 kbit/s | 1.00 | 0.66 | 0.90 | 0.5 MB | smudge in stills |
| 8 px | 720p, 2000 kbit/s | 1.00 | 0.66 | 0.76 | 1.3 MB | smudge in stills |

- Read "worst still" against the first row. A file that was never re-encoded reaches 0.63 by chance, because random grains
  sometimes clump near a letter. At 720p, 12 px stays close to that. In its worst frames we saw a few blurred grains at
  most.
- Motion scored high in every case we tried. What breaks first is the vanishing. Below 720p, and with 6 px at a low bit
  rate, most frozen frames show a blurred patch where the text is, and **in the worst ones it starts to take the shape of
  the letters**. Someone who knows the word can find it.
- 12 px works well because it becomes exactly 8 px at 720p, which lines up with the encoder's blocks.
- "Safe for social" means only this: in our local test at 720p, a frozen frame gave away hardly more than the original
  file. We have **not** uploaded clips to any platform, and the bit rates are our guesses. Upload in the highest quality
  you can and check the result.
- The motion score comes from a program. It suggests that people can read the text, but it is not a study with people.

## Limits

- **This is an optical trick, not protection.** Two frames are enough for a program to recover the text, and averaging a
  whole loop leaves its outline too. Never use it to hide something private.
- A logo becomes one flat shape. Every color that differs from the background counts, however pale it is next to the others,
  so colors that touch melt together. Use transparency or one plain background: colors very close to it and soft shadows are
  left out. A wide, blurry shadow, a photo or a strong gradient behind the logo can end up in the shape.
- Start from a large picture. A small, strongly compressed JPEG brings specks around its letters, and they count as shape.
- It is hard on some eyes. The default speed is slow, the page does not start by itself when your system asks for reduced
  motion, and you should keep the clips short. It has not been tested for photosensitivity.
- Arabic, Hebrew, Hindi, Thai and other scripts whose letters join, stack or run right to left, and combined emoji, need the Raqm library on
  the command line. Some Pillow builds lack it, and then the command stops and says so. The page draws them itself.
- People who use a screen reader get nothing from the video. Put the text in the caption.
- The page saves MP4 in browsers that can encode H.264 with WebCodecs. Others record in real time, often as WebM, and can
  drop frames. We tested the page in Chrome on Windows only.

## Similar work

The effect is not new. [brantagames/noise-shader](https://github.com/brantagames/noise-shader) is a shader for a related
effect, [unscreenshottable.vercel.app](https://unscreenshottable.vercel.app/?text=Hello) shows your text live in the
browser, and [this Hacker News thread](https://news.ycombinator.com/item?id=45284311) has more versions and good
criticism. Use those if you want a shader or a link to share. Pausegone is for when you want a video file, a logo, or
numbers on what compression does to it.

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md) and [good first issues](docs/good-first-issues.md). MIT license. Author: Minakus.
