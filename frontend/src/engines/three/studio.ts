import {
  AmbientLight,
  BoxGeometry,
  DirectionalLight,
  GridHelper,
  Group,
  InstancedMesh,
  Mesh,
  MeshStandardMaterial,
  Object3D,
  PerspectiveCamera,
  PlaneGeometry,
  Scene,
} from "three";
import type { QualityName } from "../../design/tokens";
import type { QrMatrix } from "../../qr/matrix";
import { provisional } from "../../qr/provisional";
import { darkCells } from "../contract";
import { openTracked, runLoop, type EngineHandle } from "../session";
import { fit, makeRenderer, matrixTexture, releaseRenderer } from "./support";

export function mountStudio(
  canvas: HTMLCanvasElement,
  options: {
    matrix: QrMatrix;
    quality: QualityName;
    animate: boolean;
    material: "paper" | "modules";
  },
): EngineHandle {
  return openTracked(() => {
    const renderer = makeRenderer(canvas, options.quality);
    const scene = new Scene();
    const camera = new PerspectiveCamera(35, 1, 0.1, 40);
    camera.position.set(0, 0.2, 4.4);
    const group = new Group();
    const cells = darkCells(options.matrix);
    const cap = provisional.studioInstanceCap;
    const heavy = cap > 0 && cells.length > cap && options.quality === "low";
    const asModules = options.material === "modules" && !heavy;
    if (asModules) {
      const paper = new Mesh(
        new PlaneGeometry(2.2, 2.2),
        new MeshStandardMaterial({ color: 0xf7f4ec, roughness: 1 }),
      );
      group.add(paper);
      const count = Math.max(cells.length, 1);
      const boxes = new InstancedMesh(
        new BoxGeometry(1, 1, 0.18),
        new MeshStandardMaterial({ color: 0x142033, roughness: 0.55 }),
        count,
      );
      const dummy = new Object3D();
      const span = options.matrix.size;
      cells.forEach((cell, index) => {
        dummy.position.set(
          ((cell.x + 0.5) / span - 0.5) * 2.2,
          (0.5 - (cell.y + 0.5) / span) * 2.2,
          0.1,
        );
        dummy.scale.set(2.05 / span, 2.05 / span, 1);
        dummy.updateMatrix();
        boxes.setMatrixAt(index, dummy.matrix);
      });
      boxes.count = cells.length;
      boxes.instanceMatrix.needsUpdate = true;
      group.add(boxes);
    } else {
      group.add(
        new Mesh(
          new PlaneGeometry(2.2, 2.2),
          new MeshStandardMaterial({
            map: matrixTexture(options.matrix),
            roughness: 0.9,
            metalness: 0,
          }),
        ),
      );
    }
    const grid = new GridHelper(3.4, 8, 0xc5d4e4, 0xd7e1ec);
    grid.rotation.x = Math.PI / 2;
    grid.position.z = -0.25;
    scene.add(grid);
    scene.add(group);
    scene.add(new AmbientLight(0xffffff, 0.65));
    const sun = new DirectionalLight(0xffffff, 0.85);
    sun.position.set(2.4, 3.2, 4);
    scene.add(sun);
    let yaw = 0.4;
    let pitch = 0.25;
    let light = 0.8;
    const apply = () => {
      group.rotation.y = yaw;
      group.rotation.x = pitch;
      sun.intensity = 0.35 + Math.max(light, 0) * 0.9;
    };
    const draw = () => {
      fit(renderer, canvas);
      camera.aspect =
        Math.max(canvas.clientWidth, 1) / Math.max(canvas.clientHeight, 1);
      camera.updateProjectionMatrix();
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
        if (typeof patch.yaw === "number") {
          yaw = patch.yaw;
        }
        if (typeof patch.pitch === "number") {
          pitch = patch.pitch;
        }
        if (typeof patch.light === "number") {
          light = patch.light;
        }
        draw();
      },
    };
  });
}
