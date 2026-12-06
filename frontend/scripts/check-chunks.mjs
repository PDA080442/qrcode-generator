import fs from "node:fs";
import path from "node:path";
import zlib from "node:zlib";

const settings = JSON.parse(
  fs.readFileSync(path.resolve("../shared/qr-provisional.json"), "utf8"),
);
const budget = settings.editorEntryGzipBudget;
const loader = fs.readFileSync(path.resolve("src/engines/load.ts"), "utf8");
if (!/import\(\s*["']\.\/three["']\s*\)/.test(loader)) {
  console.error("load.ts must keep a dynamic import of ./three");
  process.exit(1);
}
if (!/import\(\s*["']\.\/pixi["']\s*\)/.test(loader)) {
  console.error("load.ts must keep a dynamic import of ./pixi");
  process.exit(1);
}

const dist = path.resolve("dist");
const html = fs.readFileSync(path.join(dist, "index.html"), "utf8");
const match = html.match(/src="([^"]+)"/);
if (!match) {
  console.error("entry script is missing from dist/index.html");
  process.exit(1);
}
const entryRelative = match[1].replace(/^\/app\//, "");
const entry = fs.readFileSync(path.join(dist, entryRelative), "utf8");
const gzip = zlib.gzipSync(entry).length;
if (gzip > budget) {
  console.error(
    `2D editor entry is ${gzip} bytes gzipped; budget is ${budget}`,
  );
  process.exit(1);
}
for (const marker of [
  "PHASE1_THREE_CHUNK",
  "PHASE1_PIXI_CHUNK",
  "engines/three",
  "engines/pixi",
]) {
  if (entry.includes(marker)) {
    console.error(`${marker} is inside the 2D editor entry`);
    process.exit(1);
  }
}
console.log(`2D editor entry gzip ${gzip}; budget ${budget}`);
