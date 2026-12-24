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

// The four neighbours of cell i. Outside the picture there is no such index, so a[j] is undefined.
const beside = (i, cols) => [i % cols ? i - 1 : -1, (i + 1) % cols ? i + 1 : -1, i - cols, i + cols];
const grow = (mask, cols) => mask.map((v, i) => (v || beside(i, cols).some((j) => mask[j]) ? 1 : 0));

// Add every cell that can be reached from `cells`; may(i, j) says whether the walk can go from i to its neighbour j.
function spread(cells, cols, may) {
  const queue = [...cells.keys()].filter((i) => cells[i]);
  for (const i of queue) {
    for (const j of beside(i, cols)) {
      if (cells[j] !== 0 || !may(i, j)) continue;
      cells[j] = 1;
      queue.push(j);
    }
  }
  return cells;
}

// Transparent images use their alpha; flat ones use whatever differs from the corner.
// An edge belongs where half of its own color is reached, and a logo can have several colors. So every cell looks
// up the slope it is on: it counts when it has more than half of the ink at the top. A gap ends the climb, so a
// stronger color next to it does not matter. A soft shadow leads up to the shape that casts it and stays out.
function maskFromPixels(rgba, cols) {
  const count = rgba.length / 4;
  let clear = false;
  for (let i = 3; i < rgba.length; i += 4) clear = clear || rgba[i] < 128;
  const ink = Uint8Array.from({ length: count }, (_, i) => (clear ? rgba[4 * i + 3]
    : Math.max(...[0, 1, 2].map((k) => Math.abs(rgba[4 * i + k] - rgba[k])))));
  const onRim = (i) => i < cols || i >= count - cols || i % cols === 0 || (i + 1) % cols === 0;
  const half = ink.reduce((most, v) => Math.max(most, v), 0) / 2;
  const rim = ink.map((v) => (v > half ? 0 : v)).filter((_, i) => onRim(i)).sort();
  const paper = Math.min(3 * rim[rim.length >> 1], half); // in a photo it is uneven and has specks
  let top = ink;
  for (let n = Math.max(2, Math.round(Math.max(cols, count / cols) / 20)); n > 0; n--) {
    const last = top;
    top = last.map((v, i) => beside(i, cols).reduce((most, j) => (ink[j] > ink[i] && last[j] > most ? last[j] : most), v));
  }
  const mask = ink.map((v, i) => (v > Math.max(6, paper) && top[i] > 12 && 2 * v > top[i] ? 1 : 0));
  spread(mask, cols, (i, j) => ink[j] >= ink[i]); // where two colors touch, the paler one is on a slope as well
  const seen = grow(grow(mask, cols), cols), size = (a) => a.reduce((sum, v) => sum + v, 0);
  return { mask, leftOut: size(ink.map((v, i) => (v > 8 && !seen[i] ? 1 : 0))) > 0.05 * size(mask) };
}

// Share of the shape that is lost when one grain is shaved off every edge. Above 0.9 letters
// stopped being readable in our motion maps.
function thinShare(mask, cols) {
  const all = mask.filter(Boolean).length;
  const core = mask.filter((v, i) => v && beside(i, cols).every((j) => mask[j])).length;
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
