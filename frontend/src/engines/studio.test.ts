import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import jsQR from "jsqr";
import { describe, it } from "vitest";
import { describeAnatomy } from "../qr/anatomy";
import { encodeMatrix } from "../qr/matrix";
import { provisional } from "../qr/provisional";
import { defaultStyle, svgMarkup } from "../qr/render";
import { qrcodegen } from "../qr/vendor/qrcodegen";
import { liveContexts } from "./budget";
import {
  darkCells,
  modulesEqual,
  neutralRaster,
  snapshotModules,
  toTextureData,
  visualFrames,
} from "./contract";
import {
  clampSimulator,
  frameDue,
  resolveQuality,
  scenePaused,
} from "./quality";
import { openTracked, openTrackedAsync } from "./session";

const ECC = {
  L: qrcodegen.QrCode.Ecc.LOW,
  M: qrcodegen.QrCode.Ecc.MEDIUM,
  Q: qrcodegen.QrCode.Ecc.QUARTILE,
  H: qrcodegen.QrCode.Ecc.HIGH,
} as const;

describe("matrix contract", () => {
  it("keeps the same bits through texture, frames, and a decoder raster", () => {
    const matrix = encodeMatrix("https://example.com");
    const before = snapshotModules(matrix.modules);
    const texture = toTextureData(matrix);
    const frames = visualFrames(matrix, 6);
    const raster = neutralRaster(matrix, 8);
    assert.equal(modulesEqual(before, matrix.modules), true);
    assert.equal(texture.width, matrix.size);
    assert.equal(texture.data.length, matrix.size * matrix.size * 4);
    assert.equal(darkCells(matrix).length > 0, true);
    assert.equal(frames.length, 6);
    assert.equal(frames[0].includes(0), true);
    assert.equal(
      frames[frames.length - 1].every((value) => value === 1),
      true,
    );
    const code = jsQR(raster.data, raster.width, raster.height);
    assert.equal(code?.data, "https://example.com");
    assert.equal(modulesEqual(before, matrix.modules), true);
  });

  it("builds the flat 2D path inside the provisional time guard", () => {
    const start = performance.now();
    const matrix = encodeMatrix("https://example.com");
    svgMarkup(matrix, defaultStyle(), provisional.previewPixels);
    const elapsed = performance.now() - start;
    if (provisional.editorInteractiveMs > 0) {
      assert.equal(elapsed < provisional.editorInteractiveMs, true);
    }
  });
});

describe("anatomy", () => {
  it("labels function patterns without writing the matrix", () => {
    const version1 = encodeMatrix("A", "L");
    assert.equal(version1.version, 1);
    const before = snapshotModules(version1.modules);
    const report = describeAnatomy(version1, 0);
    assert.equal(modulesEqual(before, version1.modules), true);
    assert.equal(report.counts.alignment, 0);
    assert.equal(report.counts.version, 0);
    assert.equal(report.counts.finder > 0, true);
    assert.equal(report.coveredCodewords, 0);
    assert.equal(report.band, "spare");
    const samples = [
      "A",
      "https://example.com/qr",
      "B".repeat(120),
      "C".repeat(400),
    ];
    for (const sample of samples) {
      const matrix = encodeMatrix(sample, "M");
      const snap = snapshotModules(matrix.modules);
      const anatomy = describeAnatomy(matrix, 0);
      const dataBits =
        qrcodegen.QrCode.getNumDataCodewords(matrix.version, ECC[matrix.ecc]) *
        8;
      const total = Object.values(anatomy.counts).reduce(
        (sum, count) => sum + count,
        0,
      );
      assert.equal(modulesEqual(snap, matrix.modules), true);
      assert.equal(anatomy.counts.data, dataBits);
      assert.equal(total, matrix.size * matrix.size);
      assert.equal(
        anatomy.counts.quiet,
        matrix.size * matrix.size - matrix.symbolSize * matrix.symbolSize,
      );
      if (matrix.version >= 7) {
        assert.equal(anatomy.counts.version, 36);
        assert.equal(anatomy.counts.alignment > 0, true);
      }
    }
    const covered = describeAnatomy(
      encodeMatrix("https://example.com", "H", true),
      0.9,
    );
    assert.equal(covered.band, "over");
    assert.equal(covered.coveredCodewords > 0, true);
  });
});

