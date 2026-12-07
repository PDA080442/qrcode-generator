import assert from "node:assert/strict";
import { readdirSync, readFileSync } from "node:fs";
import { join } from "node:path";
import { fileURLToPath } from "node:url";
import { describe, it } from "vitest";
import { DEFAULT_LOCALE, TABLES, translate } from "./index";

function sourceKeys(dir: string): string[] {
  const keys: string[] = [];
  for (const entry of readdirSync(dir, { withFileTypes: true })) {
    const path = join(dir, entry.name);
    if (entry.isDirectory()) {
      keys.push(...sourceKeys(path));
      continue;
    }
    if (!/\.tsx?$/.test(entry.name) || entry.name.includes(".test.")) {
      continue;
    }
    const text = readFileSync(path, "utf8");
    for (const match of text.matchAll(/\bt\(\s*["']([^"']+)["']/g)) {
      keys.push(match[1]);
    }
  }
  return keys;
}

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

  it("resolves every static t() key used by the interface", () => {
    const root = fileURLToPath(new URL("..", import.meta.url));
    const keys = sourceKeys(root);
    assert.ok(keys.includes("editor.download"));
    for (const key of keys) {
      assert.equal(translate("ru", key) === key, false, key);
      assert.equal(translate("en", key) === key, false, key);
    }
  });
});
