import { $, on, emit } from "./dom.js";
import { state } from "./state.js";
import { loadJson, setAnnotations } from "./data.js";
import { draw, resize } from "./render.js";
import { buildLevels, restore } from "./sidebar.js";
import { applyHash, selectLevel } from "./navigate.js";
import "./interaction.js";
import "./search.js";

// On a narrow screen the sidebar overlays the map rather than sitting beside
// it, so opening it by default would hide what the visitor came for.
if (innerWidth > 720) document.body.classList.add("sidebar-open");
restore();
for (const [id, key] of [
  ["showObjects", "objects"],
  ["showGrid", "grid"],
  ["showLabels", "labels"],
]) {
  $(id).checked = state.show[key];
}
$("menuBtn").setAttribute(
  "aria-expanded",
  String(document.body.classList.contains("sidebar-open")),
);
$("contact").href = `mailto:${["hello", "retroatlas.org"].join("@")}`;

addEventListener("resize", resize);
on("resize-needed", () => requestAnimationFrame(resize));

Promise.all([loadJson("map_data_herc.json"), loadJson("annotations.json", {})]).then(
  ([data, ann]) => {
    if (!data) {
      $("crumb").textContent = "map_data_herc.json failed to load";
      return;
    }
    setAnnotations(ann);
    state.data = data;
    $("about").innerHTML =
      `${data.levels.length} playable levels from <em>${data.game}</em>, ${data.platform}, ` +
      `read straight off the disc. Object kinds are the game's own numbers; ` +
      `names come from <code>annotations.json</code> as they are identified.`;
    buildLevels();
    resize();
    if (!applyHash()) selectLevel(data.levels[0].id);
  },
);
