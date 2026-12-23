// Author: Minakus
// Pure logic, no DOM: runs in the page and in Node tests.

const FPS = 30;
const SIZES = { "9:16": [1080, 1920], "1:1": [1080, 1080], "16:9": [1920, 1080] };
// Every size above is a whole number of these, so the edge never cuts a grain.
const GRAINS = [4, 5, 6, 8, 10, 12, 15, 20, 24, 30];
// hold = video frames per one-grain step. The numbers come from social_check.py.
const PRESETS = { social: { grain: 12, hold: 3 }, fine: { grain: 6, hold: 2 } };
const DIRECTIONS = { up: [0, -1], down: [0, 1], left: [1, -1], right: [1, 1] };

const mod = (a, n) => ((a % n) + n) % n;

// Two coin-flip fields, shape first, then ground. Each is exactly one frame long, so it wraps
// without a seam and no pattern repeats inside a frame (a repeat would betray the shape).
function makeNoise(cols, rows, random = Math.random) {
  const field = () => Uint8Array.from({ length: cols * rows }, () => (random() < 0.5 ? 0 : 1));
  return [field(), field()];
}

// The shape slides one way, the ground slides the other way. Nothing else differs.
function drawStep(noise, mask, cols, rows, step, direction, out = new Uint8Array(cols * rows)) {
  const [axis, sign] = DIRECTIONS[direction];
  for (let y = 0; y < rows; y++) {
    for (let x = 0; x < cols; x++) {
      const i = y * cols + x;
      const shift = (mask[i] ? -sign : sign) * step;
      const from = axis === 0 ? mod(y + shift, rows) * cols + x : y * cols + mod(x + shift, cols);
      out[i] = noise[mask[i] ? 0 : 1][from];
    }
  }
  return out;
}

const loopSteps = (cols, rows, direction) => (DIRECTIONS[direction][0] === 0 ? rows : cols);

// Greedy word wrap. Returns null when a single word is wider than the frame.
function wrapText(text, widthOf, limit) {
  const lines = [];
  for (const paragraph of text.split("\n")) {
    let line = "";
    for (const word of paragraph.split(/\s+/).filter(Boolean)) {
      if (widthOf(word) > limit) return null;
      const joined = line ? `${line} ${word}` : word;
      if (line && widthOf(joined) > limit) {
        lines.push(line);
        line = word;
      } else line = joined;
    }
    lines.push(line);
  }
  return lines;
}

// Transparent images use their alpha; flat ones use whatever differs from the corner.
function maskFromPixels(rgba) {
  const count = rgba.length / 4;
  const luma = new Float32Array(count);
  let clear = false, low = 255, high = 0;
  for (let i = 0; i < count; i++) {
    luma[i] = 0.299 * rgba[4 * i] + 0.587 * rgba[4 * i + 1] + 0.114 * rgba[4 * i + 2];
    low = Math.min(low, luma[i]);
    high = Math.max(high, luma[i]);
    clear = clear || rgba[4 * i + 3] < 128;
  }
  const gap = Math.max((high - low) / 2, 8);
  return Uint8Array.from(luma, (v, i) =>
    (clear ? rgba[4 * i + 3] > 127 : Math.abs(v - luma[0]) > gap) ? 1 : 0);
}

// Share of the shape that is lost when one grain is shaved off every edge. Above 0.9 letters
// stopped being readable in our motion maps.
function thinShare(mask, cols, rows) {
  let all = 0, core = 0;
  const at = (x, y) => x >= 0 && y >= 0 && x < cols && y < rows && mask[y * cols + x];
  for (let y = 0; y < rows; y++) {
    for (let x = 0; x < cols; x++) {
      if (!at(x, y)) continue;
      all++;
      if (at(x - 1, y) && at(x + 1, y) && at(x, y - 1) && at(x, y + 1)) core++;
    }
  }
  return all ? 1 - core / all : 1;
}

const toRgb = (hex) => [1, 3, 5].map((i) => parseInt(hex.slice(i, i + 2), 16));

// WCAG contrast ratio of two #rrggbb colors.
function contrast(a, b) {
  const light = (hex) => toRgb(hex)
    .map((v) => (v /= 255) <= 0.04045 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4)
    .reduce((sum, v, i) => sum + v * [0.2126, 0.7152, 0.0722][i], 0);
  const [x, y] = [light(a), light(b)];
  return (Math.max(x, y) + 0.05) / (Math.min(x, y) + 0.05);
}

if (typeof module !== "undefined") {
  module.exports = { FPS, SIZES, GRAINS, PRESETS, DIRECTIONS, makeNoise, drawStep, loopSteps,
    wrapText, maskFromPixels, thinShare, toRgb, contrast };
}
