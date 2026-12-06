import { qrcodegen } from "./vendor/qrcodegen";
import { provisional } from "./provisional";

const ECC = {
  L: qrcodegen.QrCode.Ecc.LOW,
  M: qrcodegen.QrCode.Ecc.MEDIUM,
  Q: qrcodegen.QrCode.Ecc.QUARTILE,
  H: qrcodegen.QrCode.Ecc.HIGH,
} as const;

export type EccName = keyof typeof ECC;

export type QrMatrix = {
  version: number;
  ecc: EccName;
  mask: number;
  quiet: number;
  symbolSize: number;
  size: number;
  modules: number[][];
  usedBits: number;
  capacityBits: number;
};

export function encodeMatrix(
  text: string,
  ecc?: EccName,
  logo = false,
): QrMatrix {
  if (!text) {
    throw new Error("empty");
  }
  const level: EccName = logo
    ? (provisional.eccWhenLogo as EccName)
    : ecc || (provisional.defaultEcc as EccName);
  if (!(level in ECC)) {
    throw new Error("ecc");
  }
  const quiet = provisional.quietModules;
  if (quiet < 4) {
    throw new Error("quiet");
  }
  const segments = qrcodegen.QrSegment.makeSegments(text);
  const symbol = qrcodegen.QrCode.encodeSegments(
    segments,
    ECC[level],
    1,
    40,
    -1,
    false,
  );
  const version = symbol.version;
  const side = symbol.size;
  const full = side + quiet * 2;
  const modules: number[][] = [];
  for (let y = 0; y < full; y += 1) {
    const row: number[] = [];
    for (let x = 0; x < full; x += 1) {
      row.push(symbol.getModule(x - quiet, y - quiet) ? 1 : 0);
    }
    modules.push(row);
  }
  const used = qrcodegen.QrSegment.getTotalBits(segments, version);
  const capacity =
    qrcodegen.QrCode.getNumDataCodewords(version, symbol.errorCorrectionLevel) *
    8;
  return {
    version,
    ecc: level,
    mask: symbol.mask,
    quiet,
    symbolSize: side,
    size: full,
    modules,
    usedBits: used,
    capacityBits: capacity,
  };
}

export async function matrixFingerprint(matrix: QrMatrix): Promise<string> {
  const bits = matrix.modules.map((row) => row.join("")).join("");
  const digest = await crypto.subtle.digest(
    "SHA-256",
    new TextEncoder().encode(bits),
  );
  return [...new Uint8Array(digest)]
    .map((byte) => byte.toString(16).padStart(2, "0"))
    .join("");
}
