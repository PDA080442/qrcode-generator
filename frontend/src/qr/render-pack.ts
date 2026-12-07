import { zipSync } from "fflate";
import { applyPalette, GIFEncoder, quantize } from "gifenc";
import { decode as decodeJpeg, encode as encodeJpeg } from "jpeg-js";
import type { QrMatrix } from "./matrix";
import {
  exportCore,
  rasterRgba,
  type DrawStyle,
  type ExportFormat,
} from "./render";

function flatten(
  rgba: Uint8ClampedArray,
  width: number,
  height: number,
  background: [number, number, number],
): Uint8Array {
  const flat = new Uint8Array(width * height * 4);
  for (let i = 0; i < width * height; i += 1) {
    const alpha = rgba[i * 4 + 3] / 255;
    flat[i * 4] = Math.round(rgba[i * 4] * alpha + background[0] * (1 - alpha));
    flat[i * 4 + 1] = Math.round(
      rgba[i * 4 + 1] * alpha + background[1] * (1 - alpha),
    );
    flat[i * 4 + 2] = Math.round(
      rgba[i * 4 + 2] * alpha + background[2] * (1 - alpha),
    );
    flat[i * 4 + 3] = 255;
  }
  return flat;
}

function rgb(color: string): [number, number, number] {
  return [
    Number.parseInt(color.slice(1, 3), 16),
    Number.parseInt(color.slice(3, 5), 16),
    Number.parseInt(color.slice(5, 7), 16),
  ];
}

export function exportPacked(
  matrix: QrMatrix,
  style: DrawStyle,
  format: ExportFormat,
  pixels: number,
): Uint8Array {
  if (
    format === "svg" ||
    format === "png" ||
    format === "pdf" ||
    format === "eps"
  ) {
    return exportCore(matrix, style, format, pixels);
  }
  const raster = rasterRgba(matrix, style, pixels);
  if (format === "jpg") {
    return encodeJpeg(
      {
        data: flatten(
          raster.data,
          raster.width,
          raster.height,
          rgb(style.background),
        ),
        width: raster.width,
        height: raster.height,
      },
      90,
    ).data;
  }
  if (format === "gif") {
    const palette = quantize(raster.data, 256);
    const index = applyPalette(raster.data, palette);
    const gif = GIFEncoder();
    gif.writeFrame(index, raster.width, raster.height, { palette });
    gif.finish();
    return gif.bytes();
  }
  if (format === "zip") {
    const files: Record<string, Uint8Array> = {};
    for (const name of ["svg", "png", "jpg", "pdf", "eps", "gif"] as const) {
      files[`code.${name}`] = exportPacked(matrix, style, name, pixels);
    }
    return zipSync(files);
  }
  throw new Error("format");
}

export function decodeJpg(bytes: Uint8Array): {
  data: Uint8ClampedArray;
  width: number;
  height: number;
} {
  const decoded = decodeJpeg(bytes, { useTArray: true });
  return {
    data: new Uint8ClampedArray(decoded.data),
    width: decoded.width,
    height: decoded.height,
  };
}
