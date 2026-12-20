# video-studio

A studio for one channel: short vertical films about real things, made from a story, with the record of what is true kept next to the film.

## The rule

Every episode is about a signal somebody actually recorded and nobody has explained. A real measurement, from a real instrument, with a primary document behind it. That is the whole premise and it does not bend.

Two things hold every film up, and both have to be there before it is written. **One number**, because a number is what a viewer can hold: 72 seconds, 4625 kilohertz, six times louder than predicted, 58 seconds observed. And **the document**, because the film argues from the paper, the press release or the log rather than from the retelling. An episode with a mood and no number is a vibe. An episode with a number and no document is a rumour.

The trap in this niche is the ending where the answer is that we may never know. It is cheap, every channel in this space does it, and it is not true often enough to carry a film. So the films here do not end there. They end on the split between what was recorded and what was claimed about it:

- The measurement stands. The source does not.
- The candidate stands. The claim does not.
- The buzz continues. The doomsday story does not.

That split is the format. The middle of the film spends its time taking a popular explanation apart, and the last frame is the thing that can still be observed. It also sets what is out of scope: a story with a settled answer is not an episode, which is why the Bloop was cut, and a story whose only content is that it is unexplained is not an episode either.

Every story has to clear one test before it gets written: **would a channel in this niche already have made this, the same way?** If yes, it is not ours to make. Find the one that is adjacent to the obvious one and take that instead.

## The records

Twenty-one films, sixty seconds each. Each opens on one number and closes on the split between what was recorded and what was claimed about it.

- **ep001 · The Wow! Signal** — opens on *72 seconds.* — closes on *The record stands. The signal does not.*
- **ep002 · UVB-76: The Buzzer** — opens on *4625 kilohertz.* — closes on *The buzz continues. The doomsday story does not.*
- **ep003 · The Space Roar** — opens on *Six times.* — closes on *The measurement stands. The source does not.*
- **ep004 · The Russian Woodpecker** — opens on *Ten taps a second.* — closes on *Thirteen years of taps. Every one a searchlight.*
- **ep005 · The Lincolnshire Poacher** — opens on *Seventeen frequencies.* — closes on *The tune stopped. Nobody ever said who was listening.*
- **ep006 · SHGb02+14a** — opens on *One minute.* — closes on *The candidate stands. The claim does not.*
- **ep007 · The Microwave at Parkes** — opens on *Forty-six times, the dish heard something that was not from the sky.* — closes on *The sky was a kitchen. The burst was not.*
- **ep008 · The Signal at 982 MHz** — opens on *Nine hundred and eighty-two megahertz.* — closes on *It found what it was built to find, then took it apart.*
- **ep009 · The Pioneer Anomaly** — opens on *Eight point seven four, times ten to the minus ten.* — closes on *With the recoil accounted for, no anomalous acceleration remains.*
- **ep010 · Fifty Millikelvin** — opens on *Fifty millikelvin.* — closes on *The excess is real. What makes it is not known.*
- **ep011 · Ten Bits per Second** — opens on *Ten bits per second.* — closes on *Seventy percent of the mission's objectives, met this way.*
- **ep012 · STENDEC** — opens on *Seven letters.* — closes on *The aircraft was found. The word was not.*
- **ep013 · Vrillon** — opens on *Two hundred pounds.* — closes on *The loophole closed. The voice was never named.*
- **ep014 · Thresher** — opens on *One hundred and twenty-nine.* — closes on *The inquiry named the joint. Nobody ever saw it fail.*
- **ep015 · Holding Our Own** — opens on *Twenty-nine men.* — closes on *Three findings. One ship.*
- **ep016 · It's Not an Aircraft** — opens on *Twenty years old.* — closes on *The record is a transcript. The water gave nothing back.*
- **ep017 · The Upsweep** — opens on *Nineteen ninety-one.* — closes on *Still detected on the equatorial arrays. Still unexplained.*
- **ep018 · The Bio-Duck** — opens on *Three point one seconds.* — closes on *The paper names the animal. It does not say what the sound is for.*
- **ep019 · The Volcano That Was Not There** — opens on *Eight hundred and twenty metres.* — closes on *One point three cubic kilometres of it drained out of a reservoir twenty-five to thirty-five kilometres down.*
- **ep020 · The Windsor Hum** — opens on *Thirty-five hertz.* — closes on *Ninety-nine percent, the lead researcher said. He considers it solved.*
- **ep021 · The Seneca Drums** — opens on *One hundred and seventy-six years.* — closes on *None of the researchers heard the gun.*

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

