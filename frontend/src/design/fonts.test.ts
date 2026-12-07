import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { describe, it } from "vitest";

const SAMPLE = "Съешь ещё этих мягких французских булок, да выпей чаю";

function covers(rangeList: string, codePoint: number): boolean {
  return rangeList.split(",").some((part) => {
    const body = part.trim().replace("U+", "");
    if (body.includes("-")) {
      const [start, end] = body
        .split("-")
        .map((item) => Number.parseInt(item, 16));
      return codePoint >= start && codePoint <= end;
    }
    return codePoint === Number.parseInt(body, 16);
  });
}

describe("self-hosted Cyrillic fonts", () => {
  it("covers a real Russian sentence in the cyrillic unicode range", () => {
    const css = readFileSync(
      new URL("../../../backend/static/fonts.css", import.meta.url),
      "utf8",
    );
    const range = css.match(/unicode-range:\s*(U\+0301,\s*U\+0400-045F[^;]+);/);
    assert.ok(range);
    for (const char of SAMPLE) {
      if (char === " " || char === ",") {
        continue;
      }
      assert.ok(covers(range[1], char.codePointAt(0) ?? 0), char);
    }
    assert.match(css, /tektur-cyrillic-500-normal\.woff2/);
    assert.match(css, /ibm-plex-sans-cyrillic-400-normal\.woff2/);
    assert.match(css, /ibm-plex-mono-cyrillic-400-normal\.woff2/);
    assert.equal(css.includes("fonts.gstatic.com"), false);
    assert.equal(css.includes("fonts.googleapis.com"), false);
  });
});
