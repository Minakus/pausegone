// Author: Minakus
// Wires the controls in index.html to app.js.
/* global $, GRAINS, PRESETS, rebuild, setPlaying, tick, download, say, calm */

async function loadLogo(file) {
  if (!file) return;
  const image = new Image();
  image.src = URL.createObjectURL(file);
  try {
    await image.decode();
    // decode() is happy with half a file. This is not, but it cannot read SVG, where decode() is strict enough.
    if (file.type !== "image/svg+xml") (await createImageBitmap(file)).close();
    logo = image;
    $("logo-name").textContent = file.name;
    $("logo-clear").hidden = false;
    rebuild();
  } catch {
    say("shape-note", `${file.name} is damaged or not an image. Try another PNG, JPG or SVG.`);
  }
  URL.revokeObjectURL(image.src);
}

function clearLogo() {
  logo = null;
  $("logo").value = "";
  $("logo-name").textContent = "";
  $("logo-clear").hidden = true;
  rebuild();
}

function usePreset({ grain, hold }) {
  $("grain").value = GRAINS.indexOf(grain);
  document.querySelector(`input[name=hold][value="${hold}"]`).checked = true;
  rebuild();
}

document.querySelector(".panel").addEventListener("input", (e) => {
  if (e.target.id === "text" && logo) clearLogo();
  if (e.target.id !== "logo" && e.target.id !== "length") rebuild();
});
$("logo").addEventListener("change", (e) => loadLogo(e.target.files[0]));
$("logo-clear").addEventListener("click", clearLogo);
$("preset-social").addEventListener("click", () => usePreset(PRESETS.social));
$("preset-fine").addEventListener("click", () => usePreset(PRESETS.fine));
document.querySelectorAll("[data-pair]").forEach((b) => b.addEventListener("click", () => {
  [$("dark").value, $("light").value] = b.dataset.pair.split(" ");
  rebuild();
}));
$("toggle").addEventListener("click", () => setPlaying(!playing));
$("download").addEventListener("click", download);
addEventListener("dragover", (e) => e.preventDefault());
addEventListener("drop", (e) => { e.preventDefault(); if (!recording) loadLogo(e.dataTransfer.files[0]); });
calm.addEventListener("change", () => { if (calm.matches) setPlaying(false); });

usePreset(PRESETS.social);
setPlaying(playing);
requestAnimationFrame(tick);
