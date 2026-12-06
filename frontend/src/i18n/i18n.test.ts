import assert from "node:assert/strict";
import { describe, it } from "vitest";
import { DEFAULT_LOCALE, TABLES, translate } from "./index";

describe("dictionaries", () => {
  it("uses Russian as the default and keeps both catalogs aligned", () => {
    assert.equal(DEFAULT_LOCALE, "ru");
    assert.deepEqual(
      Object.keys(TABLES.ru).sort(),
      Object.keys(TABLES.en).sort(),
    );
    for (const key of Object.keys(TABLES.ru)) {
      assert.ok(TABLES.ru[key].trim());
      assert.ok(TABLES.en[key].trim());
    }
    assert.equal(translate("ru", "app.title"), "QR-сайт");
    assert.notEqual(translate("en", "app.title"), translate("ru", "app.title"));
  });
});
