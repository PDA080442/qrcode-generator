import { contrastRatio, luminance } from "../design/contrast";
import type { QrMatrix } from "./matrix";
import { provisional } from "./provisional";
import type { DrawStyle } from "./render";

export type LabReason =
  | "inversion"
  | "contrast"
  | "gradient"
  | "logo"
  | "module"
  | "quiet"
  | "version"
  | "fill"
  | "ecc";

export type LabReport = {
  score: number;
  passed: boolean;
  printAllowed: boolean;
  downloadAllowed: boolean;
  reasons: LabReason[];
  factors: {
    contrast: number;
    logo: number;
    module: number;
    quiet: number;
    capacity: number;
  };
  contrast: number;
  logoArea: number;
  moduleMm: number;
  recommendedSideMm: number;
  quiet: number;
  version: number;
  ecc: string;
  fill: number;
  pixels: number;
  pixelsCapped: boolean;
};

const ECC_SCORE: Record<string, number> = { L: 60, M: 80, Q: 90, H: 100 };
const PRINT_FORMATS = new Set(["pdf", "eps", "zip"]);

function rint(value: number): number {
  return Math.floor(value + 0.5);
}

function clampNumber(
  value: number,
  low: number,
  high: number,
  fallback: number,
): number {
  if (!Number.isFinite(value)) {
    return fallback;
  }
  return Math.min(high, Math.max(low, value));
}

export function printView(raw?: { distanceMm?: number; sideMm?: number }) {
  return {
    distanceMm: clampNumber(
      raw?.distanceMm ?? provisional.defaultDistanceMm,
      50,
      5000,
      provisional.defaultDistanceMm,
    ),
    sideMm: clampNumber(
      raw?.sideMm ?? provisional.defaultPrintSideMm,
      5,
      500,
      provisional.defaultPrintSideMm,
    ),
  };
}

export function recommendedSideMm(distanceMm: number): number {
  return Math.max(
    provisional.cardMinSideMm,
    distanceMm * provisional.distanceFactor,
  );
}

export function exportPixels(
  sideMm: number,
  dpi = provisional.printDpi,
): number {
  return Math.min(2048, Math.max(128, rint((sideMm / 25.4) * dpi)));
}

export function isPrintFormat(format: string): boolean {
  return PRINT_FORMATS.has(format);
}

export function assess(
  matrix: QrMatrix,
  style: Pick<
    DrawStyle,
    "foreground" | "background" | "gradientTo" | "logoScale" | "transparent"
  >,
  printSpec?: { distanceMm?: number; sideMm?: number },
): LabReport {
  const spec = printView(printSpec);
  const foreground = style.foreground || "#000000";
  const background = style.transparent
    ? "#ffffff"
    : style.background || "#ffffff";
  const ratio = contrastRatio(foreground, background);
  const gradientRatio = style.gradientTo
    ? contrastRatio(style.gradientTo, background)
    : null;
  const worst = gradientRatio === null ? ratio : Math.min(ratio, gradientRatio);
  const target = provisional.contrastTarget;
  const contrastFactor = target
    ? Math.min(100, rint((Math.min(worst, target) / target) * 100))
    : 0;
  const area = (style.logoScale || 0) ** 2;
  const ceiling = provisional.logoScoreCeiling;
  const logoFactor =
    ceiling <= 0
      ? 0
      : Math.min(100, rint(Math.max(0, 1 - area / ceiling) * 100));
  const recommended = recommendedSideMm(spec.distanceMm);
  const moduleFactor =
    recommended <= 0
      ? 0
      : Math.min(100, rint((spec.sideMm / recommended) * 100));
  const quietFactor = matrix.quiet >= provisional.quietModules ? 100 : 0;
  const fill = matrix.usedBits / Math.max(1, matrix.capacityBits);
  const comfort = provisional.fillComfort;
  const fillScore =
    fill <= comfort
      ? 100
      : Math.max(
          0,
          rint(100 - ((fill - comfort) / Math.max(0.0001, 1 - comfort)) * 100),
        );
  const versionScore = Math.max(
    0,
    100 - Math.max(0, matrix.version - provisional.versionComfort) * 8,
  );
  const capacityFactor = Math.min(
    ECC_SCORE[matrix.ecc] ?? 60,
    versionScore,
    fillScore,
  );
  const weights = provisional.labWeights;
  const weighted =
    contrastFactor * weights.contrast +
    logoFactor * weights.logo +
    moduleFactor * weights.module +
    quietFactor * weights.quiet +
    capacityFactor * weights.capacity;
  const total =
    weights.contrast +
    weights.logo +
    weights.module +
    weights.quiet +
    weights.capacity;
  const adjusted =
    (weighted / total) * provisional.labScale + provisional.labOffset;
  const score = Math.min(100, Math.max(0, rint(adjusted)));
  const reasons: LabReason[] = [];
  if (luminance(foreground) > luminance(background)) {
    reasons.push("inversion");
  }
  if (ratio < provisional.contrastWarn) {
    reasons.push("contrast");
  }
  if (gradientRatio !== null && gradientRatio < provisional.contrastWarn) {
    reasons.push("gradient");
  }
  if (area > provisional.logoWarnRatio) {
    reasons.push("logo");
  }
  if (spec.sideMm + 1e-9 < recommended) {
    reasons.push("module");
  }
  if (matrix.quiet < provisional.quietModules) {
    reasons.push("quiet");
  }
  if (matrix.version > provisional.heavyVersion) {
    reasons.push("version");
  }
  if (fill > comfort) {
    reasons.push("fill");
  }
  if (matrix.ecc === "L") {
    reasons.push("ecc");
  }
  const hard = new Set<LabReason>(["inversion", "contrast", "gradient"]);
  let printAllowed = !reasons.some((code) => hard.has(code));
  const downloadAllowed =
    provisional.reaction === "warn"
      ? true
      : score >= provisional.passScore && reasons.length === 0;
  if (provisional.reaction === "block") {
    printAllowed = printAllowed && downloadAllowed;
  }
  const passed =
    score >= provisional.passScore &&
    !reasons.some(
      (code) =>
        code === "inversion" ||
        code === "contrast" ||
        code === "gradient" ||
        code === "quiet",
    );
  const moduleMm = spec.sideMm / Math.max(1, matrix.size);
  const rawPixels = rint((spec.sideMm / 25.4) * provisional.printDpi);
  return {
    score,
    passed,
    printAllowed,
    downloadAllowed,
    reasons,
    factors: {
      contrast: contrastFactor,
      logo: logoFactor,
      module: moduleFactor,
      quiet: quietFactor,
      capacity: capacityFactor,
    },
    contrast: rint(worst * 100) / 100,
    logoArea: rint(area * 1000) / 1000,
    moduleMm: rint(moduleMm * 100) / 100,
    recommendedSideMm: rint(recommended * 10) / 10,
    quiet: matrix.quiet,
    version: matrix.version,
    ecc: matrix.ecc,
    fill: rint(fill * 100) / 100,
    pixels: exportPixels(spec.sideMm),
    pixelsCapped: rawPixels > 2048,
  };
}
