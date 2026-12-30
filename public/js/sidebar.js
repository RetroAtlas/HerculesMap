import { $, el, emit, on } from "./dom.js";
import { kindColour, STORE } from "./config.js";
import { state } from "./state.js";
import { isUnseen, kindLabel } from "./data.js";
import { draw, draw as redrawMap } from "./render.js";
import { centreOn } from "./interaction.js";
import { swatch } from "./swatch.js";
import { drawThumb, crosshair } from "./thumb.js";
import { setTileListener } from "./tiles.js";

export function buildLevels() {
  const box = $("levels");
  box.textContent = "";
  for (const lvl of state.data.levels) {
    const b = el("button", "lvl");
    b.setAttribute("role", "listitem");
    b.append(el("span", null, lvl.name), el("small", null, `${lvl.objects.length}`));
    b.addEventListener("click", () => emit("select-level", lvl.id));
    b.dataset.lvl = lvl.id;
    box.append(b);
  }
  for (const u of state.data.unplayable || []) {
    const b = el("button", "lvl off");
    b.disabled = true;
    b.title = "A 3D level, not on this map";
    b.append(el("span", null, u.name), el("small", null, "3D"));
    box.append(b);
  }
}

export function markLevel(id) {
  for (const b of $("levels").children) {
    if (b.dataset.lvl !== undefined) b.setAttribute("aria-current", String(+b.dataset.lvl === id));
  }
}

export function buildLayers() {
  const box = $("layers");
  box.textContent = "";
  const lvl = state.lvl;
  if (!lvl) return;
  for (let i = 0; i < lvl.layers; i++) {
    const lab = el("label");
    const cb = el("input");
    cb.type = "checkbox";
    cb.checked = !state.hiddenLayers.has(i);
    cb.addEventListener("change", () => {
      cb.checked ? state.hiddenLayers.delete(i) : state.hiddenLayers.add(i);
      save();
      draw();
    });
    const n = lvl.objects.filter((o) => o.l === i).length;
    lab.append(cb, document.createTextNode(` Layer ${i} `), el("small", null, `(${n})`));
    box.append(lab);
  }
}

export function buildKinds() {
  const box = $("kinds");
  box.textContent = "";
  const lvl = state.lvl;
  if (!lvl) return;
  const hollow = ([k]) => isUnseen(lvl, Number(k));
  const entries = Object.entries(lvl.kinds).sort(
    (a, b) => hollow(a) - hollow(b) || b[1] - a[1] || a[0] - b[0],
  );
  if (!entries.length) {
    box.append(el("p", null, "This level places no objects."));
    return;
  }
  const firstHollow = entries.find(hollow);
  for (const entry of entries) {
    const [k, n] = entry;
    if (entry === firstHollow) box.append(el("h3", null, "Invisible in the game"));
    const kind = Number(k);
    const b = el("button", "kind");
    b.append(
      swatch(lvl, kind),
      el("span", null, kindLabel(lvl.id, kind)),
      el("span", "n", String(n)),
    );
    b.title = "Click to toggle, shift-click to isolate";
    b.addEventListener("click", (e) => {
      if (e.shiftKey) {
        const only = state.hiddenKinds.size !== entries.length - 1 || state.hiddenKinds.has(kind);
        state.hiddenKinds = new Set(
          only ? entries.map(([x]) => Number(x)).filter((x) => x !== kind) : [],
        );
      } else {
        state.hiddenKinds.has(kind) ? state.hiddenKinds.delete(kind) : state.hiddenKinds.add(kind);
      }
      buildKinds();
      save();
      draw();
    });
    if (state.hiddenKinds.has(kind)) b.classList.add("muted");
    box.append(b);
  }
}

