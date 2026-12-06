import type { QrMatrix } from "../qr/matrix";

export type ModuleGrid = number[][];

export type TextureRaster = {
  width: number;
  height: number;
  data: Uint8ClampedArray;
};

export function snapshotModules(modules: ModuleGrid): ModuleGrid {
  return modules.map((row) => row.slice());
}

export function modulesEqual(left: ModuleGrid, right: ModuleGrid): boolean {
  if (left.length !== right.length) {
    return false;
  }
  for (let y = 0; y < left.length; y += 1) {
    const a = left[y];
    const b = right[y];
    if (!a || !b || a.length !== b.length) {
      return false;
    }
    for (let x = 0; x < a.length; x += 1) {
      if ((a[x] ? 1 : 0) !== (b[x] ? 1 : 0)) {
        return false;
      }
    }
  }
  return true;
}

export function darkCells(matrix: QrMatrix): Array<{ x: number; y: number }> {
  const cells: Array<{ x: number; y: number }> = [];
  matrix.modules.forEach((row, y) => {
    row.forEach((cell, x) => {
      if (cell) {
        cells.push({ x, y });
      }
    });
  });
  return cells;
}

/** Black and white pixels of the same modules the export uses. */
export function toTextureData(matrix: QrMatrix): TextureRaster {
  const size = matrix.size;
  const data = new Uint8ClampedArray(size * size * 4);
  for (let y = 0; y < size; y += 1) {
    for (let x = 0; x < size; x += 1) {
      const value = matrix.modules[y]?.[x] ? 0 : 255;
      const index = (y * size + x) * 4;
      data[index] = value;
      data[index + 1] = value;
      data[index + 2] = value;
      data[index + 3] = 255;
    }
  }
  return { width: size, height: size, data };
}

/** Scale the same modules up for a decoder. Does not copy the matrix. */
export function neutralRaster(matrix: QrMatrix, scale: number): TextureRaster {
  const factor = Math.max(1, Math.round(scale));
  const size = matrix.size * factor;
  const data = new Uint8ClampedArray(size * size * 4);
  for (let y = 0; y < matrix.size; y += 1) {
    for (let x = 0; x < matrix.size; x += 1) {
      const value = matrix.modules[y]?.[x] ? 0 : 255;
      for (let dy = 0; dy < factor; dy += 1) {
        for (let dx = 0; dx < factor; dx += 1) {
          const index = ((y * factor + dy) * size + (x * factor + dx)) * 4;
          data[index] = value;
          data[index + 1] = value;
          data[index + 2] = value;
          data[index + 3] = 255;
        }
      }
    }
  }
  return { width: size, height: size, data };
}

/**
 * Visual steps for a module build-up. The return value is opacity per dark
 * module. The matrix is only read.
 */
export function visualFrames(matrix: QrMatrix, steps: number): number[][] {
  const count = darkCells(matrix).length;
  const total = Math.max(1, Math.round(steps));
  const frames: number[][] = [];
  for (let step = 1; step <= total; step += 1) {
    const shown = Math.ceil((count * step) / total);
    frames.push(
      Array.from({ length: count }, (_, index) => (index < shown ? 1 : 0)),
    );
  }
  return frames;
}
