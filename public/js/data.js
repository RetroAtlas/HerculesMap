import { kindColour } from "./config.js";

export async function loadJson(path, fallback = null) {
  try {
    const r = await fetch(path, { cache: "no-cache" });
    if (!r.ok) throw new Error(r.status);
    return await r.json();
  } catch {
    return fallback;
  }
}

let names = {};
export function setAnnotations(a) {
  names = (a && a.kinds) || {};
}

// A kind's curated name, if anyone has written one down. Per-level first, since
// the game reuses kind numbers for different things from level to level.
function kindName(levelId, kind) {
  const perLevel = names[`L${levelId}`];
  return (perLevel && perLevel[kind]) || (names.any && names.any[kind]) || null;
}

const known = new WeakMap();

// The kinds of a level by number, each as the group it is in: the game numbers
// some things more than once, so the kinds under one name make one group.
function byKind(lvl) {
  if (known.has(lvl)) return known.get(lvl);
  const byName = new Map();
  const kinds = new Map();
  for (const [key, n] of Object.entries(lvl.kinds)) {
    const kind = Number(key);
    const name = kindName(lvl.id, kind) || `Kind ${kind}`;
    const unseen = lvl.unseen.includes(kind);
    const id = `${name}/${unseen}`;
    if (!byName.has(id))
      byName.set(id, { name, unseen, colour: kindColour(kind), kinds: [], n: 0 });
    const group = byName.get(id);
    group.kinds.push(kind);
    group.n += n;
    kinds.set(kind, group);
  }
  known.set(lvl, kinds);
  return kinds;
}

export const groupOf = (lvl, kind) => byKind(lvl).get(kind);
export const groups = (lvl) => [...new Set(byKind(lvl).values())];