This runs the source check, writes `out/scene/index.html` from `shots.yaml`, synthesises each line at its declared time, mixes voice and music, and renders two files with the pinned engine: `out/wow-signal-master.mp4` to publish and `out/wow-signal-review.mp4` to look at. `--dry-run` writes the scene and prints the commands without spending ten minutes on frames.

**4. Publish it.** Actions → *Publish episode*, or:

```bash
python scripts/upload_youtube.py --episode episodes/ep001-wow-signal --video episodes/ep001-wow-signal/out/wow-signal-master.mp4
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
| `out/` | Renders land here as `<slug>-master.mp4` and `<slug>-review.mp4`. Git-ignored. |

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

The one person in every film is the Listener, and the Listener is two files: `assets/listener.svg` is the seated pose, `assets/listener-standing.svg` is the standing one for wide exterior shots. One character, two poses, the same construction. A shot picks a pose the way it picks a framing; it may not draw its own shape, and there is no third pose. An episode may change where the figure stands, how big it is and what is around it. Two films showing two different people is a defect, not a variation. The `figure` and `listener` shot kinds take framing and `pose` only, and the renderer refuses anything else.

Captions are cut from the script, not typed twice. A cue ends at a full stop wherever the line has one, so a sentence is never split on screen; a sentence that cannot fit the three-line caption box is broken at a comma before it is ever broken at a word. The script is the script, and the caption layout adapts to it rather than the other way round.

The look is fixed in `scripts/scene_template.html`: near-black field, off-white type, one red accent, thin rules, a small kicker top-left, the timecode bottom-right, captions in the lower third. Change the template to change the look for every episode; change `shots.yaml` to change one film.

`episode.yaml` also sets `style` (the engine's style name, recorded for reference), `bgm` (one of the engine's procedural beds) and `voice` / `rate`.

## The three workflows

All `workflow_dispatch`, all in `.github/workflows/`.

| Workflow | Inputs | What it does |
| --- | --- | --- |
| `new-episode.yml` | brief, slug, title, tags | Scaffolds the folder and commits it back. |
| `render.yml` | episode, fps | Renders and keeps two artifacts: `episode-master` (publish this) and `episode-review` (small, for looking at). |
| `publish.yml` | episode, video path or render run, privacy, publish_at, dry_run | Uploads with metadata from `episode.yaml`. |

## What runs where

Locally you need Python 3.10+, Node 22, `npm`, `ffmpeg`, and Chrome or Chromium. The engine is cloned into `.engine/` at the commit pinned in `scripts/render_episode.py` on the first render, so a laptop and CI run the same code.

The one-time Google Cloud setup, and the three repository secrets the publish workflow needs, are in [SETUP.md](SETUP.md).

## What is tested, and what is not

Honest status, because a studio you cannot trust is worse than a script.

Tested, end to end:

- `new_episode.py` scaffolds a folder, numbers it one past the highest episode, and refuses a bad slug or a missing brief.
- `check_sources.py` passes ep001, and fails a script with a marker that has no entry, an entry with no URL, a citation `episode.yaml` does not define, out-of-order timings, and a line that starts after the episode ends.
- The full 60-second ep001 render ran on GitHub's runners (run 50510716649, 2m42s): 1800 frames, 1080x1920 H.264 at 30 fps with AAC audio, 60.000s, 3.3 MB. The voice was synthesised line by line, placed at the times in `script.md`, mixed with the music bed, and muxed in.
- The scene was inspected frame by frame across every shot kind, and the frames were fixed where they were wrong: captions used to be cut off at three lines, the record shot highlighted the wrong row, and the circle overlapped its own label.
- `upload_youtube.py --dry-run` builds the exact request body from `episode.yaml` and `sources.md` without touching the network.

The first two CI runs failed, and both failures were real bugs rather than bad luck. The runner has no `ffmpeg`, so the workflow now installs it and the script checks for its tools before starting. The engine resolves its target against the working directory, so the scene has to be passed as an absolute path. Both are fixed.

Not tested:

- A real upload. There is no channel secret in this repo, so the publish path has been exercised only up to the request body. The first real run is the test, and it will need the three secrets from SETUP.md.
- The voice by ear. The audio was measured (mean -17.6 dB, peak -1.5 dB), not listened to.
