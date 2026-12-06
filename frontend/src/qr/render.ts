import { deflateSync } from "fflate";
import type { QrMatrix } from "./matrix";

export type DrawStyle = {
  foreground: string;
  background: string;
  gradientTo: string | null;
  module: "square" | "rounded" | "dot";
  eye: "square" | "rounded" | "circle";
  frameText: string;
  transparent: boolean;
  logoScale: number;
  logoPng: Uint8Array | null;
};

export const FORMATS = [
  "png",
  "jpg",
  "svg",
  "pdf",
  "webp",
  "eps",
  "gif",
  "zip",
] as const;
export type ExportFormat = (typeof FORMATS)[number];

export function defaultStyle(): DrawStyle {
  return {
    foreground: "#000000",
    background: "#ffffff",
    gradientTo: null,
    module: "square",
    eye: "square",
    frameText: "",
    transparent: false,
    logoScale: 0,
    logoPng: null,
  };
}

function rgb(color: string): [number, number, number] {
  if (!/^#[0-9A-Fa-f]{6}$/.test(color)) {
    throw new Error("color");
  }
  return [
    Number.parseInt(color.slice(1, 3), 16),
    Number.parseInt(color.slice(3, 5), 16),
    Number.parseInt(color.slice(5, 7), 16),
  ];
}

function mix(
  start: [number, number, number],
  end: [number, number, number],
  t: number,
): [number, number, number] {
  return [
    Math.round(start[0] + (end[0] - start[0]) * t),
    Math.round(start[1] + (end[1] - start[1]) * t),
    Math.round(start[2] + (end[2] - start[2]) * t),
  ];
}

function inEye(x: number, y: number, symbol: number, quiet: number): boolean {
  const sx = x - quiet;
  const sy = y - quiet;
  const boxes = [
    [0, 0],
    [symbol - 7, 0],
    [0, symbol - 7],
  ];
  return boxes.some(
    ([bx, by]) => sx >= bx && sx < bx + 7 && sy >= by && sy < by + 7,
  );
}

function frameRows(style: DrawStyle): number {
  return style.frameText ? 4 : 0;
}

function xml(value: string): string {
  return value
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;");
}

export function svgMarkup(
  matrix: QrMatrix,
  style: DrawStyle,
  pixels: number,
): string {
  const full = matrix.size;
  const extra = frameRows(style);
  const parts = [
    `<?xml version="1.0" encoding="UTF-8"?>`,
    `<svg xmlns="http://www.w3.org/2000/svg" width="${pixels}" height="${Math.round(pixels * ((full + extra) / full))}" viewBox="0 0 ${full} ${full + extra}">`,
  ];
  if (style.gradientTo) {
    parts.push(
      `<defs><linearGradient id="qrgrad" x1="0" y1="0" x2="1" y2="0"><stop offset="0" stop-color="${style.foreground}"/><stop offset="1" stop-color="${style.gradientTo}"/></linearGradient></defs>`,
    );
  }
  if (!style.transparent) {
    parts.push(
      `<rect width="${full}" height="${full + extra}" fill="${style.background}"/>`,
    );
  }
  matrix.modules.forEach((row, y) => {
    row.forEach((cell, x) => {
      if (!cell) {
        return;
      }
      const eye = inEye(x, y, matrix.symbolSize, matrix.quiet);
      const shape = eye ? style.eye : style.module;
      const fill = eye || !style.gradientTo ? style.foreground : "url(#qrgrad)";
      if (shape === "dot" || (eye && shape === "circle")) {
        parts.push(
          `<circle cx="${x + 0.5}" cy="${y + 0.5}" r="0.42" fill="${fill}"/>`,
        );
      } else if (shape === "rounded") {
        parts.push(
          `<rect x="${x + 0.08}" y="${y + 0.08}" width="0.84" height="0.84" rx="0.28" fill="${fill}"/>`,
        );
      } else {
        parts.push(
          `<rect x="${x}" y="${y}" width="1" height="1" fill="${fill}"/>`,
        );
      }
    });
  });
  if (style.logoPng && style.logoScale) {
    const logo = Math.round(matrix.symbolSize * style.logoScale);
    const origin = (full - logo) / 2;
    let binary = "";
    style.logoPng.forEach((byte) => {
      binary += String.fromCharCode(byte);
    });
    const href = `data:image/png;base64,${btoa(binary)}`;
    parts.push(
      `<image href="${href}" x="${origin}" y="${origin}" width="${logo}" height="${logo}"/>`,
    );
  }
  if (style.frameText) {
    parts.push(
      `<text x="${full / 2}" y="${full + extra - 1}" text-anchor="middle" font-family="IBM Plex Sans, sans-serif" font-size="1.4" fill="${style.foreground}">${xml(style.frameText)}</text>`,
    );
  }
  parts.push("</svg>");
  return parts.join("");
}

