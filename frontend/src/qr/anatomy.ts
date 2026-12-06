import type { QrMatrix } from "./matrix";
import { provisional } from "./provisional";
import { qrcodegen } from "./vendor/qrcodegen";

const ECC = {
  L: qrcodegen.QrCode.Ecc.LOW,
  M: qrcodegen.QrCode.Ecc.MEDIUM,
  Q: qrcodegen.QrCode.Ecc.QUARTILE,
  H: qrcodegen.QrCode.Ecc.HIGH,
} as const;

export type AnatomyRole =
  | "quiet"
  | "finder"
  | "timing"
  | "alignment"
  | "format"
  | "version"
  | "data"
  | "ecc"
  | "remainder";

type CellRole = AnatomyRole | "open";

export type AnatomyCell = {
  role: AnatomyRole;
  covered: boolean;
};

export type AnatomyBand = "spare" | "tight" | "over";

export type AnatomyReport = {
  cells: AnatomyCell[][];
  counts: Record<AnatomyRole, number>;
  coveredCodewords: number;
  band: AnatomyBand;
};

const ROLE_COLOR: Record<AnatomyRole, string> = {
  quiet: "#f4f1e8",
  finder: "#0e3b66",
  timing: "#3d7ab5",
  alignment: "#7aa2c4",
  format: "#c47b2b",
  version: "#8c4a1f",
  data: "#1a1a1a",
  ecc: "#5c6b73",
  remainder: "#c5cdd4",
};

function rawModules(version: number): number {
  let result = (16 * version + 128) * version + 64;
  if (version >= 2) {
    const numAlign = Math.floor(version / 7) + 2;
    result -= (25 * numAlign - 10) * numAlign - 55;
    if (version >= 7) {
      result -= 36;
    }
  }
  return result;
}

function alignmentCenters(version: number, side: number): number[] {
  if (version <= 1) {
    return [];
  }
  const numAlign = Math.floor(version / 7) + 2;
  const step =
    Math.floor((version * 8 + numAlign * 3 + 5) / (numAlign * 4 - 4)) * 2;
  const result = [6];
  if (step <= 0) {
    return result;
  }
  for (let pos = side - 7; result.length < numAlign; pos -= step) {
    result.splice(1, 0, pos);
  }
  return result;
}

function emptyCounts(): Record<AnatomyRole, number> {
  return {
    quiet: 0,
    finder: 0,
    timing: 0,
    alignment: 0,
    format: 0,
    version: 0,
    data: 0,
    ecc: 0,
    remainder: 0,
  };
}

/**
 * Labels each module of the same matrix the export uses.
 * The matrix itself is not written.
 */
