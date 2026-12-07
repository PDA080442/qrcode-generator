import { Application, Graphics } from "pixi.js";
import { QUALITY_SETTINGS, type QualityName } from "../../design/tokens";

export const chunkMarker = "PHASE1_PIXI_CHUNK";

export type SpikeHandle = { stop: () => void };

export async function mountBlueprintSpike(
  canvas: HTMLCanvasElement,
  options: { animate: boolean; quality: QualityName },
): Promise<SpikeHandle> {
  const settings = QUALITY_SETTINGS[options.quality];
  const app = new Application();
  await app.init({
    canvas,
    backgroundAlpha: 0,
    antialias: settings.antialias,
    autoStart: false,
    preference: "webgl",
    width: canvas.clientWidth || 320,
    height: canvas.clientHeight || 240,
    resolution: Math.min(window.devicePixelRatio || 1, settings.pixelRatio),
  });
  const pen = new Graphics();
  const width = canvas.clientWidth || 320;
  const height = canvas.clientHeight || 240;
  const steps = [0.15, 0.4, 0.7, 1];
  let step = options.animate ? 0 : steps.length;
  const draw = () => {
    const progress = options.animate
      ? steps[Math.min(step, steps.length - 1)]
      : 1;
    pen.clear();
    pen
      .rect(24, 24, (width - 48) * progress, height - 48)
      .stroke({ width: 2, color: 0x0e3b66 });
    pen
      .moveTo(48, height - 48)
      .lineTo(48 + (width - 120) * progress, height - 48);
    pen.stroke({ width: 2, color: 0x1e5a94 });
  };
  app.stage.addChild(pen);
  draw();
  app.render();
  canvas.dataset.chunk = chunkMarker;

  let frame = 0;
  const loop = () => {
    frame = 0;
    if (!options.animate || document.hidden) {
      return;
    }
    if (step < steps.length - 1) {
      step += 1;
      draw();
      app.render();
      frame = window.requestAnimationFrame(loop);
    }
  };
  if (options.animate) {
    frame = window.requestAnimationFrame(loop);
  }

  return {
    stop() {
      if (frame) {
        window.cancelAnimationFrame(frame);
      }
      app.destroy({ removeView: false });
    },
  };
}
