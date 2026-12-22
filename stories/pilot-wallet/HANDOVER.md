# Handover: the story pilot

Written 22 Dec by the agent that built the pilot, before it expired. Read this
before you touch the branch. Everything here is current as of commit `507d5e7`.

## Where the branch is

`story/pilot-wallet` at `507d5e7`, pushed, not merged. `main` is untouched at
`b8d20de`. Three episode folders, a lane README, `shorts.md`, a lane exception in
`stories/README.md`, and a pointer sentence in the root README.

- ep101 `wallet-part-one` — 38 lines, 285s (4:45)
- ep102 `wallet-part-two` — 42 lines, 270s (4:30)
- ep103 `wallet-part-three` — 46 lines, 295s (4:55)

All three pass `check_sources.py` and `load_shots()` with zero warnings. Nothing
has been rendered: no film, no episode master, no upload. The only pictures that
exist are the four v1 proof frames (on `6f1c67c`) and the six v2 proof frames (on
`story/look-v2`).

**The one structural trap.** `story/pilot-wallet` and `story/look-v2` are
siblings, both based on `6f1c67c`. The pilot branch does **not** contain the v2
look. Before any rebuild, bring `stories/style` v2 onto the pilot branch (merge
`story/look-v2`, or cherry-pick its two commits), or you will be reading the v1
template and wondering where the floor plane went.

## Where a scene kind hooks into the pipeline

Four places, in this order. The first three are code; the fourth is the data.

1. **`scripts/render_episode.py`, the `SHOT_KINDS` dict** (about line 54). It is
   both the registry and the error message: an unknown kind fails in `load_shots`
   with "Add one to scripts/scene_template.html if you need a new look." Add
   `"scene": "the story-lane rig: pose, props, background, camera"` here.
2. **`scripts/render_episode.py`, `validate_shot()`** (about line 308). Per-kind
   required fields, so a missing one fails in Python and not inside the browser.
   A `scene` shot needs at least `pose` (or `from` and `to` for a pose-to-pose
   move), and should reject unknown prop names there rather than drawing nothing.
3. **`scripts/scene_template.html`**, two places: the `KINDS` map at about line
   1724 (`title: shotTitle, ...` — the dispatcher `drawShotContent` looks a shot
   up here), and the drawing functions above it. A new kind is one entry plus one
   function `shotScene(shot, t, p)`. The template receives the whole episode as
   `const DATA = /*__EPISODE_JSON__*/;` — `build_payload()` in `render_episode.py`
   passes every shot dict through untouched, so new fields cost nothing on the
   Python side.
4. **`stories/style/story-template.html`** is the prototype, not the renderer. It
   draws six hand-composed scenes from `?scene=N` and one animated path from
   `?t=`. Port the rig, the prop functions and the furniture out of it into
   `scene_template.html`; do not try to make the prototype load a shot list.

`scripts/frames.py` needs no change: `build_scene()` calls `load_shots` and
`build_payload`, then `shot_times(at=0.65)` samples one frame per shot. Once the
kind exists, `--every-shot` gives you a contact sheet of every beat for free.
`scripts/check_motion.py` also needs no change, and it is the reason the rig has
to stay a pure function of `t`.

## Shot-kind inventory, as the pilot stands

The pilot's shot lists are written in the **old, type-on-black kinds**. That is
what the rebuild replaces. Counts per part:

| Kind | ep101 | ep102 | ep103 | Total |
| --- | --- | --- | --- | --- |
| `still` | 4 | 12 | 16 | 32 |
| `stat` | 9 | 10 | 7 | 26 |
| `lines` | 11 | 9 | 8 | 28 |
| `figure` | 5 | 4 | 4 | 13 |
| `card` | 3 | 3 | 3 | 9 |
| `title` | 1 | 3 | 5 | 9 |
| `timeline` | 2 | 1 | 2 | 5 |
| `progress` | 2 | 0 | 0 | 2 |
| `finale` | 1 | 0 | 1 | 2 |
| **shots** | **38** | **42** | **46** | **126** |

Two of these carry work that the new look must not lose:

- **`progress` (ep101 s10, s12):** the eighty-cell bar. It was the clearest thing
  in the old film because you could count it. The v2 look replaces it with a stack
  of notes and the figure 80, which reads faster and is less exact. Ali's call,
  still open: bring the cell bar back as a small inset in the new palette only if
  the frame has room. Decide it with whoever lands the visual pass.
- **`card` (ep101 s07, s32; ep102 s09, s42; ep103 s04, s12, s16, s27):** every
  document in the story. The brass plate, the dismissal letter, the Companies
  House page, the petty cash sheet, the two signatures. `stories/style/beats.md`
  maps four of these to proof frames.

## Pose and prop inventory for the rebuild

The prototype has six scenes, not a beat language. What the wallet story needs on
top of them, at the README's own rates (a pose is about two minutes, call it 15 to
20 with a still check; a prop is 10 to 20 minutes):

