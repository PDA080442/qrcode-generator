import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { describe, it } from "vitest";

describe("engine loading", () => {
  it("imports Three and Pixi only through dynamic import()", () => {
    const main = readFileSync(new URL("./main.tsx", import.meta.url), "utf8");
    const app = readFileSync(new URL("./App.tsx", import.meta.url), "utf8");
    const loader = readFileSync(
      new URL("./engines/load.ts", import.meta.url),
      "utf8",
    );
    const screens = readFileSync(
      new URL("./design/screens.tsx", import.meta.url),
      "utf8",
    );
    assert.equal(main.includes("engines/three"), false);
    assert.equal(main.includes("engines/pixi"), false);
    assert.equal(app.includes('from "./engines/three"'), false);
    assert.equal(screens.includes('from "three"'), false);
    assert.equal(screens.includes('from "pixi.js"'), false);
    assert.equal(screens.includes("engines/load"), false);
    assert.match(loader, /import\(\s*["']\.\/three["']\s*\)/);
    assert.match(loader, /import\(\s*["']\.\/pixi["']\s*\)/);
    const editor = readFileSync(
      new URL("./design/Editor.tsx", import.meta.url),
      "utf8",
    );
    const panel = readFileSync(
      new URL("./design/StudioPanel.tsx", import.meta.url),
      "utf8",
    );
    for (const source of [editor, panel]) {
      assert.equal(source.includes('from "three"'), false);
      assert.equal(source.includes('from "pixi.js"'), false);
    }
    assert.equal(editor.includes("engines/load"), false);
    assert.match(panel, /from "\.\.\/engines\/load"/);
  });
});
