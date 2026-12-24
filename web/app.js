// Author: Minakus
/* global FPS, SIZES, GRAINS, PRESETS, makeNoise, drawStep, loopSteps, wrapText, maskFromPixels,
   thinShare, toRgb, contrast, canEncodeMp4, encodeMp4, recordVideo */
const $ = (id) => document.getElementById(id);
const picked = (name) => document.querySelector(`input[name=${name}]:checked`).value;
const FILL_W = 0.88, FILL_H = 0.8;

const canvas = $("screen");
const view = canvas.getContext("2d");
const calm = matchMedia("(prefers-reduced-motion: reduce)");
let logo = null, scene = null, step = 0, playing = !calm.matches, lastStep = 0, recording = false;

function say(id, text) {
  $(id).textContent = text;
  $(id).hidden = !text;
}

function sketch(cols, rows) {
  const c = Object.assign(document.createElement("canvas"), { width: cols, height: rows });
  const ctx = c.getContext("2d", { willReadFrequently: true });
  ctx.imageSmoothingQuality = "high";
  return ctx;
}

function textMask(text, cols, rows) {
  const ctx = sketch(cols, rows);
  const setFont = (size) => { ctx.font = `900 ${size}px Arial, "Liberation Sans", sans-serif`; };
  let best = null;
  for (let low = 4, high = rows; low <= high;) {
    const size = (low + high) >> 1;
    setFont(size);
    const lines = wrapText(text.trim(), (s) => ctx.measureText(s).width, cols * FILL_W);
    if (lines && lines.length * size * 1.1 <= rows * FILL_H) { best = { size, lines }; low = size + 1; }
    else high = size - 1;
  }
  if (!best) return null;
  setFont(best.size);
  ctx.textAlign = "center";
  ctx.textBaseline = "middle";
  best.lines.forEach((line, i) =>
    ctx.fillText(line, cols / 2, rows / 2 + (i - (best.lines.length - 1) / 2) * best.size * 1.1));
  const { data } = ctx.getImageData(0, 0, cols, rows);
  return Uint8Array.from({ length: cols * rows }, (_, i) => (data[4 * i + 3] > 127 ? 1 : 0));
}

function logoMask(image, cols, rows) {
  const w0 = image.naturalWidth || 300, h0 = image.naturalHeight || 300;
  const k = Math.min(cols * FILL_W / w0, rows * FILL_H / h0);
  const w = Math.max(1, Math.round(w0 * k)), h = Math.max(1, Math.round(h0 * k));
  const ctx = sketch(w, h);
  ctx.drawImage(image, 0, 0, w, h);
  const { mask: small, leftOut } = maskFromPixels(ctx.getImageData(0, 0, w, h).data, w);
  const mask = new Uint8Array(cols * rows), left = (cols - w) >> 1, top = (rows - h) >> 1;
  for (let y = 0; y < h; y++) mask.set(small.subarray(y * w, (y + 1) * w), (top + y) * cols + left);
  return { mask, leftOut };
}

