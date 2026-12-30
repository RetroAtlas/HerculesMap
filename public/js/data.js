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
export function kindName(levelId, kind) {
  const perLevel = names[`L${levelId}`];
  return (perLevel && perLevel[kind]) || (names.any && names.any[kind]) || null;
}
export const kindLabel = (levelId, kind) => kindName(levelId, kind) || `Kind ${kind}`;

// Whether the game draws nothing where a kind of a level stands.
export const isUnseen = (lvl, kind) => lvl.unseen.includes(kind);
