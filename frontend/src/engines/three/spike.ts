import {
  BoxGeometry,
  Mesh,
  MeshBasicMaterial,
  OrthographicCamera,
  Scene,
  WebGLRenderer,
} from "three";
import { QUALITY_SETTINGS, type QualityName } from "../../design/tokens";

export const chunkMarker = "PHASE1_THREE_CHUNK";

export type SpikeHandle = { stop: () => void };

export function mountBlueprintSpike(
  canvas: HTMLCanvasElement,
  options: { animate: boolean; quality: QualityName },
): SpikeHandle {
  const settings = QUALITY_SETTINGS[options.quality];
  let renderer: WebGLRenderer;
  try {
    renderer = new WebGLRenderer({
      canvas,
      antialias: settings.antialias,
      alpha: true,
    });
  } catch {
    throw new Error("webgl-unavailable");
  }
  renderer.setPixelRatio(
    Math.min(window.devicePixelRatio || 1, settings.pixelRatio),
  );
  const scene = new Scene();
  const camera = new OrthographicCamera(-3.2, 3.2, 3.2, -3.2, 0.1, 30);
  camera.position.set(4, 5, 4);
  camera.lookAt(0, 0, 0);
  const geometry = new BoxGeometry(2.2, 2.2, 0.08);
  const material = new MeshBasicMaterial({ color: 0xbfe0ff, wireframe: true });
  const layers = [-1.1, -0.35, 0.4, 1.15].map((z) => {
    const mesh = new Mesh(geometry, material);
    mesh.position.z = z;
    scene.add(mesh);
    return mesh;
  });

  const resize = () => {
    const width = canvas.clientWidth || 320;
    const height = canvas.clientHeight || 240;
    renderer.setSize(width, height, false);
    camera.updateProjectionMatrix();
  };
  resize();

  let frame = 0;
  let visible = !document.hidden;
  const draw = () => {
    if (options.animate) {
      for (const mesh of layers) {
        mesh.rotation.y += 0.004;
      }
    }
    renderer.render(scene, camera);
  };
  const loop = () => {
    frame = 0;
    if (!visible || !options.animate) {
      return;
    }
    draw();
    frame = window.requestAnimationFrame(loop);
  };
  const start = () => {
    if (frame || !options.animate || !visible) {
      draw();
      return;
    }
    frame = window.requestAnimationFrame(loop);
  };
  const onVisibility = () => {
    visible = document.visibilityState === "visible";
    if (!visible && frame) {
      window.cancelAnimationFrame(frame);
      frame = 0;
    }
    start();
  };
  const observer = new IntersectionObserver((entries) => {
    visible = entries.some((entry) => entry.isIntersecting) && !document.hidden;
    if (!visible && frame) {
      window.cancelAnimationFrame(frame);
      frame = 0;
    }
    start();
  });
  observer.observe(canvas);
  document.addEventListener("visibilitychange", onVisibility);
  canvas.dataset.chunk = chunkMarker;
  start();

  return {
    stop() {
      if (frame) {
        window.cancelAnimationFrame(frame);
      }
      observer.disconnect();
      document.removeEventListener("visibilitychange", onVisibility);
      geometry.dispose();
      material.dispose();
      renderer.dispose();
    },
  };
}
