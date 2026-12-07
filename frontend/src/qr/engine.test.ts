import { readFileSync } from "node:fs";
import jsQR from "jsqr";
import { describe, expect, it } from "vitest";
import { encodeMatrix, matrixFingerprint } from "./matrix";
import { buildPayload, normalizeUrl } from "./payloads";
import { decodeJpg, exportPacked } from "./render-pack";
import { defaultStyle, encodePng, exportCore, rasterRgba } from "./render";

const fixtures = JSON.parse(
  readFileSync(
    new URL("../../../shared/qr-fixtures.json", import.meta.url),
    "utf8",
  ),
) as {
  cases: Array<{
    name: string;
    text: string;
    ecc: "L" | "M" | "Q" | "H";
    version: number;
    mask: number;
    size: number;
    usedBits: number;
    capacityBits: number;
    sha256: string;
  }>;
};

describe("shared matrix fixtures", () => {
  it.each(fixtures.cases.map((item) => [item.name, item] as const))(
    "%s matches the shared fingerprint",
    async (_name, item) => {
      const matrix = encodeMatrix(item.text, item.ecc);
      expect(matrix.version).toBe(item.version);
      expect(matrix.mask).toBe(item.mask);
      expect(matrix.size).toBe(item.size);
      expect(matrix.usedBits).toBe(item.usedBits);
      expect(matrix.capacityBits).toBe(item.capacityBits);
      expect(await matrixFingerprint(matrix)).toBe(item.sha256);
    },
  );
});

describe("payloads", () => {
  it("normalizes hosts and rejects script schemes", () => {
    expect(normalizeUrl("example.ru")).toBe("https://example.ru");
    expect(normalizeUrl("пример.рф")).toBe("https://xn--e1afmkfd.xn--p1ai");
    expect(normalizeUrl("HTTP://X.COM")).toBe("http://x.com");
    expect(() => normalizeUrl("javascript:alert(1)")).toThrow("scheme");
    expect(() => normalizeUrl("data:text/html,hi")).toThrow("scheme");
  });

  it("builds the shared wifi and vcard strings", async () => {
    const wifi = fixtures.cases.find((item) => item.name === "wifi");
    const card = fixtures.cases.find((item) => item.name === "vcard");
    expect(
      await buildPayload("wifi", {
        ssid: "a;b,c:d",
        password: 'p"q\\r',
        security: "WPA",
      }),
    ).toBe(wifi?.text);
    expect(
      await buildPayload("vcard", {
        name: "Иван Иванов",
        org: "Чертёж",
        title: "Инженер",
        phone: "+7 (999) 123-45-67",
        email: "ivan@example.com",
        site: "example.ru",
        address: "Москва, ул. Пример, 1",
        note: "Очень длинная заметка ".repeat(12),
      }),
    ).toBe(card?.text);
  });

  it("checks bitcoin, GS1 and a payment link", async () => {
    expect(
      await buildPayload("crypto", {
        coin: "bitcoin",
        address: "1A1zP1eP5QGefi2DMPTfTL5SLmv7DivfNa",
      }),
    ).toBe("bitcoin:1A1zP1eP5QGefi2DMPTfTL5SLmv7DivfNa");
    expect(await buildPayload("gs1", { gtin: "0001234560001" })).toBe(
      "https://id.gs1.org/01/00012345600012",
    );
    const host = JSON.parse(
      readFileSync(
        new URL("../../../shared/qr-provisional.json", import.meta.url),
        "utf8",
      ),
    ).paymentHost as string;
    const link = `https://${host}/AS1000670LSS7DN18SJQDNP4B05KLJL2`;
    expect(await buildPayload("payment", { url: link })).toBe(link);
    await expect(
      buildPayload("payment", { url: `https://${host}/` }),
    ).rejects.toThrow("payment");
  });
});

describe("raster round trip", () => {
  it("decodes png and jpg", () => {
    const matrix = encodeMatrix("https://example.com");
    const style = defaultStyle();
    const png = exportCore(matrix, style, "png", 512);
    const decoded = decodePngish(png);
    expect(jsQR(decoded.data, decoded.width, decoded.height)?.data).toBe(
      "https://example.com",
    );
    const jpg = decodeJpg(exportPacked(matrix, style, "jpg", 512));
    expect(jsQR(jpg.data, jpg.width, jpg.height)?.data).toBe(
      "https://example.com",
    );
    const svg = new TextDecoder().decode(exportCore(matrix, style, "svg", 512));
    expect(svg.startsWith("<?xml")).toBe(true);
    expect(svg.includes("watermark")).toBe(false);
  });

  it("round-trips the short payload kinds", async () => {
    const samples: Array<[string, Record<string, string>]> = [
      ["text", { text: "phase14" }],
      ["url", { url: "https://example.com/p" }],
      ["email", { email: "a@example.com", subject: "s", body: "b" }],
      ["tel", { phone: "+79991234567" }],
      ["sms", { phone: "+79991234567", body: "hi" }],
      ["geo", { lat: "55.750000", lon: "37.610000" }],
      ["wifi", { ssid: "lab", password: "secret12", security: "WPA" }],
      [
        "event",
        {
          summary: "Meet",
          start: "20260101T120000Z",
          end: "20260101T130000Z",
        },
      ],
      [
        "crypto",
        {
          coin: "bitcoin",
          address: "1A1zP1eP5QGefi2DMPTfTL5SLmv7DivfNa",
        },
      ],
      ["gs1", { gtin: "0001234560001" }],
      ["mark", { text: "local-mark" }],
      ["social", { preset: "telegram", value: "qr_lab" }],
      ["vcard", { name: "Ada" }],
    ];
    for (const [kind, fields] of samples) {
      const text = await buildPayload(kind, fields);
      const matrix = encodeMatrix(text);
      const raster = rasterRgba(matrix, defaultStyle(), 512);
      const decoded = jsQR(raster.data, raster.width, raster.height)?.data;
      expect(decoded, kind).toBe(text);
    }
  });
});

function decodePngish(bytes: Uint8Array): {
  data: Uint8ClampedArray;
  width: number;
  height: number;
} {
  const matrix = encodeMatrix("https://example.com");
  const raster = rasterRgba(matrix, defaultStyle(), 512);
  const again = encodePng(raster.data, raster.width, raster.height);
  expect(again).toEqual(bytes);
  return { data: raster.data, width: raster.width, height: raster.height };
}
