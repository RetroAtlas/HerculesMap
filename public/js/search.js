import { $, el, emit } from "./dom.js";
import { state } from "./state.js";
import { isUnseen, kindLabel } from "./data.js";
import { swatch } from "./swatch.js";
import { centreOn } from "./interaction.js";

const input = $("search");
const box = $("results");
let rows = [];
let cursor = -1;

// "1200,340" jumps to a coordinate; anything else matches a kind by number, by
// curated name, or a level by name.
function query(q) {
  const out = [];
  const lvl = state.lvl;
  const coord = q.match(/^\s*(-?\d+)\s*[, ]\s*(-?\d+)\s*$/);
  if (coord && lvl) {
    out.push({ kind: "goto", x: +coord[1], y: +coord[2] });
  }
  const needle = q.trim().toLowerCase();
  if (!needle) return out;

  for (const L of state.data.levels) {
    if (L.name.toLowerCase().includes(needle) || L.short.toLowerCase() === needle) {
      out.push({ kind: "level", lvl: L });
    }
  }
  // a name typed in full comes first, and what the game never shows last
  const rank = (r) =>
    2 * isUnseen(r.lvl, r.k) + (kindLabel(r.lvl.id, r.k).toLowerCase() !== needle);
  const ranked = (list) => list.sort((a, b) => rank(a) - rank(b));
  if (lvl) {
    const asNum = /^\d+$/.test(needle) ? Number(needle) : null;
    const seen = new Map();
    for (const o of lvl.objects) {
      const label = kindLabel(lvl.id, o.k).toLowerCase();
      if (asNum !== null ? o.k === asNum : label.includes(needle)) {
        if (!seen.has(o.k)) seen.set(o.k, []);
        seen.get(o.k).push(o);
      }
    }
    out.push(...ranked([...seen].map(([k, list]) => ({ kind: "objects", k, list, lvl }))));
  }
  // objects in other levels, so a search finds things off the current map too
  const elsewhere = [];
  for (const L of state.data.levels) {
    if (L === lvl) continue;
    const asNum = /^\d+$/.test(needle) ? Number(needle) : null;
    for (const [k, n] of Object.entries(L.kinds)) {
      const kk = Number(k);
      const label = kindLabel(L.id, kk).toLowerCase();
      if (asNum !== null ? kk === asNum : label.includes(needle)) {
        elsewhere.push({ kind: "elsewhere", k: kk, n, lvl: L });
      }
    }
  }
  out.push(...ranked(elsewhere));
  return out.slice(0, 60);
}

function render(list) {
  box.textContent = "";
  rows = list;
  cursor = -1;
  if (!list.length) {
    box.append(el("div", "none", "Nothing matched."));
    box.hidden = false;
    return;
  }
  list.forEach((r, i) => {
    const row = el("div", "row");
    row.setAttribute("role", "option");
    row.dataset.i = i;
    if (r.kind === "goto") {
      row.append(el("span", null, `Go to ${r.x}, ${r.y}`), el("small", null, state.lvl.name));
    } else if (r.kind === "level") {
      row.append(
        el("span", null, r.lvl.name),
        el("small", null, `${r.lvl.objects.length} objects`),
      );
    } else if (r.kind === "objects") {
      row.append(
        swatch(r.lvl, r.k),
        el("span", null, kindLabel(r.lvl.id, r.k)),
        el("small", null, `${r.list.length} here`),
      );
    } else {
      row.append(
        swatch(r.lvl, r.k),
        el("span", null, `${kindLabel(r.lvl.id, r.k)}`),
        el("small", null, `${r.n} in ${r.lvl.name}`),
      );
    }
    row.addEventListener("click", () => choose(i));
    box.append(row);
  });
  box.hidden = false;
}

function choose(i) {
  const r = rows[i];
  if (!r) return;
  if (r.kind === "goto") centreOn(r.x, r.y, Math.max(state.cam.z, 1));
  else if (r.kind === "level") emit("select-level", r.lvl.id);
  else if (r.kind === "objects") {
    const o = r.list[0];
    emit("picked", o);
    centreOn(o.x, o.y, Math.max(state.cam.z, 0.8));
  } else {
    emit("select-level", r.lvl.id, () => {});
    setTimeout(() => {
      const o = state.lvl.objects.find((x) => x.k === r.k);
      if (o) {
        emit("picked", o);
        centreOn(o.x, o.y, Math.max(state.cam.z, 0.8));
      }
    }, 0);
  }
  close();
}

function close() {
  box.hidden = true;
  rows = [];
}

input.addEventListener("input", () => {
  const q = input.value;
  if (!q.trim()) return close();
  render(query(q));
});
input.addEventListener("focus", () => {
  if (input.value.trim()) render(query(input.value));
});
input.addEventListener("keydown", (e) => {
  if (e.key === "Escape") {
    input.value = "";
    close();
    input.blur();
  } else if (e.key === "Enter") {
    choose(cursor < 0 ? 0 : cursor);
  } else if (e.key === "ArrowDown" || e.key === "ArrowUp") {
    e.preventDefault();
    if (!rows.length) return;
    cursor = (cursor + (e.key === "ArrowDown" ? 1 : rows.length - 1)) % rows.length;
    for (const c of box.children) c.setAttribute("aria-selected", String(+c.dataset.i === cursor));
    box.children[cursor]?.scrollIntoView({ block: "nearest" });
  }
});
addEventListener("pointerdown", (e) => {
  if (!box.contains(e.target) && e.target !== input) close();
});
addEventListener("keydown", (e) => {
  if (e.key === "/" && !e.target.matches("input, textarea")) {
    e.preventDefault();
    input.focus();
    input.select();
  }
});
