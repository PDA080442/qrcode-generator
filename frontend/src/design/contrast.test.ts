import assert from "node:assert/strict";
import { describe, it } from "vitest";
import { contrastRatio } from "./contrast";
import { CONTRAST_PAIRS } from "./tokens";

describe("blueprint contrast", () => {
  it("meets the WCAG pairs recorded for each theme", () => {
    for (const pair of CONTRAST_PAIRS) {
      const ratio = contrastRatio(pair.foreground, pair.background);
      assert.ok(
        ratio + 0.01 >= pair.minimum,
        `${pair.name} is ${ratio.toFixed(2)}`,
      );
    }
    const danger = CONTRAST_PAIRS.find(
      (pair) => pair.name === "blueprint danger large",
    );
    assert.ok(danger);
    assert.ok(contrastRatio(danger.foreground, danger.background) < 4.5);
  });
});
