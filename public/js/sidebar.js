import { $, el, emit, on } from "./dom.js";
import { STORE } from "./config.js";
import { state } from "./state.js";
import { groupOf, groups } from "./data.js";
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
    b.addEventListener("click", () => {
      uncoverMap();
      emit("select-level", lvl.id);
    });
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
  const rows = groups(lvl).sort(
    (a, b) => a.unseen - b.unseen || b.n - a.n || a.kinds[0] - b.kinds[0],
  );
  if (!rows.length) {
    box.append(el("p", null, "This level places no objects."));
    return;
  }
  const hidden = (row) => row.kinds.every((kind) => state.hiddenKinds.has(kind));
  const firstUnseen = rows.find((row) => row.unseen);
  for (const row of rows) {
    if (row === firstUnseen) box.append(el("h3", null, "Invisible in the game"));
    const b = el("button", "kind");
    b.append(swatch(row), el("span", null, row.name), el("span", "n", String(row.n)));
    b.title = "Click to toggle, shift-click to isolate";
    b.addEventListener("click", (e) => {
      if (e.shiftKey) {
        const others = rows.filter((other) => other !== row);
        const alone = !hidden(row) && others.every(hidden);
        state.hiddenKinds = new Set(alone ? [] : others.flatMap((other) => other.kinds));
      } else {
        const change = hidden(row) ? "delete" : "add";
        for (const kind of row.kinds) state.hiddenKinds[change](kind);
      }
      buildKinds();
      save();
      draw();
    });
    if (hidden(row)) b.classList.add("muted");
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
  const { name, unseen, kinds } = groupOf(lvl, o.k);
  const body = $("detailBody");
  body.textContent = "";
  body.append(el("h3", null, name));
  if (unseen) body.append(el("p", null, "Invisible in the game."));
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
  // Stepping the instances of a group is what makes one findable: a level
  // places a hundred of some of them and nothing else distinguishes one.
  const same = lvl.objects
    .filter((x) => kinds.includes(x.k))
    .sort((a, b) => a.x - b.x || a.y - b.y);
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
    crosshair(canvas, groupOf(lvl, o.k).colour);
  };
  pending();
}
// strips arrive asynchronously, so redraw the crop when one lands
setTileListener(() => {
  redrawMap();
  if (pending) pending();
});

function save() {
  if (state.lvl) state.hiddenByLevel[state.lvl.short] = [...state.hiddenKinds];
  try {
    localStorage.setItem(
      STORE,
      JSON.stringify({
        show: state.show,
        hiddenLayers: [...state.hiddenLayers],
        hiddenByLevel: state.hiddenByLevel,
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
  state.hiddenByLevel = s.hiddenByLevel || {};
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

export const coversMap = () => matchMedia("(max-width: 720px)").matches;

function showSidebar(open) {
  document.body.classList.toggle("sidebar-open", open);
  $("menuBtn").setAttribute("aria-expanded", String(open));
  emit("resize-needed");
}

// For whatever takes the visitor to a place, which the sidebar would hide.
export function uncoverMap() {
  if (coversMap()) showSidebar(false);
}

$("menuBtn").addEventListener("click", () => {
  showSidebar(!document.body.classList.contains("sidebar-open"));
  save();
});

$("detailClose").addEventListener("click", () => emit("picked", null));

on("picked", (o) => {
  state.selected = o;
  showDetail(o);
  draw();
});
