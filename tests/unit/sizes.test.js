import { test } from "node:test";
import assert from "node:assert/strict";
import { globSync, readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";

const root = fileURLToPath(new URL("../../", import.meta.url));

// A file is read whole, so each kind stays under a size.
const CAPS = {
  "public/**/*.{js,css}": 800,
  "tests/**/*.js": 1000,
  "tools/**/*.{js,mjs,py}": 1000,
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