describe("spatial session", () => {
  it("returns the context count to zero after two open and close cycles", async () => {
    assert.equal(liveContexts(), 0);
    const first = openTracked(() => ({
      stop() {},
      update() {},
    }));
    first.stop();
    const second = openTracked(() => ({
      stop() {},
      update() {},
    }));
    second.stop();
    second.stop();
    assert.equal(liveContexts(), 0);
    let stopped = 0;
    const kept = openTracked(() => ({
      stop() {
        stopped += 1;
      },
      update() {},
    }));
    const replaced = openTracked(() => ({
      stop() {},
      update() {},
    }));
    assert.equal(stopped, 1);
    assert.equal(liveContexts(), 1);
    kept.stop();
    replaced.stop();
    assert.equal(liveContexts(), 0);
    assert.throws(() =>
      openTracked(() => {
        throw new Error("webgl-unavailable");
      }),
    );
    assert.equal(liveContexts(), 0);
    const opened = await openTrackedAsync(async () => ({
      stop() {},
      update() {},
    }));
    assert.equal(liveContexts(), 1);
    opened.stop();
    await assert.rejects(
      openTrackedAsync(async () => {
        throw new Error("webgl-unavailable");
      }),
    );
    assert.equal(liveContexts(), 0);
  });

  it("paces frames, pauses off screen, and clamps the simulator", () => {
    assert.equal(frameDue(0, 0, 0), true);
    assert.equal(frameDue(10, 0, 30), false);
    assert.equal(frameDue(40, 0, 30), true);
    assert.equal(scenePaused(true, true), true);
    assert.equal(scenePaused(false, false), true);
    assert.equal(scenePaused(false, true), false);
    assert.equal(
      resolveQuality({ saved: "high", narrow: true, cores: 2, memory: 2 }),
      "high",
    );
    assert.equal(
      resolveQuality({ saved: null, narrow: true, cores: 8, memory: null }),
      "low",
    );
    assert.equal(
      resolveQuality({ saved: null, narrow: false, cores: 2, memory: null }),
      "low",
    );
    assert.equal(
      resolveQuality({ saved: null, narrow: false, cores: 8, memory: 8 }),
      "medium",
    );
    const clamped = clampSimulator({
      angle: 90,
      light: 2,
      shadow: Number.NaN,
      distance: 9,
    });
    assert.equal(clamped.angle, provisional.studioAngleMax);
    assert.equal(clamped.light, 1);
    assert.equal(clamped.shadow, 0);
    assert.equal(clamped.distance, provisional.studioDistanceMax);
  });

  it("keeps the canvas in normal flow and tracks every spatial mount", () => {
    const css = readFileSync(
      new URL("../design/screens.css", import.meta.url),
      "utf8",
    );
    assert.match(
      css,
      /\.studio-canvas,\s*\.anatomy-map \{\s*position: static;/,
    );
    assert.match(css, /max-width: 100%/);
    for (const name of [
      "three/studio.ts",
      "three/mockups.ts",
      "three/simulator.ts",
    ]) {
      const source = readFileSync(
        new URL(`./${name}`, import.meta.url),
        "utf8",
      );
      assert.match(source, /openTracked\(/);
      assert.equal(source.includes("matrix.modules["), false);
    }
    const layer = readFileSync(
      new URL("./pixi/layer.ts", import.meta.url),
      "utf8",
    );
    assert.match(layer, /openTrackedAsync\(/);
    assert.match(layer, /modulesEqual\(before/);
  });
});
