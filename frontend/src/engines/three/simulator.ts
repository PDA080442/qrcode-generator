import {
  Group,
  Mesh,
  MeshBasicMaterial,
  OrthographicCamera,
  PlaneGeometry,
  Scene,
} from "three";
import type { QualityName } from "../../design/tokens";
import type { QrMatrix } from "../../qr/matrix";
import { clampSimulator } from "../quality";
import {
  openTracked,
  runLoop,
  type CameraShot,
  type EngineHandle,
} from "../session";
import { fit, makeRenderer, matrixTexture, releaseRenderer } from "./support";

export function mountSimulator(
  canvas: HTMLCanvasElement,
  options: {
    matrix: QrMatrix;
    quality: QualityName;
    animate: boolean;
  },
): EngineHandle {
  return openTracked(() => {
    const renderer = makeRenderer(canvas, options.quality);
    const scene = new Scene();
    const camera = new OrthographicCamera(-1, 1, 1, -1, 0.1, 20);
    camera.position.set(0, 0, 5);
    const board = new Group();
    const code = new Mesh(
      new PlaneGeometry(2, 2),
      new MeshBasicMaterial({ map: matrixTexture(options.matrix) }),
    );
    board.add(code);
    const dim = new Mesh(
      new PlaneGeometry(2, 2),
      new MeshBasicMaterial({
        color: 0x000000,
        transparent: true,
        opacity: 0,
        depthWrite: false,
      }),
    );
    dim.position.z = 0.02;
    board.add(dim);
    const shade = new Mesh(
      new PlaneGeometry(1.1, 1.4),
      new MeshBasicMaterial({
        color: 0x1c2430,
        transparent: true,
        opacity: 0,
        depthWrite: false,
      }),
    );
    shade.position.set(1.55, -0.15, -0.2);
    scene.add(shade);
    scene.add(board);
    let angle = 0;
    let light = 1;
    let shadow = 0;
    let distance = 1;
    const apply = () => {
      const clamped = clampSimulator({ angle, light, shadow, distance });
      board.rotation.x = (clamped.angle * Math.PI) / 180;
      const dimMaterial = dim.material as MeshBasicMaterial;
      dimMaterial.opacity = 1 - clamped.light;
      dim.visible = clamped.light < 0.999;
      const shadeMaterial = shade.material as MeshBasicMaterial;
      shadeMaterial.opacity = clamped.shadow;
      shade.visible = clamped.shadow > 0.001;
      const aspect =
        Math.max(canvas.clientWidth, 1) / Math.max(canvas.clientHeight, 1);
      const span = 1.15 * clamped.distance;
      camera.top = span;
      camera.bottom = -span;
      camera.left = -span * aspect;
      camera.right = span * aspect;
      camera.updateProjectionMatrix();
    };
    const draw = () => {
      fit(renderer, canvas);
      apply();
      renderer.render(scene, camera);
    };
    const loop = runLoop({
      animate: options.animate,
      target: canvas,
      draw,
    });
    let disposed = false;
    return {
      stop() {
        if (disposed) {
          return;
        }
        disposed = true;
        loop.stop();
        releaseRenderer(renderer, scene);
      },
      update(patch) {
        if (disposed) {
          return;
        }
        if (typeof patch.angle === "number") {
          angle = patch.angle;
        }
        if (typeof patch.light === "number") {
          light = patch.light;
        }
        if (typeof patch.shadow === "number") {
          shadow = patch.shadow;
        }
        if (typeof patch.distance === "number") {
          distance = patch.distance;
        }
        draw();
      },
      async capture(): Promise<CameraShot> {
        if (disposed) {
          return { camera: null };
        }
        draw();
        const gl = renderer.getContext();
        const width = gl.drawingBufferWidth;
        const height = gl.drawingBufferHeight;
        if (!width || !height) {
          return { camera: null };
        }
        const pixels = new Uint8Array(width * height * 4);
        gl.readPixels(0, 0, width, height, gl.RGBA, gl.UNSIGNED_BYTE, pixels);
        const flipped = new Uint8ClampedArray(width * height * 4);
        for (let y = 0; y < height; y += 1) {
          flipped.set(
            pixels.subarray(
              (height - 1 - y) * width * 4,
              (height - y) * width * 4,
            ),
            y * width * 4,
          );
        }
        const jsQR = (await import("jsqr")).default;
        return { camera: jsQR(flipped, width, height)?.data ?? null };
      },
    };
  });
}
