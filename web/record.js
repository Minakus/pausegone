// Author: Minakus
// Fallback for browsers without WebCodecs H.264: records a canvas in real time.
const FORMATS = ["video/mp4;codecs=avc1.640028", "video/mp4", "video/webm;codecs=vp9", "video/webm"];
const BITS_PER_SECOND = 12e6;

async function recordVideo({ size, total, draw, progress }) {
  const type = window.MediaRecorder && FORMATS.find((t) => MediaRecorder.isTypeSupported(t));
  if (!type || !HTMLCanvasElement.prototype.captureStream) {
    throw new Error("This browser cannot record video. Use a current Chrome, Edge, Firefox or Safari, or the Python command.");
  }
  const canvas = Object.assign(document.createElement("canvas"), { width: size[0], height: size[1] });
  const ctx = canvas.getContext("2d", { alpha: false });
  draw(ctx, 0);
  const stream = canvas.captureStream(FPS);
  const recorder = new MediaRecorder(stream, { mimeType: type, videoBitsPerSecond: BITS_PER_SECOND });
  const parts = [];
  recorder.ondataavailable = (e) => { if (e.data.size) parts.push(e.data); };
  const stopped = new Promise((resolve, reject) => {
    recorder.onstop = resolve;
    recorder.onerror = (e) => reject(new Error(`The browser stopped recording: ${e.error?.message || "unknown reason"}.`));
  });
  recorder.start();

  let hidden = false;
  await new Promise((done) => {
    let n = 0, due = performance.now();
    const next = (now) => {
      hidden = hidden || document.hidden;
      if (hidden || n >= total) return done();
      if (now >= due) {
        draw(ctx, n++);
        due = Math.max(due + 1000 / FPS, now - 1000 / FPS);
        if (n % 15 === 0) progress(n / total);
      }
      requestAnimationFrame(next);
    };
    document.addEventListener("visibilitychange", () => { if (document.hidden) { hidden = true; done(); } }, { once: true });
    requestAnimationFrame(next);
  });
  recorder.stop();
  await stopped;
  stream.getTracks().forEach((t) => t.stop());
  if (hidden) throw new Error("Recording stopped because the tab was hidden. Keep it in front and try again.");

  return new Blob(parts, { type });
}
