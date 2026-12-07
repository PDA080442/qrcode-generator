/** Decode a frame that already lives in memory. Nothing is uploaded. */
export async function decodeRaster(
  data: Uint8ClampedArray,
  width: number,
  height: number,
): Promise<string | null> {
  const jsQR = (await import("jsqr")).default;
  const found = jsQR(data, width, height);
  return found?.data ?? null;
}

export function decodeFile(file: Blob): Promise<string | null> {
  return new Promise((resolve) => {
    const reader = new FileReader();
    reader.onerror = () => resolve(null);
    reader.onload = () => {
      const image = new Image();
      image.onload = () => {
        const canvas = document.createElement("canvas");
        canvas.width = image.naturalWidth || image.width;
        canvas.height = image.naturalHeight || image.height;
        const context = canvas.getContext("2d");
        if (!context || !canvas.width || !canvas.height) {
          resolve(null);
          return;
        }
        context.drawImage(image, 0, 0);
        const frame = context.getImageData(0, 0, canvas.width, canvas.height);
        void decodeRaster(frame.data, frame.width, frame.height).then(resolve);
      };
      image.onerror = () => resolve(null);
      image.src = String(reader.result ?? "");
    };
    reader.readAsDataURL(file);
  });
}
