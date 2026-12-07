import assert from "node:assert/strict";
import { describe, it } from "vitest";
import {
  barcodeSymbologies,
  code128Check,
  code39Check,
  ean13Check,
  encodeBarcode,
} from "./barcode";
import { encodeMatrix } from "./matrix";
import { buildPayload } from "./payloads";
import { provisional } from "./provisional";
import { reviewTargets, routeReview } from "./reviews";
import { decodeRaster } from "./scan";
import { accountKeyOk, buildGost, validateGost } from "./gost";
import { sbpFromRequisites } from "./sbp";
import { wifiCardFits } from "./wifi-sheet";

const ACCOUNT = "40702810900000000000";
const VALID = {
  name: "ООО Ромашка",
  personalAcc: ACCOUNT,
  bankName: "Банк Чертёж",
  bic: "044525225",
  correspAcc: "30101810100000000000",
  sum: "15000",
  purpose: "Оплата заказа",
  payeeInn: "7707083893",
  kpp: "773601001",
  cbc: "18210102010011000110",
  oktmo: "45382000",
};

describe("phase 11 rules", () => {
  it("builds a GOST string and blocks a bad account key", async () => {
    const text = buildGost(VALID);
    assert.equal(text.startsWith("ST00012|"), true);
    assert.equal(text.includes(`PersonalAcc=${ACCOUNT}`), true);
    assert.equal(accountKeyOk("044525225", ACCOUNT), true);
    assert.equal(validateGost(VALID).critical.length, 0);
    assert.equal(
      validateGost({
        ...VALID,
        personalAcc: "40702810000000000000",
      }).critical.some((item) => item.code === "key"),
      true,
    );
    await assert.rejects(() => buildPayload("gost", { ...VALID, sum: "10.5" }));
    const zero = validateGost({ ...VALID, sum: "0" });
    assert.equal(zero.critical.length, 0);
    assert.equal(
      zero.warnings.some((item) => item.code === "sum-zero"),
      true,
    );
  });

  it("refuses to invent an SBP link", async () => {
    const host = provisional.paymentHost;
    const link = `https://${host}/AS1000670LSS7DN18SJQDNP4B05KLJL2`;
    assert.equal(await buildPayload("payment", { url: link }), link);
    await assert.rejects(
      () =>
        buildPayload("payment", {
          url: link,
          personalAcc: ACCOUNT,
          bic: "044525225",
        }),
      /sbp-requisites/,
    );
    assert.throws(
      () => sbpFromRequisites({ personalAcc: ACCOUNT }),
      /sbp-requisites/,
    );
    await assert.rejects(() => buildPayload("payment", { url: ACCOUNT }));
  });

  it("keeps platform presets as address templates", async () => {
    assert.equal(
      await buildPayload("social", { preset: "rutube", value: "abc_1" }),
      "https://rutube.ru/video/abc_1",
    );
    assert.equal(
      await buildPayload("social", {
        preset: "cz",
        value: "https://example.com/pack",
      }),
      "https://example.com/pack",
    );
    await assert.rejects(() =>
      buildPayload("social", { preset: "cz", value: "010460000000000021" }),
    );
    assert.equal(routeReview(5), "positive");
    assert.equal(routeReview(2), "private");
    const marker = "yq" + "rid";
    assert.throws(() => reviewTargets([`https://example.com/?${marker}=1`]));
    assert.equal(provisional.reviewsPublished, false);
    assert.equal(provisional.leadsEnabled, false);
    assert.equal(wifiCardFits("a5"), true);
    assert.equal(wifiCardFits("a6"), true);
  });

  it("checks linear barcode digits", () => {
    assert.deepEqual(barcodeSymbologies(), [
      "ean13",
      "ean8",
      "upca",
      "code128",
      "code39",
      "itf",
    ]);
    assert.equal(ean13Check("590123412345"), "7");
    assert.equal(encodeBarcode("ean13", "590123412345").text, "5901234123457");
    assert.equal(code39Check("ABC"), "X");
    assert.equal(code128Check([40, 41]), 20);
    assert.equal(encodeBarcode("upca", "03600029145").check, "2");
  });

  it("reads a QR from a local raster", async () => {
    const matrix = encodeMatrix("https://example.com/local");
    const scale = 8;
    const side = matrix.size * scale;
    const data = new Uint8ClampedArray(side * side * 4);
    data.fill(255);
    matrix.modules.forEach((row, y) => {
      row.forEach((cell, x) => {
        if (!cell) {
          return;
        }
        for (let dy = 0; dy < scale; dy += 1) {
          for (let dx = 0; dx < scale; dx += 1) {
            const px = x * scale + dx;
            const py = y * scale + dy;
            const index = (py * side + px) * 4;
            data[index] = 0;
            data[index + 1] = 0;
            data[index + 2] = 0;
          }
        }
      });
    });
    assert.equal(
      await decodeRaster(data, side, side),
      "https://example.com/local",
    );
  });
});
