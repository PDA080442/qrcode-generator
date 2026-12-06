import fs from "node:fs";
import path from "node:path";

const dist = path.resolve("dist");
const html = fs.readFileSync(path.join(dist, "index.html"), "utf8");
const match = html.match(/src="([^"]+)"/);
if (!match) {
  console.error("entry script is missing from dist/index.html");
  process.exit(1);
}

const entryRelative = match[1].replace(/^\/app\//, "");
const entryName = path.basename(entryRelative);
const entry = fs.readFileSync(path.join(dist, entryRelative), "utf8");
const assets = fs.readdirSync(path.join(dist, "assets"));
const markers = ["PHASE1_THREE_CHUNK", "PHASE1_PIXI_CHUNK"];
const homes = [];

for (const marker of markers) {
  if (entry.includes(marker)) {
    console.error(`${marker} is inside the entry chunk`);
    process.exit(1);
  }
  const home = assets.find((name) => {
    if (name === entryName) {
      return false;
    }
    const text = fs.readFileSync(path.join(dist, "assets", name), "utf8");
    return text.includes(marker);
  });
  if (!home) {
    console.error(`${marker} was not emitted outside the entry chunk`);
    process.exit(1);
  }
  homes.push(home);
}

if (homes[0] === homes[1]) {
  console.error("Three and Pixi markers landed in the same chunk");
  process.exit(1);
}

console.log(`engine chunks: ${homes.join(", ")}`);
