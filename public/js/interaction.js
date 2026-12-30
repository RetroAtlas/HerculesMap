import { $, emit } from "./dom.js";
import { MIN_Z, MAX_Z } from "./config.js";
import { state, sx, sy, wx, wy } from "./state.js";
import { draw, visibleObjects } from "./render.js";

const canvas = $("map");

// A map of live pointers rather than one drag, because two fingers have to
// pinch: a second pointer turns the gesture into a zoom without ending the pan.
const live = new Map();
let pinch = null;
let moved = 0;

export function clampCam() {
  const lvl = state.lvl;
  if (!lvl) return;
  state.cam.z = Math.min(MAX_Z, Math.max(MIN_Z, state.cam.z));
  const mx = state.view.w / state.cam.z / 2;
  const my = state.view.h / state.cam.z / 2;
  state.cam.x = Math.min(lvl.w + mx, Math.max(-mx, state.cam.x));
  state.cam.y = Math.min(lvl.top + lvl.h + my, Math.max(lvl.top - my, state.cam.y));
}

export function zoomAt(px, py, factor) {
  const bx = wx(px),
    by = wy(py);
  state.cam.z *= factor;
  clampCam();
  state.cam.x = bx - (px - state.view.w / 2) / state.cam.z;
  state.cam.y = by - (py - state.view.h / 2) / state.cam.z;
  clampCam();
  draw();
  emit("view-changed");
}

export function centreOn(x, y, z) {
  if (z) state.cam.z = z;
  state.cam.x = x;
  state.cam.y = y;
  clampCam();
  draw();
  emit("view-changed");
}

function local(e) {
  const r = canvas.getBoundingClientRect();
  return [e.clientX - r.left, e.clientY - r.top];
}

export function pick(px, py) {
  const r = Math.max(9, 12 * Math.min(1, state.cam.z));
  let best = null,
    bestD = r * r;
  for (const o of visibleObjects()) {
    const dx = sx(o.x) - px,
      dy = sy(o.y) - py;
    const d = dx * dx + dy * dy;
    if (d < bestD) {
      bestD = d;
      best = o;
    }
  }
  return best;
}

canvas.addEventListener("pointerdown", (e) => {
  const [px, py] = local(e);
  live.set(e.pointerId, { px, py });
  moved = 0;
  if (live.size === 1) {
    // Capturing a touch pointer stops the browser ever seeing the pinch that
    // ends a page zoom, so it is skipped while one is in effect.
    if (!(e.pointerType === "touch" && (visualViewport?.scale || 1) > 1.01)) {
      canvas.setPointerCapture(e.pointerId);
    }
    canvas.classList.add("dragging");
  } else if (live.size === 2) {
    const [a, b] = [...live.values()];
    pinch = { d: Math.hypot(a.px - b.px, a.py - b.py), z: state.cam.z };
  }
});

canvas.addEventListener("pointermove", (e) => {
  const p = live.get(e.pointerId);
  const [px, py] = local(e);
  if (!p) {
    const hit = pick(px, py);
    if (hit !== state.hover) {
      state.hover = hit;
      canvas.style.cursor = hit ? "pointer" : "";
      draw();
    }
    return;
  }
  if (live.size === 2 && pinch) {
    const before = [...live.values()];
    p.px = px;
    p.py = py;
    const [a, b] = [...live.values()];
    const d = Math.hypot(a.px - b.px, a.py - b.py);
    const mid = [(a.px + b.px) / 2, (a.py + b.py) / 2];
    const prevMid = [(before[0].px + before[1].px) / 2, (before[0].py + before[1].py) / 2];
    state.cam.x -= (mid[0] - prevMid[0]) / state.cam.z;
    state.cam.y -= (mid[1] - prevMid[1]) / state.cam.z;
    if (pinch.d > 4) zoomAt(mid[0], mid[1], d / pinch.d);
    pinch.d = d;
    clampCam();
    draw();
    return;
  }
  const dx = px - p.px,
    dy = py - p.py;
  moved += Math.abs(dx) + Math.abs(dy);
  state.cam.x -= dx / state.cam.z;
  state.cam.y -= dy / state.cam.z;
  p.px = px;
  p.py = py;
  clampCam();
  draw();
  emit("view-changed");
});

function release(e) {
  const p = live.get(e.pointerId);
  live.delete(e.pointerId);
  if (live.size < 2) pinch = null;
  // Lifting one finger of a pinch hands the gesture back to panning from where
  // the other finger is, or the map jumps on the next move.
  if (live.size === 1) {
    const [px, py] = local(e);
    (void px, py);
  }
  if (live.size === 0) {
    canvas.classList.remove("dragging");
    if (p && moved < 5) {
      const [px, py] = local(e);
      emit("picked", pick(px, py));
    }
  }
}
canvas.addEventListener("pointerup", release);
canvas.addEventListener("pointercancel", release);

canvas.addEventListener(
  "wheel",
  (e) => {
    e.preventDefault();
    const [px, py] = local(e);
    zoomAt(px, py, Math.pow(0.9989, e.deltaY * (e.deltaMode === 1 ? 16 : 1)));
  },
  { passive: false },
);

canvas.addEventListener("dblclick", (e) => {
  const [px, py] = local(e);
  zoomAt(px, py, 2);
});

$("mini").addEventListener("pointerdown", (e) => {
  const c = $("miniCanvas");
  const r = c.getBoundingClientRect();
  const s = Number(c.dataset.scale) || 1;
  centreOn((e.clientX - r.left) / s, (e.clientY - r.top) / s + state.lvl.top);
});

addEventListener("keydown", (e) => {
  if (e.target.matches("input, textarea")) return;
  const step = 120 / state.cam.z;
  const k = e.key;
  if (k === "ArrowLeft") state.cam.x -= step;
  else if (k === "ArrowRight") state.cam.x += step;
  else if (k === "ArrowUp") state.cam.y -= step;
  else if (k === "ArrowDown") state.cam.y += step;
  else if (k === "+" || k === "=") return zoomAt(state.view.w / 2, state.view.h / 2, 1.3);
  else if (k === "-" || k === "_") return zoomAt(state.view.w / 2, state.view.h / 2, 1 / 1.3);
  else if (k === "Escape") return emit("picked", null);
  else return;
  e.preventDefault();
  clampCam();
  draw();
  emit("view-changed");
});
