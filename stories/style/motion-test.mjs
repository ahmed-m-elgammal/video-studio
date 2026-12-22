#!/usr/bin/env node
/* Render one beat as frames, from the same template that renders the stills.
   node motion-test.mjs --scene 2 --seconds 10 --fps 30 --out /tmp/mf */

import fs from "node:fs";
import path from "node:path";
import { createRequire } from "node:module";

const arg = (name, fallback) => {
  const i = process.argv.indexOf("--" + name);
  return i >= 0 && i + 1 < process.argv.length ? process.argv[i + 1] : fallback;
};

const scene = Number(arg("scene", "2"));
const seconds = Number(arg("seconds", "10"));
const fps = Number(arg("fps", "30"));
const outDir = path.resolve(arg("out", "/tmp/mf"));
const engine = path.resolve(arg("engine", path.join(process.cwd(), ".engine")));
const template = path.join(path.dirname(new URL(import.meta.url).pathname), "story-template.html");

fs.mkdirSync(outDir, { recursive: true });

const requireFromEngine = createRequire(path.join(engine, "package.json"));
const { chromium } = requireFromEngine("playwright-core");

const browser = await chromium.launch({
  executablePath: process.env.CHROME_PATH || "/usr/bin/google-chrome",
  args: ["--no-sandbox", "--disable-gpu"],
});
const page = await browser.newPage({ viewport: { width: 1080, height: 1920 }, deviceScaleFactor: 1 });

const total = Math.round(seconds * fps);
for (let i = 0; i < total; i++) {
  const t = (i / fps).toFixed(4);
  await page.goto(`file://${template}?scene=${scene}&t=${t}`);
  await page.screenshot({ path: path.join(outDir, `f${String(i).padStart(4, "0")}.png`) });
  if (i % 60 === 0) process.stdout.write(`${i}/${total} `);
}
await browser.close();
console.log(`\n${total} frames -> ${outDir}`);
