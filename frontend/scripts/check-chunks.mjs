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
for (const name of [
  "engine-three",
  "engine-pixi",
  "engine-mockups",
  "engine-simulator",
]) {
  if (html.includes(name)) {
    console.error(`${name} is preloaded by the 2D page`);
    process.exit(1);
  }
}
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
  'from"./engine-three',
  'from"./engine-pixi',
  "from'./engine-three",
  "from'./engine-pixi",
]) {
  if (entry.includes(marker)) {
    console.error(`${marker} is inside the 2D editor entry`);
    process.exit(1);
  }
}
for (const piece of ["studio-", "mockups-", "simulator-", "layer-"]) {
  if (!entry.includes(piece)) {
    console.error(`2D entry is missing a dynamic import of ${piece}`);
    process.exit(1);
  }
}
console.log(`2D editor entry gzip ${gzip}; budget ${budget}`);
console.log(
  `provisional studioFpsCap ${settings.studioFpsCap}; editorInteractiveMs ${settings.editorInteractiveMs}`,
);
const assets = fs
  .readdirSync(path.join(dist, "assets"))
  .filter((name) => name.endsWith(".js"));
for (const name of assets.sort()) {
  const bytes = zlib.gzipSync(
    fs.readFileSync(path.join(dist, "assets", name)),
  ).length;
  console.log(`chunk ${name} gzip ${bytes}`);
}
for (const prefix of [
  "engine-three",
  "engine-pixi",
  "studio-",
  "mockups-",
  "simulator-",
  "layer-",
]) {
  if (!assets.some((name) => name.startsWith(prefix))) {
    console.error(`missing chunk ${prefix}`);
    process.exit(1);
  }
}