export function rasterRgba(
  matrix: QrMatrix,
  style: DrawStyle,
  pixels: number,
): { data: Uint8ClampedArray; width: number; height: number } {
  const full = matrix.size;
  const extra = frameRows(style);
  const scale = Math.max(1, Math.round(pixels / full));
  const width = full * scale;
  const height = (full + extra) * scale;
  const data = new Uint8ClampedArray(width * height * 4);
  const bg = rgb(style.background);
  const fg = rgb(style.foreground);
  const end = style.gradientTo ? rgb(style.gradientTo) : null;
  for (let i = 0; i < width * height; i += 1) {
    data[i * 4] = bg[0];
    data[i * 4 + 1] = bg[1];
    data[i * 4 + 2] = bg[2];
    data[i * 4 + 3] = style.transparent ? 0 : 255;
  }
  matrix.modules.forEach((row, y) => {
    row.forEach((cell, x) => {
      if (!cell) {
        return;
      }
      const eye = inEye(x, y, matrix.symbolSize, matrix.quiet);
      const paint = eye || !end ? fg : mix(fg, end, x / Math.max(1, full - 1));
      for (let py = 0; py < scale; py += 1) {
        for (let px = 0; px < scale; px += 1) {
          const shape = eye ? style.eye : style.module;
          if (shape === "dot" || shape === "circle" || shape === "rounded") {
            const cx = px - scale / 2 + 0.5;
            const cy = py - scale / 2 + 0.5;
            const limit = shape === "rounded" ? scale * 0.42 : scale * 0.36;
            if (cx * cx + cy * cy > limit * limit) {
              continue;
            }
          }
          const offset = ((y * scale + py) * width + (x * scale + px)) * 4;
          data[offset] = paint[0];
          data[offset + 1] = paint[1];
          data[offset + 2] = paint[2];
          data[offset + 3] = 255;
        }
      }
    });
  });
  if (style.frameText) {
    // The frame sits outside the matrix. The text is in the SVG; raster keeps the band.
  }
  return { data, width, height };
}

function crcTable(): number[] {
  const table: number[] = [];
  for (let n = 0; n < 256; n += 1) {
    let c = n;
    for (let k = 0; k < 8; k += 1) {
      c = c & 1 ? 0xedb88320 ^ (c >>> 1) : c >>> 1;
    }
    table.push(c >>> 0);
  }
  return table;
}

const CRC = crcTable();

function crc32(bytes: Uint8Array): number {
  let c = 0xffffffff;
  for (const byte of bytes) {
    c = CRC[(c ^ byte) & 0xff] ^ (c >>> 8);
  }
  return (c ^ 0xffffffff) >>> 0;
}

function chunk(tag: string, data: Uint8Array): Uint8Array {
  const out = new Uint8Array(12 + data.length);
  const view = new DataView(out.buffer);
  view.setUint32(0, data.length);
  out.set(
    [
      tag.charCodeAt(0),
      tag.charCodeAt(1),
      tag.charCodeAt(2),
      tag.charCodeAt(3),
    ],
    4,
  );
  out.set(data, 8);
  const crc = crc32(out.subarray(4, 8 + data.length));
  view.setUint32(8 + data.length, crc);
  return out;
}

export function encodePng(
  rgba: Uint8ClampedArray,
  width: number,
  height: number,
): Uint8Array {
  const raw = new Uint8Array((width * 4 + 1) * height);
  for (let y = 0; y < height; y += 1) {
    const start = y * (width * 4 + 1);
    raw[start] = 0;
    raw.set(rgba.subarray(y * width * 4, (y + 1) * width * 4), start + 1);
  }
  const compressed = deflateSync(raw);
  const ihdr = new Uint8Array(13);
  const view = new DataView(ihdr.buffer);
  view.setUint32(0, width);
  view.setUint32(4, height);
  ihdr[8] = 8;
  ihdr[9] = 6;
  const signature = Uint8Array.from([137, 80, 78, 71, 13, 10, 26, 10]);
  const parts = [
    signature,
    chunk("IHDR", ihdr),
    chunk("IDAT", compressed),
    chunk("IEND", new Uint8Array()),
  ];
  const size = parts.reduce((sum, part) => sum + part.length, 0);
  const out = new Uint8Array(size);
  let offset = 0;
  for (const part of parts) {
    out.set(part, offset);
    offset += part.length;
  }
  return out;
}

