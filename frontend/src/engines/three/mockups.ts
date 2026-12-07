import {
  AmbientLight,
  BoxGeometry,
  CylinderGeometry,
  DirectionalLight,
  Group,
  Mesh,
  MeshStandardMaterial,
  PerspectiveCamera,
  PlaneGeometry,
  Scene,
  TorusGeometry,
} from "three";
import type { QualityName } from "../../design/tokens";
import type { QrMatrix } from "../../qr/matrix";
import { openTracked, runLoop, type EngineHandle } from "../session";
import { fit, makeRenderer, matrixTexture, releaseRenderer } from "./support";

export type MockupKind = "card" | "mug" | "pack" | "poster";

function qrPlane(matrix: QrMatrix, width: number, height: number): Mesh {
  return new Mesh(
    new PlaneGeometry(width, height),
    new MeshStandardMaterial({
      map: matrixTexture(matrix),
      roughness: 0.92,
      metalness: 0,
    }),
  );
}

export function mountMockup(
  canvas: HTMLCanvasElement,
  options: {
    matrix: QrMatrix;
    quality: QualityName;
    animate: boolean;
    kind: MockupKind;
  },
): EngineHandle {
  return openTracked(() => {
    const renderer = makeRenderer(canvas, options.quality);
    const scene = new Scene();
    const camera = new PerspectiveCamera(32, 1, 0.1, 40);
    camera.position.set(0, 0.15, 4.2);
    const group = new Group();
    const label = qrPlane(options.matrix, 0.86, 0.86);
    if (options.kind === "card") {
      group.add(
        new Mesh(
          new BoxGeometry(1.75, 1.05, 0.03),
          new MeshStandardMaterial({ color: 0xf7f8fb, roughness: 0.8 }),
        ),
      );
      label.position.set(0.32, 0, 0.03);
    } else if (options.kind === "mug") {
      group.add(
        new Mesh(
          new CylinderGeometry(0.48, 0.48, 1.15, 28),
          new MeshStandardMaterial({ color: 0xf4f7fb, roughness: 0.45 }),
        ),
      );
      const handle = new Mesh(
        new TorusGeometry(0.28, 0.05, 12, 24),
        new MeshStandardMaterial({ color: 0xd5dde6, roughness: 0.4 }),
      );
      handle.position.set(0.62, 0, 0);
      group.add(handle);
      label.position.set(0, 0, 0.5);
    } else if (options.kind === "pack") {
      group.add(
        new Mesh(
          new BoxGeometry(1.15, 1.35, 0.7),
          new MeshStandardMaterial({ color: 0xe7e1d4, roughness: 0.85 }),
        ),
      );
      label.position.set(0, 0.05, 0.37);
    } else {
      group.add(
        new Mesh(
          new BoxGeometry(1.15, 1.55, 0.04),
          new MeshStandardMaterial({ color: 0xfbfbf8, roughness: 0.9 }),
        ),
      );
      label.scale.set(0.85, 0.85, 1);
      label.position.set(0, -0.12, 0.04);
    }
    group.add(label);
    scene.add(group);
    scene.add(new AmbientLight(0xffffff, 0.7));
    const sun = new DirectionalLight(0xffffff, 0.75);
    sun.position.set(2, 3, 4);
    scene.add(sun);
    let yaw = 0.35;
    const draw = () => {
      fit(renderer, canvas);
      camera.aspect =
        Math.max(canvas.clientWidth, 1) / Math.max(canvas.clientHeight, 1);
      camera.updateProjectionMatrix();
      group.rotation.y = yaw;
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
        if (typeof patch.yaw === "number") {
          yaw = patch.yaw;
        }
        draw();
      },
    };
  });
}
