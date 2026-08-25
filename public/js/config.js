export const STRIP = 1024; // world px per artwork strip; the builder's own unit
export const TILE = 64; // world px per grid cell
export const MIN_Z = 0.02;
export const MAX_Z = 4;

// Object kinds are numbered by the game and it names none of them, so a kind's
// colour is derived from its number: stable across levels and sessions without
// a table to maintain. annotations.json supplies names where they are known.
export function kindColour(k) {
  const h = (k * 47) % 360;
  const s = 55 + ((k * 29) % 25);
  const l = 52 + ((k * 13) % 18);
  return `hsl(${h} ${s}% ${l}%)`;
}

export const STORE = "hercmap.v1";