function vectorOps(
  matrix: QrMatrix,
  style: DrawStyle,
): { width: number; height: number; ops: string[] } {
  const full = matrix.size;
  const extra = frameRows(style);
  const scale = 4;
  const width = full * scale;
  const height = (full + extra) * scale;
  const fg = rgb(style.foreground).map((channel) => channel / 255);
  const bg = rgb(style.background).map((channel) => channel / 255);
  const end = style.gradientTo
    ? rgb(style.gradientTo).map((channel) => channel / 255)
    : null;
  const ops = [
    `${bg[0].toFixed(3)} ${bg[1].toFixed(3)} ${bg[2].toFixed(3)} ${width} ${height}`,
  ];
  matrix.modules.forEach((row, y) => {
    row.forEach((cell, x) => {
      if (!cell) {
        return;
      }
      const eye = inEye(x, y, matrix.symbolSize, matrix.quiet);
      let color = fg;
      if (end && !eye) {
        const t = x / Math.max(1, full - 1);
        color = fg.map(
          (channel, index) => channel + (end[index] - channel) * t,
        );
      }
      const py = (full + extra - y - 1) * scale;
      ops.push(
        `${color[0].toFixed(3)} ${color[1].toFixed(3)} ${color[2].toFixed(3)} ${x * scale} ${py} ${scale} ${scale}`,
      );
    });
  });
  return { width, height, ops };
}

export function encodePdf(matrix: QrMatrix, style: DrawStyle): Uint8Array {
  const { width, height, ops } = vectorOps(matrix, style);
  const commands = ops.map((op, index) => {
    const [r, g, b, x, y, w, h] = op.split(" ");
    if (index === 0) {
      return `${r} ${g} ${b} rg\n0 0 ${x} ${y} re f`;
    }
    return `${r} ${g} ${b} rg ${x} ${y} ${w} ${h} re f`;
  });
  const stream = commands.join("\n");
  const content = `<< /Length ${stream.length} >>\nstream\n${stream}\nendstream`;
  const page = `<< /Type /Page /Parent 1 0 R /MediaBox [0 0 ${width} ${height}] /Contents 2 0 R >>`;
  const pages = `<< /Type /Pages /Count 1 /Kids [3 0 R] >>`;
  const catalog = `<< /Type /Catalog /Pages 1 0 R >>`;
  const objects = [pages, content, page, catalog];
  let body = "%PDF-1.4\n";
  const offsets = [0];
  objects.forEach((object, index) => {
    offsets.push(body.length);
    body += `${index + 1} 0 obj\n${object}\nendobj\n`;
  });
  const xref = body.length;
  body += `xref\n0 ${objects.length + 1}\n`;
  body += "0000000000 65535 f \n";
  for (const offset of offsets.slice(1)) {
    body += `${String(offset).padStart(10, "0")} 00000 n \n`;
  }
  body += `trailer << /Size ${objects.length + 1} /Root 4 0 R >>\nstartxref\n${xref}\n%%EOF`;
  return new TextEncoder().encode(body);
}

export function encodeEps(matrix: QrMatrix, style: DrawStyle): Uint8Array {
  const { width, height, ops } = vectorOps(matrix, style);
  const lines = [
    "%!PS-Adobe-3.0 EPSF-3.0",
    `%%BoundingBox: 0 0 ${width} ${height}`,
  ];
  ops.forEach((op, index) => {
    const [r, g, b, x, y, w, h] = op.split(" ");
    lines.push(`${r} ${g} ${b} setrgbcolor`);
    if (index === 0) {
      lines.push(`0 0 ${x} ${y} rectfill`);
    } else {
      lines.push(`${x} ${y} ${w} ${h} rectfill`);
    }
  });
  lines.push("showpage");
  return new TextEncoder().encode(`${lines.join("\n")}\n`);
}

export function exportCore(
  matrix: QrMatrix,
  style: DrawStyle,
  format: "svg" | "png" | "pdf" | "eps",
  pixels: number,
): Uint8Array {
  if (format === "svg") {
    return new TextEncoder().encode(svgMarkup(matrix, style, pixels));
  }
  if (format === "pdf") {
    return encodePdf(matrix, style);
  }
  if (format === "eps") {
    return encodeEps(matrix, style);
  }
  const raster = rasterRgba(matrix, style, pixels);
  return encodePng(raster.data, raster.width, raster.height);
}

export async function webpFromCanvas(
  matrix: QrMatrix,
  style: DrawStyle,
  pixels: number,
): Promise<Blob> {
  const raster = rasterRgba(matrix, style, pixels);
  const canvas = document.createElement("canvas");
  canvas.width = raster.width;
  canvas.height = raster.height;
  const context = canvas.getContext("2d");
  if (!context) {
    throw new Error("webp");
  }
  const image = new Uint8ClampedArray(raster.data);
  context.putImageData(
    new ImageData(
      image as unknown as ImageDataArray,
      raster.width,
      raster.height,
    ),
    0,
    0,
  );
  const blob = await new Promise<Blob | null>((resolve) =>
    canvas.toBlob((value) => resolve(value), "image/webp", 0.9),
  );
  if (!blob) {
    throw new Error("webp");
  }
  return blob;
}
