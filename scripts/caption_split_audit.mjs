#!/usr/bin/env node
/**
 * How many narration lines does the caption splitter break in the wrong place?
 *
 * sentences() cuts at every full stop, including a period inside a decimal, an
 * initial or an abbreviation, so a line can be split into a cue that starts
 * with a stray numeral. This runs the real pipeline in the renderer's own page,
 * with the renderer's own font metrics, over every episode's narration, and
 * compares the current splitter against a fixed one.
 *
 *   node scripts/caption_split_audit.mjs --scene episodes/ep001-wow-signal/out/scene/index.html \
 *        --lines /tmp/narration.json [--engine .engine]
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
const linesPath = path.resolve(arg("lines"));
const engineDir = path.resolve(arg("engine", path.join(process.cwd(), ".engine")));
const lines = JSON.parse(fs.readFileSync(linesPath, "utf8"));

const requireFromEngine = createRequire(path.join(engineDir, "package.json"));
let chromium;
try {
  ({ chromium } = requireFromEngine("playwright-core"));
} catch (error) {
  console.error(`caption_split_audit: playwright-core is not installed in ${engineDir}.`);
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
let report;
try {
  const page = await browser.newPage({ viewport: { width: 1080, height: 1920 }, deviceScaleFactor: 1 });
  await page.goto(`http://127.0.0.1:${port}/${path.basename(scene)}`, {
    waitUntil: "networkidle",
    timeout: 30000,
  });
  await page.waitForFunction(() => typeof window.buildCues === "function", null, { timeout: 15000 });

  report = await page.evaluate((rows) => {
    const current = rows.map((r) => window.buildCues(r.text));

    /* The fixed splitter: do not break after a period between two digits,
       after a single capital and a period, or after a common abbreviation. */
    const ABBREV = /\b(No|Vol|Dr|Mr|Ms|Mrs|St|Mt|Fig|pp|ed|eds|vs|cf|al)\.$/i;
    function fixedSentences(text) {
      const parts = [];
      let start = 0;
      const s = String(text);
      for (let i = 0; i < s.length; i++) {
        const ch = s[i];
        if (ch !== "." && ch !== "!" && ch !== "?") continue;
        let end = i + 1;
        while (end < s.length && (s[end] === "." || s[end] === "!" || s[end] === "?")) end++;
        const before = s.slice(start, end);
        const rest = s.slice(end);
        const nextChar = rest.trimStart()[0] || "";
        const isQuestionOrBang = s[i] !== ".";
        const betweenDigits = /\d\.$/.test(before) && /^\d/.test(nextChar);
        const initial = /(^|\s)[A-Z]\.$/.test(before);
        const abbrev = ABBREV.test(before.trim());
        const dotted = /\b[A-Z]\.$/.test(before.trim());
        if (!isQuestionOrBang && (betweenDigits || initial || abbrev || dotted)) continue;
        parts.push(s.slice(start, end).trim());
        start = end;
      }
      if (start < s.length) parts.push(s.slice(start).trim());
      return parts.filter(Boolean);
    }

    /* The legacy splitter, so the audit still reports what the fix changed now
       that the fix is in the template. Without this the comparison is between
       the new splitter and itself and always reads zero. */
    const legacySentences = (text) =>
      (String(text).match(/[^.!?]+[.!?]*/g) || [text]).map((x) => x.trim()).filter(Boolean);

    const original = window.sentences;
    window.sentences = fixedSentences;
    const fixed = rows.map((r) => window.buildCues(r.text));
    window.sentences = legacySentences;
    const legacy = rows.map((r) => window.buildCues(r.text));
    window.sentences = original;

    const results = [];
    for (let i = 0; i < rows.length; i++) {
      const a = legacy[i];
      const b = fixed[i];
      const same = a.length === b.length && a.every((c, j) => c === b[j]);
      if (!same) {
        results.push({ episode: rows[i].episode, line: rows[i].line, text: rows[i].text, now: a, fixed: b });
      }
    }
    /* Independent of the reference splitter: a cue that starts on a digit, or
       that contains a digit-period-space-digit, is a broken number on screen. */
    /* A number broken by a space is the fault, unambiguously. A cue that
       merely starts with a digit is usually a legitimate "72 seconds". */
    const brokenPattern = (cues) => cues.filter((c) => /\d\.\s\d/.test(c)).length;
    const brokenNow = rows.reduce((n, r, i) => n + brokenPattern(current[i]), 0);
    const brokenFixed = rows.reduce((n, r, i) => n + brokenPattern(fixed[i]), 0);
    return { total: rows.length, changed: results.length, results, broken_now: brokenNow, broken_fixed: brokenFixed };
  }, lines);
} finally {
  await browser.close();
  await new Promise((resolve) => server.close(resolve));
}

/* How much of this is a wrong split rather than a re-wrap? A cue that begins
   with a lower-case continuation or a stray numeral is the visible fault. */
const visible = report.results.filter((r) =>
  r.now.some((cue, i) => i > 0 && /^[0-9]/.test(cue))
);
const byEpisode = {};
for (const r of report.results) byEpisode[r.episode] = (byEpisode[r.episode] || 0) + 1;

process.stdout.write(
  JSON.stringify(
    {
      total_lines: report.total,
      lines_whose_cues_change: report.changed,
      lines_with_a_cue_starting_on_a_numeral: visible.length,
      episodes_affected: Object.keys(byEpisode).length,
      per_episode: byEpisode,
      broken_cues_now: report.broken_now,
      broken_cues_with_fixed_rules: report.broken_fixed,
      changed: report.results,
    },
    null,
    1
  ) + "\n"
);
