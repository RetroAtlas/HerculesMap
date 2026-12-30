import { el } from "./dom.js";

export function swatch(group) {
  const sw = el("span", group.unseen ? "sw hollow" : "sw");
  sw.style.color = group.colour;
  return sw;
}
