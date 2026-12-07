import {
  DataTexture,
  Material,
  Mesh,
  NearestFilter,
  RGBAFormat,
  SRGBColorSpace,
  Scene,
  UnsignedByteType,
  WebGLRenderer,
  type Texture,
} from "three";
import { QUALITY_SETTINGS, type QualityName } from "../../design/tokens";
import { toTextureData } from "../contract";
import type { QrMatrix } from "../../qr/matrix";
import { provisional } from "../../qr/provisional";

export function makeRenderer(
  canvas: HTMLCanvasElement,
  quality: QualityName,
): WebGLRenderer {
  const settings = QUALITY_SETTINGS[quality];
  let renderer: WebGLRenderer;
  try {
    renderer = new WebGLRenderer({
      canvas,
      antialias: settings.antialias,
      alpha: false,
      preserveDrawingBuffer: true,
    });
  } catch {
    throw new Error("webgl-unavailable");
  }
  const scale = provisional.studioDeviceScale || 1;
  renderer.setPixelRatio(
    Math.min(window.devicePixelRatio || 1, settings.pixelRatio) * scale,
  );
  renderer.outputColorSpace = SRGBColorSpace;
  renderer.setClearColor(0xf4f1e8, 1);
  return renderer;
}

export function fit(renderer: WebGLRenderer, canvas: HTMLCanvasElement): void {
  const width = Math.max(canvas.clientWidth, 1);
  const height = Math.max(canvas.clientHeight, 1);
  renderer.setSize(width, height, false);
}

export function matrixTexture(matrix: QrMatrix): DataTexture {
  const raster = toTextureData(matrix);
  const texture = new DataTexture(
    new Uint8Array(raster.data),
    raster.width,
    raster.height,
  );
  texture.format = RGBAFormat;
  texture.type = UnsignedByteType;
  texture.magFilter = NearestFilter;
  texture.minFilter = NearestFilter;
  texture.colorSpace = SRGBColorSpace;
  texture.flipY = true;
  texture.needsUpdate = true;
  return texture;
}

function releaseMaterial(material: Material): void {
  const mapped = material as Material & { map?: Texture | null };
  mapped.map?.dispose();
  material.dispose();
}

export function releaseRenderer(renderer: WebGLRenderer, scene: Scene): void {
  scene.traverse((object) => {
    const mesh = object as Mesh;
    mesh.geometry?.dispose();
    if (Array.isArray(mesh.material)) {
      mesh.material.forEach((item) => releaseMaterial(item));
    } else if (mesh.material) {
      releaseMaterial(mesh.material);
    }
  });
  renderer.dispose();
  renderer.forceContextLoss();
}
