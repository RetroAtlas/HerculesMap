import { state } from "./state.js";
import { backdrop, ready } from "./tiles.js";

const TURN = 320; // how much of the map one sky takes to turn into the next
const SLICES = 20;

// The picture behind a level, side by side with itself all along it. `x` and `y`
// are where the map's own corner falls on the canvas, `scale` its pixels to a map pixel.
export function drawBackdrop(ctx, lvl, x, y, scale) {
  const { back } = lvl;
  if (!back || !state.show.backdrop) return;
  const end = lvl.top + lvl.h;
  const foot = Math.min(end, back.y + back.h * back.by);
  const fill = (style, x0, x1, y0, y1) => {
    const left = Math.round(x + x0 * scale);
    ctx.fillStyle = style;
    ctx.fillRect(left, y + y0 * scale, Math.round(x + x1 * scale) - left, (y1 - y0) * scale);
  };

  ctx.save();
  fill(back.sky, 0, lvl.w, lvl.top, foot);
  fill(back.ground, 0, lvl.w, foot, end);
  ctx.imageSmoothingEnabled = true;
  const by = back.by * scale;
  const matrix = new DOMMatrix([by, 0, 0, by, x + back.x * scale, y + back.y * scale]);
  const skies = [[-TURN, 0], ...back.turns];
  skies.forEach(([from, n], i) => {
    const img = backdrop(lvl, n);
    if (!ready(img)) return;
    const pattern = ctx.createPattern(img, "repeat-x");
    pattern.setTransform(matrix);
    const until = i + 1 < skies.length ? skies[i + 1][0] + TURN : lvl.w;
    const top = Math.max(lvl.top, back.y);
    for (let s = 0; from >= 0 && s < SLICES; s++) {
      ctx.globalAlpha = (s + 0.5) / SLICES;
      fill(pattern, from + (TURN * s) / SLICES, from + (TURN * (s + 1)) / SLICES, top, foot);
    }
    ctx.globalAlpha = 1;
    fill(pattern, from + TURN, until, top, foot);
  });
  ctx.restore();
}
