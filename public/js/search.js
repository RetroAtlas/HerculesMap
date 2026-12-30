import { $, el, emit } from "./dom.js";
import { state } from "./state.js";
import { answers, groups } from "./data.js";
import { uncoverMap } from "./sidebar.js";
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
    if (answers(L.name, needle) || L.short.toLowerCase() === needle) {
      out.push({ kind: "level", lvl: L });
    }
  }
  const asNum = /^\d+$/.test(needle) ? Number(needle) : null;
  const matching = ({ name, kinds }) => {
    if (asNum !== null) return kinds.filter((k) => k === asNum);
    return answers(name, needle) ? kinds : [];
  };
  // a name typed in full comes first, then one with the words as typed, and what
  // the game never shows after the rest
  const rank = ({ group: { name, unseen } }) => {
    const n = name.toLowerCase();
    return 3 * unseen + (n === needle ? 0 : n.includes(needle) ? 1 : 2);
  };
  const found = (kind, levels) =>
    levels
      .flatMap((L) => groups(L).map((group) => ({ kind, lvl: L, group, kinds: matching(group) })))
      .filter((r) => r.kinds.length)
      .map((r) => ({ ...r, list: r.lvl.objects.filter((o) => r.kinds.includes(o.k)) }))
      .sort((a, b) => rank(a) - rank(b));
  if (lvl) out.push(...found("objects", [lvl]));
  // objects in other levels, so a search finds things off the current map too
  const others = state.data.levels.filter((L) => L !== lvl);
  out.push(...found("elsewhere", others));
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
        swatch(r.group),
        el("span", null, r.group.name),
        el("small", null, `${r.list.length} here`),
      );
    } else {
      row.append(
        swatch(r.group),
        el("span", null, r.group.name),
        el("small", null, `${r.list.length} in ${r.lvl.name}`),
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
  uncoverMap();
  if (r.kind === "goto") centreOn(r.x, r.y, Math.max(state.cam.z, 1));
  else if (r.kind === "level") emit("select-level", r.lvl.id);
  else if (r.kind === "objects") {
    const o = r.list[0];
    emit("picked", o);
    centreOn(o.x, o.y, Math.max(state.cam.z, 0.8));
  } else {
    emit("select-level", r.lvl.id, () => {});
    setTimeout(() => {
      const o = r.list[0];
      emit("picked", o);
      centreOn(o.x, o.y, Math.max(state.cam.z, 0.8));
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