export function describeAnatomy(
  matrix: QrMatrix,
  logoScale: number,
): AnatomyReport {
  const quiet = matrix.quiet;
  const side = matrix.symbolSize;
  const roles: CellRole[][] = matrix.modules.map((row, y) =>
    row.map((_, x) => {
      const inside =
        x >= quiet && x < quiet + side && y >= quiet && y < quiet + side;
      return inside ? "open" : "quiet";
    }),
  );
  const setRole = (
    sx: number,
    sy: number,
    role: AnatomyRole,
    allowed: CellRole[],
  ) => {
    if (sx < 0 || sy < 0 || sx >= side || sy >= side) {
      return;
    }
    const current = roles[sy + quiet]?.[sx + quiet];
    if (!current || !allowed.includes(current)) {
      return;
    }
    roles[sy + quiet][sx + quiet] = role;
  };

  for (let i = 0; i < side; i += 1) {
    setRole(6, i, "timing", ["open"]);
    setRole(i, 6, "timing", ["open"]);
  }
  for (const [cx, cy] of [
    [3, 3],
    [side - 4, 3],
    [3, side - 4],
  ]) {
    for (let dy = -4; dy <= 4; dy += 1) {
      for (let dx = -4; dx <= 4; dx += 1) {
        setRole(cx + dx, cy + dy, "finder", ["open", "timing"]);
      }
    }
  }
  const centers = alignmentCenters(matrix.version, side);
  centers.forEach((cx, i) => {
    centers.forEach((cy, j) => {
      const corner =
        (i === 0 && j === 0) ||
        (i === 0 && j === centers.length - 1) ||
        (i === centers.length - 1 && j === 0);
      if (corner) {
        return;
      }
      for (let dy = -2; dy <= 2; dy += 1) {
        for (let dx = -2; dx <= 2; dx += 1) {
          setRole(cx + dx, cy + dy, "alignment", ["open", "timing"]);
        }
      }
    });
  });
  const format = (sx: number, sy: number) => {
    setRole(sx, sy, "format", ["open", "timing", "finder"]);
  };
  for (let i = 0; i <= 5; i += 1) {
    format(8, i);
  }
  format(8, 7);
  format(8, 8);
  format(7, 8);
  for (let i = 9; i < 15; i += 1) {
    format(14 - i, 8);
  }
  for (let i = 0; i < 8; i += 1) {
    format(side - 1 - i, 8);
  }
  for (let i = 8; i < 15; i += 1) {
    format(8, side - 15 + i);
  }
  format(8, side - 8);
  if (matrix.version >= 7) {
    for (let i = 0; i < 18; i += 1) {
      const a = side - 11 + (i % 3);
      const b = Math.floor(i / 3);
      setRole(a, b, "version", ["open"]);
      setRole(b, a, "version", ["open"]);
    }
  }

  const dataBits =
    qrcodegen.QrCode.getNumDataCodewords(matrix.version, ECC[matrix.ecc]) * 8;
  const raw = rawModules(matrix.version);
  if (dataBits > raw) {
    throw new Error("anatomy-capacity");
  }
  const codewordBits = raw - (raw % 8);
  let seen = 0;
  let cursor = 0;
  for (let right = side - 1; right >= 1; right -= 2) {
    if (right === 6) {
      right = 5;
    }
    for (let vert = 0; vert < side; vert += 1) {
      for (let j = 0; j < 2; j += 1) {
        const x = right - j;
        const upward = ((right + 1) & 2) === 0;
        const y = upward ? side - 1 - vert : vert;
        if (roles[y + quiet]?.[x + quiet] !== "open") {
          continue;
        }
        let role: AnatomyRole = "remainder";
        if (cursor < dataBits) {
          role = "data";
        } else if (cursor < codewordBits) {
          role = "ecc";
        }
        roles[y + quiet][x + quiet] = role;
        cursor += 1;
        seen += 1;
      }
    }
  }
  if (seen !== raw) {
    throw new Error("anatomy-capacity");
  }

  const logo = logoScale > 0 ? Math.round(matrix.symbolSize * logoScale) : 0;
  const origin = (matrix.size - logo) / 2;
  const covers = (x: number, y: number) =>
    logo > 0 &&
    x + 1 > origin &&
    x < origin + logo &&
    y + 1 > origin &&
    y < origin + logo;
  const counts = emptyCounts();
  let coveredCodewords = 0;
  let finderHit = false;
  const cells: AnatomyCell[][] = roles.map((row, y) =>
    row.map((role, x) => {
      if (role === "open") {
        throw new Error("anatomy-capacity");
      }
      const covered = covers(x, y);
      counts[role] += 1;
      if (covered && (role === "data" || role === "ecc")) {
        coveredCodewords += 1;
      }
      if (covered && role === "finder") {
        finderHit = true;
      }
      return { role, covered };
    }),
  );
  const codewords = counts.data + counts.ecc;
  const ratio = codewords ? coveredCodewords / codewords : 0;
  const allowance = provisional.eccRecoverRatio[matrix.ecc];
  let band: AnatomyBand = "spare";
  if (finderHit || ratio > allowance) {
    band = "over";
  } else if (ratio > allowance / 2) {
    band = "tight";
  }
  return { cells, counts, coveredCodewords, band };
}

export function paintAnatomy(
  canvas: HTMLCanvasElement,
  report: AnatomyReport,
): void {
  const size = report.cells.length;
  if (!size) {
    return;
  }
  const scale = Math.max(2, Math.floor(480 / size));
  canvas.width = size * scale;
  canvas.height = size * scale;
  const context = canvas.getContext("2d");
  if (!context) {
    return;
  }
  report.cells.forEach((row, y) => {
    row.forEach((cell, x) => {
      context.fillStyle = ROLE_COLOR[cell.role];
      context.fillRect(x * scale, y * scale, scale, scale);
      if (cell.covered) {
        context.fillStyle = "rgba(196, 123, 43, 0.55)";
        context.fillRect(x * scale, y * scale, scale, scale);
      }
    });
  });
}