export function showDetail(o) {
  const box = $("detail");
  if (!o) {
    box.hidden = true;
    return;
  }
  const lvl = state.lvl;
  const body = $("detailBody");
  body.textContent = "";
  body.append(el("h3", null, kindLabel(lvl.id, o.k)));
  if (isUnseen(lvl, o.k)) body.append(el("p", null, "Invisible in the game."));
  const thumb = el("canvas", "thumb");
  thumb.width = 266;
  thumb.height = 110;
  body.append(thumb);
  paintThumb(thumb, lvl, o);
  const dl = el("dl");
  const rows = [
    ["Kind", String(o.k)],
    ["Position", `${o.x}, ${o.y}`],
    ["Cell", o.c.join(", ")],
    ["Layer", String(o.l)],
    ["Level", lvl.name],
  ];
  for (const [k, v] of rows) dl.append(el("dt", null, k), el("dd", null, v));
  body.append(dl);
  // Stepping the instances of a kind is what makes one findable: a level
  // places a hundred of some of them and nothing else distinguishes one.
  const same = lvl.objects.filter((x) => x.k === o.k).sort((a, b) => a.x - b.x || a.y - b.y);
  const at = same.indexOf(o);
  const nav = el("div", "nav");
  const step = (d) => {
    const next = same[(at + d + same.length) % same.length];
    emit("picked", next);
    centreOn(next.x, next.y, Math.max(state.cam.z, 0.8));
  };
  const prev = el("button", "icon", "\u25c0");
  prev.title = "Previous of this kind";
  prev.addEventListener("click", () => step(-1));
  const next = el("button", "icon", "\u25b6");
  next.title = "Next of this kind";
  next.addEventListener("click", () => step(1));
  const go = el("button", "icon", "\u2316");
  go.title = "Centre on this object";
  go.addEventListener("click", () => centreOn(o.x, o.y, Math.max(state.cam.z, 1)));
  nav.append(prev, el("span", "count", `${at + 1} of ${same.length}`), next, go);
  if (same.length < 2) {
    prev.disabled = next.disabled = true;
  }
  body.append(nav);
  box.hidden = false;
}

let pending = null;
function paintThumb(canvas, lvl, o) {
  pending = () => {
    drawThumb(canvas, lvl, o.x, o.y, 200);
    crosshair(canvas, kindColour(o.k));
  };
  pending();
}
// strips arrive asynchronously, so redraw the crop when one lands
setTileListener(() => {
  redrawMap();
  if (pending) pending();
});

function save() {
  try {
    localStorage.setItem(
      STORE,
      JSON.stringify({
        show: state.show,
        hiddenLayers: [...state.hiddenLayers],
        hiddenKinds: [...state.hiddenKinds],
        sidebar: document.body.classList.contains("sidebar-open"),
      }),
    );
  } catch {
    // storage can be refused, and the choices then last the visit
  }
}

export function restore() {
  let s = null;
  try {
    s = JSON.parse(localStorage.getItem(STORE) || "null");
  } catch {
    // storage can be refused, and the choices then last the visit
  }
  if (!s) return;
  Object.assign(state.show, s.show || {});
  state.hiddenLayers = new Set(s.hiddenLayers || []);
  state.hiddenKinds = new Set(s.hiddenKinds || []);
  if (s.sidebar === false) document.body.classList.remove("sidebar-open");
}

for (const [id, key] of [
  ["showObjects", "objects"],
  ["showUnseen", "unseen"],
  ["showBackdrop", "backdrop"],
  ["showGrid", "grid"],
  ["showLabels", "labels"],
]) {
  $(id).addEventListener("change", (e) => {
    state.show[key] = e.target.checked;
    save();
    draw();
  });
}

$("menuBtn").addEventListener("click", () => {
  const open = document.body.classList.toggle("sidebar-open");
  $("menuBtn").setAttribute("aria-expanded", String(open));
  save();
  emit("resize-needed");
});

$("detailClose").addEventListener("click", () => emit("picked", null));

on("picked", (o) => {
  state.selected = o;
  showDetail(o);
  draw();
});
