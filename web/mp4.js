// Author: Minakus
// Encodes frame by frame with WebCodecs and wraps the result in a minimal one-track MP4.
// Unlike MediaRecorder this never drops a frame and does not run in real time.
const AVC = "avc1.640028";
const TICKS = 1000; // per frame

const joinBytes = (parts) => {
  const out = new Uint8Array(parts.reduce((n, p) => n + p.length, 0));
  let at = 0;
  for (const p of parts) { out.set(p, at); at += p.length; }
  return out;
};
const u32 = (...values) => {
  const view = new DataView(new ArrayBuffer(values.length * 4));
  values.forEach((v, i) => view.setUint32(i * 4, v));
  return new Uint8Array(view.buffer);
};
const u16 = (...values) => Uint8Array.from(values.flatMap((v) => [v >> 8 & 255, v & 255]));
const ascii = (text) => Uint8Array.from(text, (c) => c.charCodeAt(0));
const box = (type, ...parts) => {
  const body = joinBytes(parts);
  return joinBytes([u32(body.length + 8), ascii(type), body]);
};
const MATRIX = u32(0x10000, 0, 0, 0, 0x10000, 0, 0, 0, 0x40000000);

// samples: [{ data: Uint8Array, key: boolean }] in display order, all equally long.
function muxMp4({ samples, avcC, width, height, fps }) {
  const scale = fps * TICKS, length = samples.length * TICKS;
  const keys = samples.flatMap((s, i) => (s.key ? [i + 1] : []));
  const avc1 = box("avc1", new Uint8Array(6), u16(1), new Uint8Array(16), u16(width, height),
    u32(0x480000, 0x480000, 0), u16(1), new Uint8Array(32), u16(24, 0xffff), box("avcC", avcC));
  const moov = (offset) => box("moov",
    box("mvhd", u32(0, 0, 0, scale, length, 0x10000), u16(0x100, 0), u32(0, 0), MATRIX, new Uint8Array(24), u32(2)),
    box("trak",
      box("tkhd", u32(3, 0, 0, 1, 0, length, 0, 0), u16(0, 0, 0, 0), MATRIX, u32(width * 65536, height * 65536)),
      box("mdia",
        box("mdhd", u32(0, 0, 0, scale, length), u16(0x55c4, 0)),
        box("hdlr", u32(0, 0), ascii("vide"), u32(0, 0, 0), ascii("video\0")),
        box("minf",
          box("vmhd", u32(1, 0, 0)),
          box("dinf", box("dref", u32(0, 1), box("url ", u32(1)))),
          box("stbl",
            box("stsd", u32(0, 1), avc1),
            box("stts", u32(0, 1, samples.length, TICKS)),
            box("stss", u32(0, keys.length, ...keys)),
            box("stsc", u32(0, 1, 1, samples.length, 1)),
            box("stsz", u32(0, 0, samples.length, ...samples.map((s) => s.data.length))),
            box("stco", u32(0, 1, offset)))))));
  const ftyp = box("ftyp", ascii("isom"), u32(512), ascii("isomavc1mp41"));
  const start = ftyp.length + moov(0).length + 8;
  return joinBytes([ftyp, moov(start), box("mdat", ...samples.map((s) => s.data))]);
}

const mp4Config = ([width, height]) => ({
  codec: AVC, width, height, framerate: FPS, bitrate: 12e6, avc: { format: "avc" } });

async function canEncodeMp4(size) {
  if (!window.VideoEncoder) return false;
  const answer = await VideoEncoder.isConfigSupported(mp4Config(size)).catch(() => null);
  return Boolean(answer?.supported);
}

async function encodeMp4({ size, total, draw, progress }) {
  const canvas = Object.assign(document.createElement("canvas"), { width: size[0], height: size[1] });
  const ctx = canvas.getContext("2d", { alpha: false });
  const samples = [];
  let avcC = null, failure = null, lastTime = -1;
  const encoder = new VideoEncoder({
    error: (e) => { failure = e; },
    output: (chunk, meta) => {
      if (chunk.timestamp <= lastTime) failure = new Error("the encoder reordered frames");
      lastTime = chunk.timestamp;
      if (meta?.decoderConfig?.description) avcC = new Uint8Array(meta.decoderConfig.description).slice();
      const data = new Uint8Array(chunk.byteLength);
      chunk.copyTo(data);
      samples.push({ data, key: chunk.type === "key" });
    },
  });
  encoder.configure(mp4Config(size));
  for (let n = 0; n < total && !failure; n++) {
    draw(ctx, n);
    const frame = new VideoFrame(canvas, { timestamp: n * 1e6 / FPS, duration: 1e6 / FPS });
    encoder.encode(frame, { keyFrame: n % (FPS * 2) === 0 });
    frame.close();
    if (n % 15 === 0) {
      progress(n / total);
      await new Promise((r) => { setTimeout(r); });
    }
    while (encoder.encodeQueueSize > 8 && !failure) await new Promise((r) => { setTimeout(r, 5); });
  }
  if (!failure) await encoder.flush();
  if (encoder.state !== "closed") encoder.close();
  if (failure || !avcC || samples.length !== total) {
    throw new Error(`The MP4 encoder failed: ${failure?.message || "frames are missing"}.`);
  }
  return new Blob([muxMp4({ samples, avcC, width: size[0], height: size[1], fps: FPS })], { type: "video/mp4" });
}

if (typeof module !== "undefined") module.exports = { muxMp4 };
