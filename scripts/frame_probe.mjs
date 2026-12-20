#!/usr/bin/env node
/**
 * Render single frames out of one scene at chosen times.
 *
 * Two jobs, one script: looking at frames while working on a film, and proving
 * that the same episode draws the same pixels twice. It prints a JSON manifest
 * with a SHA-256 per frame so a caller can compare two runs without decoding
 * anything.
 *
 *   node scripts/frame_probe.mjs --scene out/scene/index.html \
 *        --times 0.5,4,17.2 --out /tmp/frames [--engine .engine]
 *
 * The scene is served over loopback rather than opened as a file, because the
 * engine's own renderer serves it the same way and a frame should be produced
 * under the conditions the film is actually made in.
 */

import fs from "node:fs";
import http from "node:http";
import path from "node:path";
import crypto from "node:crypto";
import { createRequire } from "node:module";

function arg(name, fallback) {
  const i = process.argv.indexOf("--" + name);
  return i >= 0 && i + 1 < process.argv.length ? process.argv[i + 1] : fallback;
}

const scene = path.resolve(arg("scene"));
const outDir = path.resolve(arg("out", "/tmp/frames"));
const engineDir = path.resolve(arg("engine", path.join(process.cwd(), ".engine")));
const width = Number(arg("width", "1080"));
const height = Number(arg("height", "1920"));
const times = String(arg("times", "0"))
  .split(",")
  .map((v) => Number(v))
  .filter((v) => Number.isFinite(v));

if (!fs.existsSync(scene)) {
  console.error(`frame_probe: no scene at ${scene}`);
  process.exit(2);
}

/* playwright-core is installed by the engine, not by this repo, so it is
   resolved from the engine's own node_modules rather than by bare specifier. */
const requireFromEngine = createRequire(path.join(engineDir, "package.json"));
let chromium;
try {
  ({ chromium } = requireFromEngine("playwright-core"));
} catch (error) {
  console.error(
    `frame_probe: playwright-core is not installed in ${engineDir}. ` +
      "Run scripts/render_episode.py once (it installs the engine), or npm install there."
  );
  process.exit(2);
}

function findChrome() {
  if (process.env.CHROME_PATH && fs.existsSync(process.env.CHROME_PATH)) return process.env.CHROME_PATH;
  for (const candidate of [
    "/usr/bin/google-chrome",
    "/usr/bin/google-chrome-stable",
    "/usr/bin/chromium",
    "/usr/bin/chromium-browser",
    "/snap/bin/chromium",
  ]) {
    if (fs.existsSync(candidate)) return candidate;
  }
  return null;
}

const sceneDir = path.dirname(scene);
const server = http.createServer((request, response) => {
  const rel = decodeURIComponent((request.url || "/").split("?")[0]);
  const file = path.join(sceneDir, rel === "/" ? path.basename(scene) : rel);
  fs.readFile(file, (error, data) => {
    if (error) {
      response.writeHead(404);
      response.end("not found");
      return;
    }
    response.writeHead(200, { "Content-Type": "text/html; charset=utf-8" });
    response.end(data);
  });
});

await new Promise((resolve) => server.listen(0, "127.0.0.1", resolve));
const port = server.address().port;

fs.mkdirSync(outDir, { recursive: true });

const launchOptions = {
  headless: true,
  args: [
    "--no-sandbox",
    "--disable-dev-shm-usage",
    "--font-render-hinting=none",
    "--hide-scrollbars",
    "--mute-audio",
  ],
};
const chrome = findChrome();
if (chrome) launchOptions.executablePath = chrome;

const browser = await chromium.launch(launchOptions);
const manifest = { scene, width, height, frames: [] };
try {
  const page = await browser.newPage({ viewport: { width, height }, deviceScaleFactor: 1 });
  await page.goto(`http://127.0.0.1:${port}/${path.basename(scene)}`, {
    waitUntil: "networkidle",
    timeout: 30000,
  });
  await page.waitForFunction(() => window.READY === true && typeof window.seekTo === "function", null, {
    timeout: 15000,
  });
  manifest.duration = await page.evaluate(() => window.DUR);
  for (const t of times) {
    await page.evaluate((sec) => window.seekTo(sec), t);
    const buffer = await page.screenshot({ type: "png" });
    const name = `t${t.toFixed(3)}.png`;
    fs.writeFileSync(path.join(outDir, name), buffer);
    manifest.frames.push({
      t,
      file: path.join(outDir, name),
      sha256: crypto.createHash("sha256").update(buffer).digest("hex"),
      bytes: buffer.length,
    });
  }
} finally {
  await browser.close();
  await new Promise((resolve) => server.close(resolve));
}

process.stdout.write(JSON.stringify(manifest, null, 1) + "\n");