**Poses (10, about 3 hours).** Sitting at a kitchen table; holding a letter and
reading it; walking; stacking boxes; standing at a door; on the phone; in a
corridor, hands at his sides; at a desk; at a gate barrier; and the two-figure
hand-over at the gate (the one that is hand-tuned joint numbers per beat).

**Props (12 to 14, about 3 to 4 hours).** Kitchen interior with table and window;
locker room; office screen showing a company record; tribunal room; a coat on a
figure; umbrella; a child's reading folder; cardboard boxes; stairs; a phone; a
letter pushed through a door; a night street. The van, puddle, rain, wallet,
notes, money stack, documents, photograph, key card, ticket, magnifier, car,
barrier and gate post already exist.

**Type beats (79 of the 126) need no props and no poses.** They stay type-led and
collapse onto about four layouts: number card, two-line card, document card, and
the chip-and-label frame. Restyling them is one pass over three files, 2 to 3
hours.

**Total: 8 to 10 hours of authoring** for all three parts, plus still review, plus
the render (about 15 minutes per five-minute film on CI, 0.5s/frame on one core).

**Do the pose and prop inventory first**, as a written list with the beats that
need each one, and get it agreed before the hours go in. That is the order the
cost gets known in.

## Environment quirks

- **`git remote set-url` is refused in the agent shell.** Remotes in the
  workspace checkout are managed by setup. Push by full URL instead:

  ```
  git push https://github.com/ahmed-m-elgammal/video-studio.git \
      refs/heads/story/pilot-wallet:refs/heads/story/pilot-wallet
  ```

  with `GIT_ASKPASS` set to a script that echoes `x-access-token` for the username
  prompt and the token for the password prompt.
- **The token.** Vault entry `GitHub token - vodafone repo`; the file lands at
  `/home/sandbox/.vault/github-token-vodafone-repo-fa49be/password` in the
  workspace box. The entry named "GitHub token - all repos" returns 401 and should
  be revoked; it was reported to main and never worked.
- **Verify every push against the API, not the local log:**
  `curl -s -H "Authorization: Bearer $TOK" .../branches/story/pilot-wallet`.
- A bundle handed over by another agent clones fine with `git clone -b <branch>
  file.bundle <dir>`, and it carries history from the shared base, but its
  `origin` points at the bundle path, so the first push must be by URL.

## What you will trip over starting cold

1. **One shot per narration line.** That is the convention in this lane and it is
   what makes `shorts.md` work: each short is a contiguous range of shots, and the
   ranges are quoted in seconds that land exactly on shot boundaries. Change a
   line and you must rebuild the shot list and re-cut the shorts.
2. **Coverage is strict.** First shot at 0, no gaps, no overlaps, last shot ends
   exactly at `duration` in `episode.yaml`. A 0.02s tolerance and no more.
3. **A bare integer in a shot value is read as missing.** `value: 0` fails; quote
   it: `value: "0"`. Same for anything that looks numeric.
4. **`check_sources.py` runs first and it is not optional.** For this lane every
   line carries no claim marker and `sources: []` in `episode.yaml`, which passes
   because nothing claims a fact. Do not "fix" that by inventing sources.
5. **The scripts are fiction and they are audited.** Two passes from an auditor
   have already landed; the line counts are deliberate (38/42/46) and the closers
   are quoted in `README.md` and `shorts.md`. Do not change a line to make a beat
   easier to draw. If a beat cannot be drawn, change the beat.
6. **The hook is Ali's, word for word.** "He found a wallet with 4,000 pounds in
   it. He gave it back. Two hours later he was fired." Then "This is what was in
   the wallet." It is ep101 L01 and L02 and it does not get rewritten.
7. **The rebuild tools from the pilot do not exist any more.** The Python scripts
   that generated the shot lists lived in `/tmp` on the previous agent's box and
   are gone. They worked by parsing the `## Lnn · mm:ss.ss` headings out of
   `script.md`, aligning the old and new line lists with `difflib`, and emitting
   one shot per line with `start = line time - 0.3` and each `end` set to the next
   shot's `start`. That is 30 lines of Python and worth rewriting rather than
   hand-editing 126 shots.
8. **`stories/**/out/` is gitignored.** Rendered scenes, frames and masters never
   get committed; only the four files per episode do.
9. **The shorts do not re-render.** They are contiguous cuts of the master. If a
   beat moves, `shorts.md` has to be re-cut with it, and the first three seconds
   of each short must still show the contradiction rather than the money.

## Open decisions, for whoever talks to Ali

- Whether the eighty-cell bar comes back as an inset (above).
- Whether all three parts should sit under 4:45; the cheapest remaining cut is
  ep103's solicitor lines, L35 to L38, about 25 seconds.
- The v2 look's own open question: the figure cannot turn, hands are mittens, and
  the wallet and notes are icon-level. Close-ups are where that shows.
