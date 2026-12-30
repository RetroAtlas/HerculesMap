import { test } from "node:test";
import assert from "node:assert/strict";
import { globSync, readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { files } from "../../tools/prose.js";

const root = fileURLToPath(new URL("../../", import.meta.url));

// A file is read whole, so each kind stays under a size.
const CAPS = {
  "public/**/*.{js,css}": 800,
  "tests/**/*.js": 1000,
  "tools/**/*.{js,mjs,py}": 1000,
};

// The commit that outgrows a row raises it, so that a doc's growth shows in the diff.
const WORDS = {
  "CLAUDE.md": 1000,
  "README.md": 1000,
  "docs/drawing.md": 2000,
  "docs/level-format.md": 4000,
  "docs/objects.md": 1000,
};

test("every module, partial, test and tool is short enough to read whole", () => {
  const over = [];
  for (const [kind, cap] of Object.entries(CAPS))
    for (const path of globSync(kind, { cwd: root })) {
      const lines = readFileSync(root + path, "utf8").split("\n").length - 1;
      if (lines > cap)
        over.push(`${path}: ${lines} lines, over ${cap}; split it, a subject to a file`);
    }
  assert.deepEqual(over, []);
});

test("every doc stands in the table of words, at the next thousand above its size", () => {
  const docs = files().filter((path) => !path.startsWith("backlog/"));
  const wrong = Object.keys(WORDS)
    .filter((path) => !docs.includes(path))
    .map((path) => `${path}: gone; take out its row`);
  for (const path of docs) {
    const words = readFileSync(root + path, "utf8")
      .split(/\s+/)
      .filter(Boolean).length;
    const row = WORDS[path];
    const next = Math.floor(words / 1000) * 1000 + 1000;
    if (words >= row)
      wrong.push(
        `${path}: ${words} words, not under its ${row}; cut first, and raise the row to ${next} only for what belongs in it`,
      );
    else if (row !== next) wrong.push(`${path}: ${words} words; write its row as ${next}`);
  }
  assert.deepEqual(wrong, []);
});
