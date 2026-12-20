#!/usr/bin/env node
/**
 * Measure every string the scene draws, with the renderer's own font metrics.
 *
 * A line is either too wide for the frame or it is not, and looking at a frame
 * at the wrong moment gives a false positive while looking at a sample gives a
 * false negative. This wraps the canvas text calls, seeks to the end of each
 * shot's hold. By default it reports the strings whose transformed bounding box
 * leaves the frame; with --list it reports every string it drew, which is how
 * you prove a text slot is implemented rather than merely accepted.
 *
 *   node scripts/measure_text.mjs --scene out/scene/index.html \
 *        --times 2.4,6.1,13.3 --engine .engine [--margin 90] [--list]
 */

import fs from "node:fs";
import http from "node:http";
import path from "node:path";
import { createRequire } from "node:module";

function arg(name, fallback) {
  const i = process.argv.indexOf("--" + name);
  return i >= 0 && i + 1 < process.argv.length ? process.argv[i + 1] : fallback;
}

const scene = path.resolve(arg("scene"));
const engineDir = path.resolve(arg("engine", path.join(process.cwd(), ".engine")));
const width = Number(arg("width", "1080"));
const height = Number(arg("height", "1920"));
const margin = Number(arg("margin", "0"));
/* `--list` prints every string with its box, not only the ones that overrun.
   Absence of an overrun is not evidence that a field drew: a slot that is not
   implemented and a slot that draws correctly produce the same empty report. */
const listAll = process.argv.includes("--list");
const times = String(arg("times", "0"))
  .split(",")
  .map((v) => Number(v))
  .filter((v) => Number.isFinite(v));

if (!fs.existsSync(scene)) {
  console.error(`measure_text: no scene at ${scene}`);
  process.exit(2);
}

const requireFromEngine = createRequire(path.join(engineDir, "package.json"));
let chromium;
try {
  ({ chromium } = requireFromEngine("playwright-core"));
} catch (error) {
  console.error(`measure_text: playwright-core is not installed in ${engineDir}.`);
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

const launchOptions = {
  headless: true,
  args: ["--no-sandbox", "--disable-dev-shm-usage", "--font-render-hinting=none", "--mute-audio"],
};
const chrome = findChrome();
if (chrome) launchOptions.executablePath = chrome;

const browser = await chromium.launch(launchOptions);
const report = { scene, width, height, margin, times: [], overruns: [] };
try {
  const page = await browser.newPage({ viewport: { width, height }, deviceScaleFactor: 1 });
  await page.goto(`http://127.0.0.1:${port}/${path.basename(scene)}`, {
    waitUntil: "networkidle",
    timeout: 30000,
  });
  await page.waitForFunction(() => window.READY === true && typeof window.seekTo === "function", null, {
    timeout: 15000,
  });

  await page.evaluate(() => {
    window.__TEXT = [];
    const proto = CanvasRenderingContext2D.prototype;
    for (const name of ["fillText", "strokeText"]) {
      const original = proto[name];
      proto[name] = function (value, x, y, ...rest) {
        try {
          const m = this.getTransform();
          window.__TEXT.push({
            s: String(value),
            x,
            y,
            w: this.measureText(String(value)).width,
            align: this.textAlign || "start",
            font: this.font,
            m: [m.a, m.b, m.c, m.d, m.e, m.f],
          });
        } catch (error) {
          /* measuring must never break the draw */
        }
        return original.call(this, value, x, y, ...rest);
      };
    }
  });

  for (const t of times) {
    const calls = await page.evaluate((sec) => {
      window.__TEXT = [];
      window.seekTo(sec);
      return window.__TEXT;
    }, t);
    report.times.push({ t, calls: calls.length });
    for (const call of calls) {
      const size = Number((/(\d+(?:\.\d+)?)px/.exec(call.font) || [0, 0])[1]);
      let x0 = call.x;
      if (call.align === "center") x0 -= call.w / 2;
      else if (call.align === "right" || call.align === "end") x0 -= call.w;
      const x1 = x0 + call.w;
      const y0 = call.y - size;
      const y1 = call.y + size * 0.3;
      const [a, b, c, d, e, f] = call.m;
      const corners = [
        [x0, y0],
        [x1, y0],
        [x0, y1],
        [x1, y1],
      ].map(([px, py]) => [a * px + c * py + e, b * px + d * py + f]);
      const left = Math.min(...corners.map((p) => p[0]));
      const right = Math.max(...corners.map((p) => p[0]));
      const top = Math.min(...corners.map((p) => p[1]));
      const bottom = Math.max(...corners.map((p) => p[1]));
      const bad = left < margin - 0.5 || right > width - margin + 0.5;
      if (listAll) {
        report.strings = report.strings || [];
        report.strings.push({
          t,
          text: call.s,
          font: call.font,
          left: Math.round(left),
          right: Math.round(right),
          top: Math.round(top),
          bottom: Math.round(bottom),
        });
      }
      if (bad) {
        report.overruns.push({
          t,
          text: call.s,
          font: call.font,
          left: Math.round(left),
          right: Math.round(right),
          top: Math.round(top),
          bottom: Math.round(bottom),
          overBy: Math.round(Math.max(0 - left, right - width)),
        });
      }
    }
  }
} finally {
  await browser.close();
  await new Promise((resolve) => server.close(resolve));
}

const seen = new Set();
report.overruns = report.overruns.filter((o) => {
  const key = `${o.text}|${o.font}`;
  if (seen.has(key)) return false;
  seen.add(key);
  return true;
});

process.stdout.write(JSON.stringify(report, null, 1) + "\n");
if (report.overruns.length) process.exitCode = 1;
