import { test } from "node:test";
import assert from "node:assert/strict";
import { existsSync, globSync, readFileSync } from "node:fs";
import { dirname, join, normalize } from "node:path";
import { fileURLToPath } from "node:url";
import { answers, groups, setAnnotations } from "../../public/js/data.js";

const site = fileURLToPath(new URL("../../public/", import.meta.url));
const read = (path) => readFileSync(join(site, path), "utf8");
const modules = globSync("js/**/*.js", { cwd: site });
const imports = new Map(
  modules.map((path) => [
    path,
    [...read(path).matchAll(/^import\s(?:[^"']*?from\s)?["'](\.[^"']+)["']/gms)].map((found) =>
      normalize(join(dirname(path), found[1])),
    ),
  ]),
);

test("the viewer's imports resolve, run one way and are all reached from the boot", () => {
  const done = new Set();
  const visit = (path, trail) => {
    assert.ok(!trail.includes(path), `a cycle: ${[...trail, path].join(" > ")}`);
    if (done.has(path)) return;
    assert.ok(imports.has(path), `${trail.at(-1)} imports ${path}, which is not there`);
    for (const next of imports.get(path)) visit(next, [...trail, path]);
    done.add(path);
  };
  visit("js/main.js", []);
  assert.deepEqual([...done].toSorted(), modules.toSorted());
});

test("every name a module imports is one its source exports", () => {
  const missing = [];
  for (const path of modules)
    for (const [, names, from] of read(path).matchAll(
      /^import\s*\{([^}]*)\}\s*from\s*["'](\.[^"']+)["']/gm,
    )) {
      const source = read(join(dirname(path), from));
      for (const name of names.split(",").map((part) => part.trim().split(/\s+as\s+/)[0]))
        if (
          name &&
          !new RegExp(
            `^export (?:async )?(?:const|let|function\\*?|class) ${name.replace("$", "\\$")}(?![\\w$])`,
            "m",
          ).test(source)
        )
          missing.push(`${path}: ${name} from ${from}`);
    }
  assert.deepEqual(missing, []);
});

test("every file the page links is served", () => {
  const linked = [
    ...read("index.html").matchAll(/\b(?:href|src)="(?!https?:|mailto:|#|data:)([^"?#]+)/g),
  ];
  assert.ok(linked.length > 0);
  for (const [, path] of linked) assert.ok(existsSync(join(site, path)), `${path} is not there`);
});

test("no address stands whole in the source, out of reach of scrapers", () => {
  for (const path of ["index.html", ...modules])
    assert.doesNotMatch(read(path), /[\w.+-]+@[\w-]+\.[a-z]{2,}/i, path);
});

const { levels } = JSON.parse(read("map_data_herc.json"));

test("every level's artwork is served, and no other picture", () => {
  const pictures = levels.flatMap(({ short, strips, back }) => {
    const skies = back ? new Set([0, ...back.turns.map(([, n]) => n)]) : [];
    return ["ov", ...Array(strips).keys(), ...[...skies].map((n) => `back${n}`)].map((name) =>
      join("tiles", "herc", short, `${name}.png`),
    );
  });
  assert.deepEqual(globSync("tiles/**/*.*", { cwd: site }).toSorted(), pictures.toSorted());
});

test("every object stands on its level's picture, in one of its layers", () => {
  for (const { short, w, h, top, layers, objects } of levels)
    for (const { x, y, l } of objects)
      assert.ok(x >= 0 && x <= w && y >= top && y <= top + h && l < layers, `${short} ${x},${y}`);
});

test("the list has every kind a level places once, and a row for each name", () => {
  setAnnotations(JSON.parse(read("annotations.json")));
  for (const lvl of levels) {
    const rows = groups(lvl);
    const listed = rows.flatMap(({ kinds }) => kinds).toSorted((a, b) => a - b);
    assert.deepEqual(listed, Object.keys(lvl.kinds).map(Number), lvl.short);
    assert.equal(new Set(rows.map(({ name }) => name)).size, rows.length, lvl.short);
  }
});

test("a name answers to any part of it, and to the starts of its words in any order", () => {
  for (const [name, typed] of [
    ["Mystery Password Vase", "word va"],
    ["Mystery Password Vase", "vase password"],
    ["Mystery Password Vase", "vase  mys"],
    ["Drop-in Dummy", "drop in dummy"],
  ])
    assert.ok(answers(name, typed), `${name}: ${typed}`);
  for (const [name, typed] of [
    ["Letter H", "letter e"],
    ["Mystery Password Vase", "vase harpy"],
    ["Mystery Password Vase", "("],
  ])
    assert.ok(!answers(name, typed), `${name}: ${typed}`);
});

test("every curated kind is one the level places", () => {
  const { kinds } = JSON.parse(read("annotations.json"));
  for (const { short, kinds: placed } of levels)
    for (const kind of Object.keys(kinds[short] ?? {}))
      assert.ok(kind in placed, `${short} ${kind}`);
});
