import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { broken, faults, files, mended, unbroken } from "../../tools/prose.js";

const root = new URL("../../", import.meta.url);

test("a line of prose ends with its sentence, and with each clause of a long one", () => {
  assert.deepEqual(broken("One `a. B` stop. Two, e.g. this [link](a.b). (Three.) Four"), [
    "One `a. B` stop.",
    "Two, e.g. this [link](a.b).",
    "(Three.)",
    "Four",
  ]);
  const clause = "word ".repeat(30).trim();
  assert.deepEqual(broken(`${clause}; ${clause}.`), [`${clause};`, `${clause}.`]);
  assert.deepEqual(broken("Short; still one line."), ["Short; still one line."]);
});

test("code, tables and headings keep their lines", () => {
  const kept =
    "# A title. Kept\n\n```\nOne. Two.\n```\n\n| a. B | c |\n| --- | --- |\n| One. Two. | d |\n";
  assert.equal(mended(kept), kept);
  assert.equal(mended("- One. Two.\n"), "- One.\n  Two.\n");
});

test("every document's prose breaks by sentence", () => {
  for (const path of files()) {
    const found = faults(readFileSync(new URL(path, root), "utf8"));
    assert.equal(found.length, 0, `${path}: ${found.join("\n")}\n\`node tools/prose.js\` mends it`);
  }
});

const LONGEST = 1000;

test("every paragraph and table row of the docs is short enough to make one point", () => {
  const long = files().flatMap((path) =>
    unbroken(readFileSync(new URL(path, root), "utf8"))
      .split("\n")
      .filter((whole) => whole.length > LONGEST)
      .map((whole) => `${path}: ${whole.slice(0, 60)} (${whole.length})`),
  );
  assert.deepEqual(long, [], "cut each where its sentences or clauses join, a point to each");
});