function rebuild() {
  const size = SIZES[picked("ratio")], grain = GRAINS[$("grain").value];
  const cols = size[0] / grain, rows = size[1] / grain, text = $("text").value;
  const { mask, leftOut } = logo ? logoMask(logo, cols, rows) : { mask: text.trim() ? textMask(text, cols, rows) : null };
  const empty = !mask || !mask.includes(1);
  const colors = [$("dark").value, $("light").value];
  const direction = picked("direction"), hold = Number(picked("hold"));
  scene = { size, grain, cols, rows, hold, direction, mask: mask || new Uint8Array(cols * rows), empty,
    noise: makeNoise(cols, rows), loop: loopSteps(cols, rows, direction), rgb: colors.map(toRgb),
    cells: new Uint8Array(cols * rows), pixels: new ImageData(cols, rows) };
  [canvas.width, canvas.height] = [cols, rows];
  canvas.style.setProperty("--shape", `${size[0]} / ${size[1]}`);

  const readable = contrast(...colors);
  if (readable >= 4.5) ["--dark", "--light"].forEach((name, i) => document.documentElement.style.setProperty(name, colors[i]));
  $("grain-size").textContent = `${grain} px`;
  $("loop-length").textContent = `One seamless loop, ${(scene.loop * hold / FPS).toFixed(0)} s`;
  const social = grain === PRESETS.social.grain && hold === PRESETS.social.hold;
  $("preset-social").setAttribute("aria-pressed", social);
  $("preset-fine").setAttribute("aria-pressed", grain === PRESETS.fine.grain && hold === PRESETS.fine.hold);
  say("shape-note", logo && empty ? "No shape found. Use a logo with transparency or a plain background."
    : empty && text.trim() ? "That is too long for this frame. Shorten it or use smaller grains."
    : empty ? "Type something, or drop a logo."
    : leftOut ? "Parts of the picture are close to its background and were left out. If the logo is not whole, use stronger colors or a plain background."
    : thinShare(mask, cols) > 0.9 ? "The strokes are only a grain or two thick, so this will be hard to read. Use fewer or shorter words, or smaller grains." : "");
  say("color-note", readable < 3 ? "These two colors are too close. The text will be hard to see even in motion." : "");
  $("download").disabled = empty || recording;
  step = 0;
  paint();
}

function paint(target = view, scale = 1) {
  const { noise, mask, cols, rows, direction, cells, pixels, rgb } = scene;
  drawStep(noise, mask, cols, rows, step % scene.loop, direction, cells);
  for (let i = 0; i < cells.length; i++) {
    const c = rgb[cells[i]];
    pixels.data.set([c[0], c[1], c[2], 255], i * 4);
  }
  view.putImageData(pixels, 0, 0);
  if (target !== view) {
    target.imageSmoothingEnabled = false;
    target.drawImage(canvas, 0, 0, cols * scale, rows * scale);
  }
}

function setPlaying(on) {
  playing = on;
  $("toggle").textContent = on ? "Pause" : "Play";
  $("hint").textContent = on ? "Now pause it, or take a screenshot."
    : step ? "This is all a screenshot gets. Every grain is a coin flip."
    : "Not playing yet. Press play to see the text.";
}

function tick(now) {
  requestAnimationFrame(tick);
  if (!playing || recording || now - lastStep < 1000 * scene.hold / FPS - 4) return;
  lastStep = now;
  step++;
  paint();
}

async function download() {
  recording = true;
  document.querySelectorAll(".panel fieldset").forEach((f) => { f.disabled = true; });
  $("toggle").disabled = $("download").disabled = true;
  const wanted = Number($("length").value), total = wanted ? Math.round(wanted * FPS) : scene.loop * scene.hold;
  try {
    const exact = await canEncodeMp4(scene.size);
    const blob = await (exact ? encodeMp4 : recordVideo)({ size: scene.size, total,
      draw: (ctx, n) => { step = Math.floor(n / scene.hold); paint(ctx, scene.grain); },
      progress: (share) => say("export-note", `${exact ? "Encoding" : "Recording in real time, keep this tab in front:"} ${Math.round(share * 100)}%`) });
    const name = `pausegone.${blob.type.includes("mp4") ? "mp4" : "webm"}`;
    const link = Object.assign(document.createElement("a"), { download: name, href: URL.createObjectURL(blob) });
    link.click();
    setTimeout(() => URL.revokeObjectURL(link.href), 60000);
    say("export-note", `Saved ${name}, ${(blob.size / 1e6).toFixed(1)} MB.`);
  } catch (error) {
    say("export-note", error.message);
  }
  recording = false;
  document.querySelectorAll(".panel fieldset").forEach((f) => { f.disabled = false; });
  $("toggle").disabled = $("download").disabled = false;
}
