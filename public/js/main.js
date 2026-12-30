import { $, on } from "./dom.js";
import { state } from "./state.js";
import { loadJson, setAnnotations } from "./data.js";
import { resize } from "./render.js";
import { buildLevels, coversMap, restore } from "./sidebar.js";
import { applyHash, selectLevel } from "./navigate.js";
import "./interaction.js";
import "./search.js";

// On a narrow screen the sidebar overlays the map rather than sitting beside
// it, so opening it by default would hide what the visitor came for.
if (!coversMap()) document.body.classList.add("sidebar-open");
restore();
for (const [id, key] of [
  ["showObjects", "objects"],
  ["showUnseen", "unseen"],
  ["showBackdrop", "backdrop"],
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
      $("crumb").textContent = "The map did not load. Reload the page to try again.";
      return;
    }
    setAnnotations(ann);
    state.data = data;
    const mapped = data.levels.length;
    const unmapped = data.unplayable.length;
    $("about").innerHTML =
      `${mapped} of the ${mapped + unmapped} levels of <em>${data.game}</em>, ${data.platform}, ` +
      `read straight off the disc. The other ${unmapped} are 3D and not mapped. ` +
      `Playroom and Nessus Battle are on the disc, but the game never opens them. ` +
      `Names come from the game, its manual and the film where those have one, and the rest ` +
      `are plain descriptions. A hollow diamond is something the game never shows.`;
    buildLevels();
    resize();
    if (!applyHash()) selectLevel(data.levels[0].id);
  },
);
