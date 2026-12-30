import { $ } from "./dom.js";
import { STRIP, TILE, kindColour } from "./config.js";
import { state, sx, sy, wx, wy } from "./state.js";
import { isUnseen, kindLabel } from "./data.js";
import { overview, strip, stripsFor, ready } from "./tiles.js";
import { drawBackdrop } from "./backdrop.js";

const canvas = $("map");
const ctx = canvas.getContext("2d", { alpha: false });
const mini = $("miniCanvas");
const mctx = mini.getContext("2d");

export function resize() {
  const dpr = Math.min(devicePixelRatio || 1, 2);
  const r = canvas.getBoundingClientRect();
  state.view.w = r.width;
  state.view.h = r.height;
  canvas.width = Math.round(r.width * dpr);
  canvas.height = Math.round(r.height * dpr);
  ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
  draw();
}

let queued = false;
export function draw() {
  if (queued) return;
  queued = true;
  requestAnimationFrame(() => {
    queued = false;
    paint();
  });
}

function paint() {
  const { w, h } = state.view;
  ctx.fillStyle = "#0d1015";
  ctx.fillRect(0, 0, w, h);
  const lvl = state.lvl;
  if (!lvl) return;

  const x0 = wx(0),
    x1 = wx(w),
    y0 = wy(0),
    y1 = wy(h);
  drawBackdrop(ctx, lvl, sx(0), sy(0), state.cam.z);
  ctx.imageSmoothingEnabled = state.cam.z < 1;

  const ov = overview(lvl);
  const detail = state.cam.z > 1 / lvl.ov;
  const want = detail ? stripsFor(lvl, x0, x1) : [];
  // The downscaled level stands in below 1:8, and above it only while a strip
  // in view is still decoding: panning then shows something blurry rather than
  // a hole, and nothing blurry survives once the strips arrive.
  if (ready(ov) && (!detail || want.some((k) => !ready(strip(lvl, k))))) {
    ctx.drawImage(ov, sx(0), sy(lvl.top), lvl.w * state.cam.z, lvl.h * state.cam.z);
  }
  for (const k of want) {
    const img = strip(lvl, k);
    if (!ready(img)) continue;
    ctx.drawImage(
      img,
      sx(k * STRIP),
      sy(lvl.top),
      img.naturalWidth * state.cam.z,
      img.naturalHeight * state.cam.z,
    );
  }

  if (state.show.grid && state.cam.z > 0.25) grid(x0, x1, y0, y1);
  if (state.show.objects) objects();
  bounds(lvl);
  drawMini(lvl);
  hud();
}

function grid(x0, x1, y0, y1) {
  ctx.save();
  ctx.strokeStyle = "rgba(120,160,200,.16)";
  ctx.lineWidth = 1;
  ctx.beginPath();
  for (let x = Math.floor(x0 / TILE) * TILE; x < x1; x += TILE) {
    ctx.moveTo(Math.round(sx(x)) + 0.5, 0);
    ctx.lineTo(Math.round(sx(x)) + 0.5, state.view.h);
  }
  // a row of cells reaches half a cell above and below its own line
  for (let y = (Math.floor(y0 / TILE) - 0.5) * TILE; y < y1; y += TILE) {
    ctx.moveTo(0, Math.round(sy(y)) + 0.5);
    ctx.lineTo(state.view.w, Math.round(sy(y)) + 0.5);
  }
  ctx.stroke();
  ctx.restore();
}

function bounds(lvl) {
  ctx.save();
  ctx.strokeStyle = "rgba(232,196,106,.35)";
  ctx.lineWidth = 1;
  ctx.strokeRect(sx(0) + 0.5, sy(lvl.top) + 0.5, lvl.w * state.cam.z, lvl.h * state.cam.z);
  ctx.restore();
}

export function visibleObjects() {
  const lvl = state.lvl;
  if (!lvl) return [];
  return lvl.objects.filter(
    (o) =>
      !state.hiddenLayers.has(o.l) &&
      !state.hiddenKinds.has(o.k) &&
      (state.show.unseen || o === state.selected || !isUnseen(lvl, o.k)),
  );
}

function objects() {
  const lvl = state.lvl;
  const r = Math.max(3.5, Math.min(9, 4 * Math.sqrt(state.cam.z * 4)));
  ctx.save();
  for (const o of visibleObjects()) {
    const px = sx(o.x),
      py = sy(o.y);
    if (px < -20 || py < -20 || px > state.view.w + 20 || py > state.view.h + 20) continue;
    const sel = state.selected === o,
      hov = state.hover === o,
      hollow = isUnseen(lvl, o.k);
    ctx.beginPath();
    ctx.moveTo(px, py - r);
    ctx.lineTo(px + r, py);
    ctx.lineTo(px, py + r);
    ctx.lineTo(px - r, py);
    ctx.closePath();
    ctx.fillStyle = hollow ? "rgba(13,16,21,.6)" : kindColour(o.k);
    ctx.globalAlpha = sel || hov ? 1 : 0.88;
    ctx.fill();
    ctx.strokeStyle = sel ? "#fff" : hollow ? kindColour(o.k) : "rgba(0,0,0,.65)";
    ctx.lineWidth = sel ? 2 : hollow ? 1.5 : 1;
    ctx.stroke();
    ctx.globalAlpha = 1;
    if (state.show.labels && state.cam.z > 0.35) {
      ctx.font = "10px ui-sans-serif, system-ui, sans-serif";
      const t = kindLabel(lvl.id, o.k);
      ctx.fillStyle = "rgba(0,0,0,.7)";
      ctx.fillText(t, px + r + 2, py + 3.5);
      ctx.fillStyle = "#dfe6f0";
      ctx.fillText(t, px + r + 1, py + 3);
    }
  }
  ctx.restore();
}

function drawMini(lvl) {
  const maxW = Math.min(300, innerWidth * 0.42);
  const s = Math.min(maxW / lvl.w, 70 / lvl.h);
  const w = Math.max(40, Math.round(lvl.w * s));
  const h = Math.max(12, Math.round(lvl.h * s));
  if (mini.width !== w || mini.height !== h) {
    mini.width = w;
    mini.height = h;
  }
  mctx.fillStyle = "#0d1015";
  mctx.fillRect(0, 0, w, h);
  drawBackdrop(mctx, lvl, 0, -lvl.top * s, s);
  const ov = overview(lvl);
  if (ready(ov)) mctx.drawImage(ov, 0, 0, w, h);
  mctx.strokeStyle = "#e8c46a";
  mctx.lineWidth = 1;
  const vw = (state.view.w / state.cam.z) * s,
    vh = (state.view.h / state.cam.z) * s;
  const vx = wx(0) * s,
    vy = (wy(0) - lvl.top) * s;
  mctx.strokeRect(vx + 0.5, vy + 0.5, Math.max(2, vw), Math.max(2, vh));
  mini.dataset.scale = s;
}

function hud() {
  $("coords").textContent =
    `${Math.round(wx(state.view.w / 2))}, ${Math.round(wy(state.view.h / 2))}`;
  $("zoomLabel").textContent = `${(state.cam.z * 100).toFixed(0)}%`;
}
