import { Application, Graphics } from "pixi.js";
import { QUALITY_SETTINGS, type QualityName } from "../../design/tokens";
import type { QrMatrix } from "../../qr/matrix";
import { provisional } from "../../qr/provisional";
import { darkCells, modulesEqual, snapshotModules } from "../contract";
import { openTrackedAsync, type EngineHandle } from "../session";

export function mountPixiLayer(
  canvas: HTMLCanvasElement,
  options: {
    matrix: QrMatrix;
    quality: QualityName;
    animate: boolean;
  },
): Promise<EngineHandle> {
  return openTrackedAsync(async () => {
    const before = snapshotModules(options.matrix.modules);
    const cells = darkCells(options.matrix);
    const settings = QUALITY_SETTINGS[options.quality];
    const app = new Application();
    await app.init({
      canvas,
      background: 0xf7f4ec,
      antialias: settings.antialias,
      autoStart: false,
      preference: "webgl",
      width: canvas.clientWidth || 320,
      height: canvas.clientHeight || 192,
      resolution: Math.min(window.devicePixelRatio || 1, settings.pixelRatio),
    });
    const pen = new Graphics();
    app.stage.addChild(pen);
    let shown = options.animate ? 0 : cells.length;
    let hover = -1;
    let disposed = false;
    const draw = () => {
      const width = canvas.clientWidth || 320;
      const height = canvas.clientHeight || 192;
      const unit = Math.min(width, height) / options.matrix.size;
      const originX = (width - unit * options.matrix.size) / 2;
      const originY = (height - unit * options.matrix.size) / 2;
      pen.clear();
      for (let index = 0; index < shown; index += 1) {
        const cell = cells[index];
        pen.rect(originX + cell.x * unit, originY + cell.y * unit, unit, unit);
      }
      pen.fill({ color: 0x142033 });
      if (hover >= 0 && hover < shown) {
        const cell = cells[hover];
        pen
          .rect(originX + cell.x * unit, originY + cell.y * unit, unit, unit)
          .fill({ color: 0x0e3b66 });
      }
      app.render();
    };
    const onMove = (event: PointerEvent) => {
      const rect = canvas.getBoundingClientRect();
      if (!rect.width || !rect.height) {
        return;
      }
      const width = canvas.clientWidth || 320;
      const height = canvas.clientHeight || 192;
      const unit = Math.min(width, height) / options.matrix.size;
      const originX = (width - unit * options.matrix.size) / 2;
      const originY = (height - unit * options.matrix.size) / 2;
      const x = Math.floor(
        ((event.clientX - rect.left) / rect.width) * width - originX,
      );
      const y = Math.floor(
        ((event.clientY - rect.top) / rect.height) * height - originY,
      );
      const next = cells.findIndex(
        (cell) =>
          x >= cell.x * unit &&
          x < (cell.x + 1) * unit &&
          y >= cell.y * unit &&
          y < (cell.y + 1) * unit,
      );
      if (next !== hover) {
        hover = next;
        draw();
      }
    };
    canvas.addEventListener("pointermove", onMove);
    const step = Math.max(1, Math.ceil(cells.length / 24));
    const tick = () => {
      if (disposed || document.hidden) {
        return;
      }
      if (shown < cells.length) {
        shown = Math.min(cells.length, shown + step);
      }
      draw();
    };
    if (provisional.studioFpsCap > 0) {
      app.ticker.maxFPS = provisional.studioFpsCap;
    }
    app.ticker.add(tick);
    const onVis = () => {
      if (!options.animate || disposed) {
        return;
      }
      if (document.hidden) {
        app.ticker.stop();
      } else {
        app.ticker.start();
      }
    };
    document.addEventListener("visibilitychange", onVis);
    let observer: IntersectionObserver | null = null;
    if (typeof IntersectionObserver !== "undefined") {
      observer = new IntersectionObserver((entries) => {
        const visible = entries.some((entry) => entry.isIntersecting);
        if (!options.animate || disposed) {
          return;
        }
        if (visible && !document.hidden) {
          app.ticker.start();
        } else {
          app.ticker.stop();
        }
      });
      observer.observe(canvas);
    }
    draw();
    if (options.animate && !document.hidden) {
      app.ticker.start();
    }
    return {
      stop() {
        if (disposed) {
          return;
        }
        disposed = true;
        canvas.removeEventListener("pointermove", onMove);
        document.removeEventListener("visibilitychange", onVis);
        observer?.disconnect();
        app.ticker.stop();
        app.destroy({ removeView: false });
        if (!modulesEqual(before, options.matrix.modules)) {
          canvas.dataset.matrix = "drift";
        }
      },
      update() {},
    };
  });
}
