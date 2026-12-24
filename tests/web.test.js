// Author: Minakus
const test = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const vm = require("node:vm");
const core = require("../web/core.js");
const { muxMp4 } = require("../web/mp4.js");

function seeded(a) {
  return () => {
    a = a + 0x6d2b79f5 | 0;
    let t = Math.imul(a ^ a >>> 15, 1 | a);
    t = t + Math.imul(t ^ t >>> 7, 61 | t) ^ t;
    return ((t ^ t >>> 14) >>> 0) / 4294967296;
  };
}
const N = 60;
const mask = Uint8Array.from({ length: N * N }, (_, i) => (i % N >= 20 && i % N < 40 && i / N >= 20 && i / N < 40 ? 1 : 0));

for (const direction of Object.keys(core.DIRECTIONS)) {
  test(`moving ${direction}: a still is even, two frames reveal the shape`, () => {
    const noise = core.makeNoise(N, N, seeded(7));
    const [a, b] = [5, 6].map((s) => core.drawStep(noise, mask, N, N, s, direction));
    const share = (region) => {
      const cells = [...a].filter((_, i) => mask[i] === region);
      return cells.reduce((s, v) => s + v, 0) / cells.length;
    };
    assert.ok(Math.abs(share(1) - share(0)) < 0.08);
    const [axis, sign] = core.DIRECTIONS[direction];
    const delta = sign * (axis === 0 ? N : 1);
    let follows = 0, inside = 0;
    for (let y = 21; y < 39; y++) for (let x = 21; x < 39; x++) {
      const i = y * N + x;
      inside++;
      follows += b[i] === a[i - delta];
    }
    assert.equal(follows, inside);
    assert.deepEqual(core.drawStep(noise, mask, N, N, N, direction), core.drawStep(noise, mask, N, N, 0, direction));
  });
}

test("every grain divides every frame size", () => {
  for (const size of Object.values(core.SIZES)) for (const g of core.GRAINS) assert.equal(size[0] % g + size[1] % g, 0);
});

test("text wraps by word and refuses words that do not fit", () => {
  const width = (s) => s.length;
  assert.deepEqual(core.wrapText("one two three\nfour", width, 7), ["one two", "three", "four"]);
  assert.equal(core.wrapText("enormous", width, 7), null);
});

test("masks come from alpha when there is any, otherwise from the corner color", () => {
  const cells = (...v) => [...core.maskFromPixels(Uint8ClampedArray.from(v.flat()), v.length).mask];
  const white = [255, 255, 255, 255], black = [0, 0, 0, 255], clear = [0, 0, 0, 0];
  assert.deepEqual(cells(white, black, white), [0, 1, 0]);
  assert.deepEqual(cells(black, white, black), [0, 1, 0]);
  assert.deepEqual(cells(clear, black, clear), [0, 1, 0]);
  assert.deepEqual(cells(white, white), [0, 0]);
});

// Two blocks on a background, left and right, each 8 cells wide in a 30 x 12 picture.
function blocks(ground, left, right) {
  const colorAt = (x, y) => (y < 2 || y > 9 ? ground : x >= 3 && x < 11 ? left : x >= 19 && x < 27 ? right : ground);
  const rgba = Uint8ClampedArray.from({ length: 30 * 12 * 4 }, (_, i) => colorAt((i >> 2) % 30, Math.floor(i / 120))[i % 4]);
  const { mask, leftOut } = core.maskFromPixels(rgba, 30);
  return { mask: [...mask], leftOut };
}
const rgb = (...v) => [...v, 255];

for (const [name, ...colors] of [
  ["navy and orange", rgb(255, 255, 255), rgb(27, 42, 65), rgb(255, 140, 0)],
  ["navy and yellow", rgb(255, 255, 255), rgb(27, 42, 65), rgb(244, 211, 94)],
  ["black and sky blue", rgb(255, 255, 255), rgb(0, 0, 0), rgb(120, 190, 255)],
  ["white and red on dark", rgb(20, 20, 20), rgb(255, 255, 255), rgb(200, 30, 30)],
  ["navy and cream", rgb(255, 255, 255), rgb(27, 42, 65), rgb(255, 250, 220)],
  ["red on green of the same brightness", rgb(0, 130, 0), rgb(255, 0, 0), rgb(255, 0, 0)],
  ["solid and translucent", [0, 0, 0, 0], rgb(27, 42, 65), [255, 140, 0, 90]],
]) {
  test(`a logo keeps every color: ${name}`, () => {
    const whole = blocks(rgb(255, 255, 255), rgb(0, 0, 0), rgb(0, 0, 0));
    assert.equal(whole.mask.filter(Boolean).length, 128);
    assert.deepEqual(blocks(...colors), { mask: whole.mask, leftOut: false });
  });
}

