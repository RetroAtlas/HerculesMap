import { STRIP } from "./config.js";
import { strip, overview, ready } from "./tiles.js";
import { drawBackdrop } from "./backdrop.js";

// A crop of the level artwork around a point, drawn from the strips already in
// the tile cache. The game names none of its objects, so what an object sits on
// top of is the only evidence a reader has for what it is.
export function drawThumb(canvas, lvl, x, y, span = 128, zoom = 1) {
  const ctx = canvas.getContext("2d");
  const w = canvas.width,
    h = canvas.height;
  ctx.fillStyle = "#0b0e13";
  ctx.fillRect(0, 0, w, h);
  const scale = (w / span) * zoom;
  const x0 = x - w / 2 / scale;
  const y0 = y - h / 2 / scale;
  drawBackdrop(ctx, lvl, -x0 * scale, -y0 * scale, scale);

  const ov = overview(lvl);
  let drew = false;
  const lo = Math.max(0, Math.floor(x0 / STRIP));
  const hi = Math.min(lvl.strips - 1, Math.floor((x0 + w / scale) / STRIP));
  for (let k = lo; k <= hi; k++) {
    const img = strip(lvl, k);
    if (!ready(img)) continue;
    ctx.drawImage(
      img,
      (k * STRIP - x0) * scale,
      (lvl.top - y0) * scale,
      img.naturalWidth * scale,
      img.naturalHeight * scale,
    );
    drew = true;
  }
  if (!drew && ready(ov)) {
    ctx.imageSmoothingEnabled = true;
    ctx.drawImage(ov, -x0 * scale, (lvl.top - y0) * scale, lvl.w * scale, lvl.h * scale);
  }
  return drew;
}

export function crosshair(canvas, colour) {
  const ctx = canvas.getContext("2d");
  const cx = canvas.width / 2,
    cy = canvas.height / 2;
  ctx.save();
  ctx.strokeStyle = colour;
  ctx.lineWidth = 1.5;
  ctx.beginPath();
  ctx.arc(cx, cy, 6, 0, Math.PI * 2);
  ctx.moveTo(cx - 11, cy);
  ctx.lineTo(cx - 8, cy);
  ctx.moveTo(cx + 8, cy);
  ctx.lineTo(cx + 11, cy);
  ctx.moveTo(cx, cy - 11);
  ctx.lineTo(cx, cy - 8);
  ctx.moveTo(cx, cy + 8);
  ctx.lineTo(cx, cy + 11);
  ctx.stroke();
  ctx.restore();
}
