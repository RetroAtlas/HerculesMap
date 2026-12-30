import { el } from "./dom.js";
import { kindColour } from "./config.js";
import { isUnseen } from "./data.js";

export function swatch(lvl, kind) {
  const sw = el("span", isUnseen(lvl, kind) ? "sw hollow" : "sw");
  sw.style.color = kindColour(kind);
  return sw;
}
