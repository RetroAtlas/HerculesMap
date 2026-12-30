import { on } from "./dom.js";
import { state } from "./state.js";
import { draw } from "./render.js";
import { clampCam } from "./interaction.js";
import { buildKinds, buildLayers, markLevel, showDetail } from "./sidebar.js";

export function selectLevel(id, keepView) {
  const lvl = state.data.levels.find((l) => l.id === id);
  if (!lvl) return false;
  const first = state.lvl !== lvl;
  state.lvl = lvl;
  if (first) {
    state.selected = null;
    state.hover = null;
    showDetail(null);
    state.hiddenKinds = new Set(state.hiddenByLevel[lvl.short]);
  }
  if (!keepView) {
    state.cam.z = Math.min(1, Math.max(0.06, state.view.w / Math.max(1, lvl.w)));
    state.cam.x = lvl.w / 2;
    state.cam.y = lvl.top + lvl.h / 2;
  }
  clampCam();
  markLevel(id);
  buildLayers();
  buildKinds();
  document.getElementById("crumb").textContent =
    `${lvl.name}: ${lvl.w}×${lvl.h} px, ${lvl.objects.length} objects`;
  draw();
  writeHash();
  return true;
}

// #L1/12000/640/1.0: level, centre, zoom
export function writeHash() {
  if (!state.lvl) return;
  const h = `#${state.lvl.short}/${Math.round(state.cam.x)}/${Math.round(state.cam.y)}/${state.cam.z.toFixed(3)}`;
  if (location.hash !== h) history.replaceState(null, "", h);
}

export function applyHash() {
  const m = location.hash.match(/^#L(\d+)(?:\/(-?\d+)\/(-?\d+)(?:\/([\d.]+))?)?/);
  if (!m) return false;
  if (!selectLevel(Number(m[1]), true)) return false;
  if (m[2] != null) {
    state.cam.x = Number(m[2]);
    state.cam.y = Number(m[3]);
    if (m[4]) state.cam.z = Number(m[4]);
  } else {
    state.cam.x = state.lvl.w / 2;
    state.cam.y = state.lvl.top + state.lvl.h / 2;
    state.cam.z = Math.min(1, state.view.w / Math.max(1, state.lvl.w));
  }
  clampCam();
  draw();
  writeHash();
  return true;
}

// Browsers limit how often a page may change its address, and a drag goes past
// that, so the address waits for the view to rest.
const REST = 350;
let waiting = 0;
on("view-changed", () => {
  clearTimeout(waiting);
  waiting = setTimeout(writeHash, REST);
});

// A level opened is a step in the browser's history, and the entry behind it
// keeps the last view of the level left.
on("select-level", (id) => {
  if (id !== state.lvl.id) {
    writeHash();
    history.pushState(null, "", location.hash);
  }
  selectLevel(id);
});
// Told with the change of the address, where hashchange follows it and leaves a
// moment for a waiting write to land on the wrong entry.
addEventListener("popstate", () => applyHash());
