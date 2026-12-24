# Contributing

Open `index.html` to run the page. For everything else:

```
pip install -r requirements.txt pytest
python -m pytest
node --test tests/web.test.js
```

ffmpeg must be on your PATH, otherwise the video tests are skipped. Node is only needed for its own test file.

## The shortest useful change: a color pair

1. Copy one `<button class="pair">` line in `index.html` and set `data-pair="#dark #light"` and an `aria-label`.
2. Add the matching `.pair[data-pair^="#dark"]` line in `web/style.css`.
3. Open the page, pick it, and check that the text is easy to see in motion. Aim for a contrast of 4.5 or more; the page
   recolors itself only above that.

## Where things are

| File | Job |
|---|---|
| `web/core.js` | noise, masks, text wrapping; no DOM |
| `web/app.js`, `web/main.js` | drawing and controls |
| `web/mp4.js`, `web/record.js` | exact MP4 export, real-time fallback |
| `mask.py`, `shape.py`, `pausegone.py` | the same thing for the command line |
| `measure.py`, `social_check.py` | is the text in a still, is it in the motion |
| `docs/make_demo.py` | rebuilds the README images |

## Rules

- A change to the noise or the motion must keep `tests/test_effect.py` green. If a still gives the text away, it is a bug.
- What counts as the shape of a logo is written twice, in `shape.py` and in `web/core.js`. Change both.
- A change to a preset needs a new `python social_check.py` table in the pull request.
- No build step, no runtime dependency in the page, and no network requests.
- Keep the motion warning. Do not describe the project as privacy or copy protection.
