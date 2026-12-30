import { STRIP } from "./config.js";

const cache = new Map();
let onLoad = () => {};
export const setTileListener = (fn) => (onLoad = fn);

function get(src) {
  let img = cache.get(src);
  if (!img) {
    img = new Image();
    img.decoding = "async";
    img.src = src;
    img.addEventListener("load", () => onLoad());
    cache.set(src, img);
  }
  return img;
}

export const overview = (lvl) => get(`tiles/herc/${lvl.short}/ov.png`);
export const backdrop = (lvl, n) => get(`tiles/herc/${lvl.short}/back${n}.png`);
export const strip = (lvl, k) => get(`tiles/herc/${lvl.short}/${k}.png`);
export const stripsFor = (lvl, x0, x1) => {
  const lo = Math.max(0, Math.floor(x0 / STRIP));
  const hi = Math.min(lvl.strips - 1, Math.floor(x1 / STRIP));
  const out = [];
  for (let k = lo; k <= hi; k++) out.push(k);
  return out;
};
export const ready = (img) => img.complete && img.naturalWidth > 0;
