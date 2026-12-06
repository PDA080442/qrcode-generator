import { readFileSync } from "node:fs";
import { describe, expect, it } from "vitest";
import { encodeMatrix } from "./matrix";
import { assess, type LabReport } from "./lab";

const fixtures = JSON.parse(
  readFileSync(
    new URL("../../../shared/qr-lab-fixtures.json", import.meta.url),
    "utf8",
  ),
) as {
  cases: Array<{
    name: string;
    text: string;
    ecc: "L" | "M" | "Q" | "H";
    logo: boolean;
    style: {
      foreground: string;
      background: string;
      gradientTo: string | null;
      logoScale: number;
      transparent: boolean;
    };
    print: { distanceMm?: number; sideMm?: number };
    report: LabReport;
  }>;
};

describe("laboratory fixtures", () => {
  it.each(fixtures.cases.map((item) => [item.name, item] as const))(
    "%s matches the shared score",
    (_name, item) => {
      const matrix = encodeMatrix(item.text, item.ecc, item.logo);
      const report = assess(matrix, item.style, item.print);
      expect(report).toEqual(item.report);
    },
  );

  it("flags low contrast, a large logo, and a tiny module", () => {
    const text = "https://example.com";
    const plain = {
      foreground: "#000000",
      background: "#ffffff",
      gradientTo: null,
      logoScale: 0,
      transparent: false,
    };
    const weak = assess(encodeMatrix(text), {
      ...plain,
      foreground: "#999999",
    });
    expect(weak.reasons).toContain("contrast");
    expect(weak.printAllowed).toBe(false);
    expect(weak.downloadAllowed).toBe(true);
    const huge = assess(encodeMatrix(text, "M", true), {
      ...plain,
      logoScale: 0.6,
    });
    expect(huge.reasons).toContain("logo");
    expect(huge.score).toBeLessThan(90);
    const tiny = assess(encodeMatrix(text), plain, {
      distanceMm: 300,
      sideMm: 8,
    });
    expect(tiny.reasons).toContain("module");
    expect(tiny.moduleMm).toBeLessThan(0.4);
  });
});
