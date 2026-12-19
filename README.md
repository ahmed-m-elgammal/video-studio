# video-studio

A studio for one channel: short vertical films about real things, made from a story, with the record of what is true kept next to the film.

The unit is an episode. An episode is a folder. Everything about it lives in that folder and nothing about any other episode does: the narration, the timings, the shot list, the sources, the render. To make the next film you copy the shape of the last one and change the story. Nothing else in the repo moves.

```
episodes/
  _template/                  the shape of an episode, copied for each new one
  ep001-wow-signal/           one finished episode, filled in
```

## How an episode gets made

Four steps, in this order, and each one refuses to run if the one before it is unfinished.

**1. Scaffold it.** Actions → *New episode*, or:

```bash
python scripts/new_episode.py --title "The Wow! Signal" --slug wow-signal --brief "On 15 August 1977 a radio telescope in Ohio heard something for 72 seconds and never heard it again."
```

That creates `episodes/ep001-wow-signal/` from `_template/`, numbered one past the highest episode already there, with `episode.yaml` filled from what you passed in. The number is derived, never typed.

**2. Write it.** Three files, in this order:

- `script.md`: the narration, one block per line, each with the time it starts.
- `sources.md`: every factual claim, with the URL that proves it.
- `shots.yaml`: one shot per stretch of narration.

The script marks claims with a footnote: `...for 72 seconds.[^bigear-72s]`. The marker names an entry in `sources.md`. The words are what gets spoken; the markers are stripped before the voice is made.

**3. Render it.** Actions → *Render episode*, or:

```bash
python scripts/render_episode.py episodes/ep001-wow-signal
```

This runs the source check, writes `out/scene/index.html` from `shots.yaml`, synthesises each line at its declared time, mixes voice and music, and renders `out/wow-signal.mp4` with the pinned engine. `--dry-run` writes the scene and prints the commands without spending ten minutes on frames.

**4. Publish it.** Actions → *Publish episode*, or:

```bash
python scripts/upload_youtube.py --episode episodes/ep001-wow-signal --video episodes/ep001-wow-signal/out/wow-signal.mp4
```

The title, description, tags, privacy and schedule come from `episode.yaml`. The source list at the bottom of the description is built from `sources.md`. There is no title flag, on purpose: the words that go on YouTube are the words in the repo.

## The gate

`scripts/check_sources.py` reads `script.md`, finds every claim marked `[^name]`, and fails if any of them has no matching entry in `sources.md`, if an entry has no URL, or if `episode.yaml` cites a source that does not exist. Render and publish both run it first, so an unsourced claim cannot reach a screen or a channel.

It cannot tell whether you marked every claim. That is the writer's discipline, and the review is reading `sources.md` against `script.md`. What it does is make a source-less claim impossible to ship quietly.

```bash
python scripts/check_sources.py episodes/*/
```

## An episode folder

| File | What it is |
| --- | --- |
| `episode.yaml` | The single source of truth: number, slug, title, description, tags, which sources to cite, privacy, schedule, style, duration, aspect, voice. |
| `script.md` | The narration, line by line, with its timings and its claim markers. |
| `shots.yaml` | The shot list the renderer consumes. |
| `sources.md` | Every factual claim in the script, each with a URL. |
| `README.md` | What it is, what state it is in. |
| `out/` | Renders land here. Git-ignored. |

## Shots

A shot is a stretch of time and a kind. `shots.yaml` has to cover the episode from 0 to its duration with no gap and no overlap; the renderer refuses otherwise, because a gap is a black frame nobody planned.

| Kind | What it draws |
| --- | --- |
| `title` | A kicker, one display line, an underline, an optional sub-line. |
| `counter` | A number counting from `from` to `to`, with a unit. |
| `progress` | A bar filling across the shot, split into cells. |
| `stat` | One large value, a caption, an optional bar. |
| `lines` | Rows of text appearing one after another. |
| `record` | A column of characters with a value bar beside each, optionally circled, with a margin note. |
| `spectrum` | A noise floor with one spike, an axis label and a band bracket. |
| `timeline` | A baseline of ticks filling in, with end labels. |
| `card` | A framed document card: title, authors, venue, date, stamp. |
| `finale` | Two or three large closing lines. |
| `still` | A plain paragraph. |

The look is fixed in `scripts/scene_template.html`: near-black field, off-white type, one red accent, thin rules, a small kicker top-left, the timecode bottom-right, captions in the lower third. Change the template to change the look for every episode; change `shots.yaml` to change one film.

`episode.yaml` also sets `style` (the engine's style name, recorded for reference), `bgm` (one of the engine's procedural beds) and `voice` / `rate`.

## The three workflows

All `workflow_dispatch`, all in `.github/workflows/`.

| Workflow | Inputs | What it does |
| --- | --- | --- |
| `new-episode.yml` | brief, slug, title, tags | Scaffolds the folder and commits it back. |
| `render.yml` | episode, fps | Renders and keeps the mp4 as the `episode-mp4` artifact for 30 days. |
| `publish.yml` | episode, video path or render run, privacy, publish_at, dry_run | Uploads with metadata from `episode.yaml`. |

## What runs where

Locally you need Python 3.10+, Node 22, `npm`, `ffmpeg`, and Chrome or Chromium. The engine is cloned into `.engine/` at the commit pinned in `scripts/render_episode.py` on the first render, so a laptop and CI run the same code.

The one-time Google Cloud setup, and the three repository secrets the publish workflow needs, are in [SETUP.md](SETUP.md).

## What is tested, and what is not

Honest status, because a studio you cannot trust is worse than a script.

Tested here, end to end:

- `new_episode.py` scaffolds a folder, numbers it, fills `episode.yaml`, and refuses a bad slug or a missing brief.
- `check_sources.py` passes ep001, and fails a script with a marker that has no entry, an entry with no URL, a citation `episode.yaml` does not define, out-of-order timings, and a line that starts after the episode ends.
- `render_episode.py` rendered a six-second test episode through the real engine: each line was voiced, placed at its declared time, mixed with the music bed, and muxed into a 1080x1920 H.264 + AAC file with the audio present (mean -17.8 dB, peak -1.5 dB). The full 60-second ep001 render runs the same code path and the same scene; it is a few minutes of frames and was not finished inside the build's two-minute command window.
- The scene library was inspected frame by frame across ep001, at least once per shot kind, and the frames were fixed where they were wrong: captions used to be cut off at three lines, the record shot highlighted the wrong row, and the circle overlapped its own label.
- `upload_youtube.py --dry-run` builds the exact request body from `episode.yaml` and `sources.md` without touching the network.

Not tested here:

- A render on GitHub's runners. The wiring is real (the engine's own CLI, at a pinned commit, plus a Chromium download) but no episode has been rendered by `render.yml` yet. The first run is the test, and it is the one thing most likely to need a fix.
- A real upload. There is no channel secret in this repo, so the upload path has been exercised only up to the request body.
- The voice by ear. The audio was measured, not listened to. `edge-tts` also needs network access at render time; if it is blocked the engine falls back to a local voice and the render still completes.
