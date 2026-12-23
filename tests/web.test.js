// Author: Minakus
const test = require("node:test");
const assert = require("node:assert/strict");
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
  const px = (...v) => Uint8ClampedArray.from(v.flat());
  const white = [255, 255, 255, 255], black = [0, 0, 0, 255], clear = [0, 0, 0, 0];
  assert.deepEqual([...core.maskFromPixels(px(white, black, white))], [0, 1, 0]);
  assert.deepEqual([...core.maskFromPixels(px(black, white, black))], [0, 1, 0]);
  assert.deepEqual([...core.maskFromPixels(px(clear, black, clear))], [0, 1, 0]);
  assert.deepEqual([...core.maskFromPixels(px(white, white))], [0, 0]);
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