// Blocks 1 and 2 have soft edges: 30 % of the first cell and 70 % of the last one are covered.
test("the strength of a second color does not matter, also when it touches the first", () => {
  const cover = [0, 0.3, 1, 1, 1, 1, 0.7, 0], shape = [0, 0, 1, 1, 1, 1, 1, 0];
  const find = (row) => {
    const rgba = Uint8ClampedArray.from({ length: 5 * row.length * 4 }, (_, i) =>
      (i % 4 === 3 ? 255 : 255 - (Math.floor(i / 4 / row.length) % 4 ? row[(i >> 2) % row.length] : 0)));
    return core.maskFromPixels(rgba, row.length);
  };
  for (let ink = 16; ink <= 228; ink += 4) {
    const apart = find([...cover.map((v) => 228 * v), ...cover.map((v) => ink * v)]);
    assert.deepEqual([...apart.mask.subarray(32, 48)], [...shape, ...shape], `ink ${ink}`);
    const joined = find([0, 0, 228, 228, 228, 228, ink, ink, ink, ink, ink, ink * 0.7, ink * 0.3, 0]);
    assert.deepEqual([...joined.mask.subarray(28, 42)], [0, 0, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 0, 0], `touching, ink ${ink}`);
    assert.ok(!apart.leftOut && !joined.leftOut);
  }
});

test("a soft shadow leads up to its shape and stays out", () => {
  const row = [0, 0, 0, 228, 228, 228, 228, 80, 55, 30, 12, 4, 0, 0];
  const rgba = Uint8ClampedArray.from({ length: 5 * 14 * 4 }, (_, i) =>
    (i % 4 === 3 ? 255 : 255 - (Math.floor(i / 56) % 4 ? row[(i >> 2) % 14] : 0)));
  assert.deepEqual([...core.maskFromPixels(rgba, 14).mask.subarray(28, 42)], row.map((v) => (v === 228 ? 1 : 0)));
});

test("a color too close to the background is reported", () => {
  const { mask, leftOut } = blocks(rgb(255, 255, 255), rgb(27, 42, 65), rgb(245, 245, 245));
  assert.deepEqual([mask.filter(Boolean).length, leftOut], [64, true]);
});

// main.js in a pretend page whose <img> accepts everything, as Chrome does with half a file.
function page(strictDecoder) {
  const element = () => ({ addEventListener() {}, dataset: {} });
  const parts = {}, notes = [];
  const context = vm.createContext({ ...core, notes, logo: null, playing: false, calm: element(),
    $: (id) => (parts[id] ??= element()), say: (id, text) => notes.push(text), addEventListener() {},
    document: { querySelector: element, querySelectorAll: () => [] }, URL: { createObjectURL: () => "", revokeObjectURL() {} },
    Image: class { async decode() {} }, createImageBitmap: strictDecoder,
    rebuild() {}, setPlaying() {}, tick() {}, download() {}, requestAnimationFrame() {} });
  vm.runInContext(fs.readFileSync(path.join(__dirname, "../web/main.js"), "utf8"), context);
  return context;
}

test("a picture that was cut short is refused with a message", async () => {
  const cut = page(async () => { throw new Error("The source image could not be decoded."); });
  await cut.loadLogo({ name: "half.png", type: "image/png" });
  assert.equal(cut.logo, null);
  assert.match(cut.notes.join(), /half\.png is damaged/);
});

test("whole pictures load, and SVG skips the check that can not read it", async () => {
  let checked = 0;
  const whole = page(async () => ({ close() { checked++; } }));
  for (const type of ["image/png", "image/svg+xml"]) {
    whole.logo = null;
    await whole.loadLogo({ name: "logo", type });
    assert.ok(whole.logo, type);
  }
  assert.deepEqual([checked, whole.notes.length], [1, 0]);
});

test("contrast follows WCAG", () => {
  assert.equal(core.contrast("#000000", "#ffffff").toFixed(1), "21.0");
  assert.ok(core.contrast("#1b2a41", "#f4d35e") > 7);
});

test("the MP4 index points at the samples", () => {
  const samples = [[1, 2, 3], [4, 5]].map((d, i) => ({ data: Uint8Array.from(d), key: i === 0 }));
  const file = Buffer.from(muxMp4({ samples, avcC: Uint8Array.from([1]), width: 1080, height: 1920, fps: 30 }));
  const field = (type, skip) => file.readUInt32BE(file.indexOf(type) + 4 + skip);
  assert.deepEqual([...file.subarray(field("stco", 8))], [1, 2, 3, 4, 5]);
  assert.equal(field("mvhd", 16) / field("mvhd", 12), 2 / 30);
  let at = 0;
  const top = [];
  while (at < file.length) { top.push(file.toString("latin1", at + 4, at + 8)); at += file.readUInt32BE(at); }
  assert.deepEqual([top, at], [["ftyp", "moov", "mdat"], file.length]);
});
