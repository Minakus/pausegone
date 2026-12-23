# Good first issues

Each should take about an hour.

1. **Test the page in Firefox or Safari.** Export a clip and report the format, the file size, and whether it plays.
   Correct the "Limits" section of the README.
2. **Upload a `social` clip to one platform**, download it again, and report its size and bit rate. Add it to `LEVELS` in
   `social_check.py` as a measured level.
3. **Add a 4:5 frame.** `SIZES` in `web/core.js` and `pausegone.py`, plus one radio button. 1080x1350 is not a multiple of
   every grain size, so decide which grains to offer; a test will remind you.
4. **Keyboard shortcut.** Let the space bar toggle Pause when no control has focus.
5. **Settings in the address.** Read and write `#text=...&grain=...` so that a setup can be shared as a link.
6. **Position and size.** A slider for how much of the frame the text fills (`FILL_W`, `FILL_H`).
7. **`--mask-out mask.png`** on the command line, to see the shape before rendering.
8. **A translation of the page.** Start with a table of its strings in one file.
