# The motion system

What this is: a set of composable, parameterised primitives for camera, type,
evidence graphics, archival material, atmosphere and transitions. They are asked
for from `shots.yaml` and `episode.yaml`. Nobody writes JavaScript to get them.

The rule that governs all of it: **an effect is only allowed in if a documentary
editor would recognise the job it does.** If a viewer notices the animation
instead of the argument, it is wrong.

## The contract with existing episodes

Every primitive here is opt-in. A shot that does not name `camera`, `env`,
`type`, `transition` or a new field on an existing kind renders through exactly
the code path it rendered through before this system existed. This is not a
promise in prose: `scripts/check_motion.py --legacy` renders frames from the
pre-motion template and the current one for an episode that asks for nothing new
and fails if a single pixel differs.

Two things did change for every episode, because they are bugs rather than
style: nothing, in fact. The legacy path is untouched.

## The layer model

A frame is built in five layers, back to front. Each one is optional except the
field.

| Layer | What lives there | Who moves it |
| --- | --- | --- |
| 1. Field | near-black fill | nothing |
| 2. Environment | `env`: one light, a horizon, a measuring rule, a foreground mass | the camera, at `parallax` depth |
| 3. Content | the shot kind: type, numerals, traces, records, paper | the camera, at full depth |
| 4. Atmosphere | vignette, film texture, gate weave | itself, deterministic in the frame number |
| 5. Chrome | HUD, timecode, captions | nothing. These are the film's furniture and they never move |

The chrome is deliberately outside the camera. A caption that drifts is a
caption you are watching instead of reading, and a timecode that wobbles is a
mistake on screen.

## Camera

`shots.yaml`:

```yaml
camera:
  move: push          # push | pull | drift | rack | hold
  amount: 0.05        # fraction of the frame; push/pull is a scale delta
  ease: smooth        # linear | smooth | in | out
  parallax: 0.35      # how much of the move the environment takes
```

Or, when the move has to be specific, keyframes instead of a shorthand:

```yaml
camera:
  keys:
    - [0.0,    0,   0, 1.00]
    - [0.55, -18,  12, 1.045]
    - [1.0,  -34,  26, 1.075]
```

Each key is `[at, dx, dy, scale]`, `at` as a fraction of the shot, `dx`/`dy` in
pixels, `scale` a multiplier. Between keys the position is eased, so a move
starts and settles instead of starting and stopping.

**What each shorthand means, and the job it does**

- `push` — scale 1 to `1+amount`. The frame leans in. Use when the argument is
  tightening, or on the shot that carries the number.
- `pull` — the reverse. Use to open out after a dense graphic, or on a closing
  line that should recede.
- `drift` — a slow diagonal travel of `amount × W` pixels with a slight scale
  gain. This is the default breathing motion; it replaces the old fixed 7-pixel
  jitter for any shot that asks for it.
- `rack` — two framings and a move between them: `from: {x, y, scale}` to
  `to: {x, y, scale}`, arriving at `at` (default 0.6). This is how the film
  magnifies a detail: rack to the circled row, rack from the page to the stamp.
- `hold` — nothing moves. Use it when the content is already the event.

`parallax` is the depth ratio. The environment layer takes `parallax` of the
camera's translation and scale, the content takes all of it. At `0` the
background is locked to the frame (a flat wall); at `0.6` it reads as distance.
Above `0.8` it stops looking like a camera and starts looking like a filter.

A shot may still carry `punch: true`. The punch is a 180 ms scale hit that
settles, and it composes with the rig: the rig decides where the frame is going,
the punch decides how it lands on the first frame.

**Determinism.** Every value is a function of `p` (the shot's own time), the
shot's keys, and, for `drift` only, a hash of the shot id for direction. Nothing
reads a clock or a random number.

## Environment

```yaml
env:
  light:   {x: 0.5, y: 0.42, r: 0.75, strength: 0.10}
  horizon: {y: 1180, alpha: 0.14}
  ticks:   {y: 1180, count: 36, alpha: 0.10}
  mass:    {y: 1500, edge: 0.18}
```

- `light` — one soft radial lift. The only gradient allowed in a frame. Two
  lights is a lighting rig, not a documentary.
- `horizon` — a hairline across the frame. Gives the eye a ground plane.
- `ticks` — short marks along a horizontal rule. A measurement, not decoration:
  it belongs on a shot about an instrument or a scale.
- `mass` — fills from `y` down with the field and leaves a hairline edge. The
  foreground is what makes the content read as being *behind* something.

Because the environment is drawn at `parallax` depth, a `push` moves the content
against the horizon. That differential is the whole point of the layer; a
background that moves exactly with the type is wallpaper.

## Type

```yaml
type:
  enter: rise         # rise | settle | track | mask | cut
  stagger: 0.12       # per-row delay, as a fraction of the shot
```

- `rise` — 26 px up into place, eased. The default for body rows.
- `settle` — starts 3% large and lands. For a display line that has weight.
- `track` — letter-spacing closes from +14 px to the designed tracking. For a
  kicker or a single word being placed, not for a paragraph.
- `mask` — revealed by a clip that wipes left to right. For a line that should
  arrive as if being set.
- `cut` — present, no entrance. For a shot whose content is already late.

Hierarchy is a ratio, not a set of sizes: kicker (mono, 26, tracked, dim),
display (sans 700, fitted, ink), sub (sans 400, 34-36, sub-tone), foot (mono,
28, dim). A shot does not choose sizes; it chooses which levels exist.

## Numerals as evidence

A number in this studio is a measurement, so it behaves like one:

- fixed-width digits, so a counting number does not shuffle sideways;
- a label above in small tracked caps, naming what is measured;
- `resolve: true` on a `stat` makes the digits lock one after another, left to
  right, each one rolling the last step into place. A static figure that resolves
  reads as a reading being taken. A static figure that fades in reads as a slide.

Two things were tried on the pilot and cut, because they were the animation
showing: a hairline that drew under a counting figure, and a measuring rule under
a static one. Both put a third line of furniture under a figure that already had
a label under it, and both read as a progress bar. The restraint rule won.

## Evidence graphics

- `trace` (new kind) — a signal that draws itself left to right, with a head,
  an optional area fill, `divisions` row rules, an axis, and a peak label. It
  can be given explicit `points`, or one of the shapes `rise-fall`, `rise`,
  `decay`, `noise`, `pulse`. This is the kind that carries "the instrument
  recorded this": the drawing *is* the recording happening.
- `spectrum` — with `reveal: true` the noise floor sweeps in from the left and
  the spike rises as the sweep reaches it, instead of the floor being present
  from frame one.
- `record` — with `circle: true` the circle is drawn on by hand rather than
  faded in, and with `land: true` the margin note lands with weight.
- `timeline` — with `head: true` a playhead rides the fill.

## Archival material

`card` with `paper: true` behaves like a sheet rather than a box: a lifted
plate at low alpha, a hairline edge, a skew of a fifth of a degree, the metadata
landing line by line, and the stamp arriving last with a short impact. Paper is
straight in the reader's mind and slightly off in the world; that is the whole
difference between a document and a rectangle.

A mark on a record is one annotation, made of flat keys rather than a list:

```yaml
margin_note: "Wow!"     # the words, written by hand
note_at: 0.66           # when the hand starts writing
note_x: 0.58            # how far in from the left, as a fraction of the frame
note_size: 88           # optional, px
note_color: "#e9e7e2"   # optional, defaults to the accent red
land: true              # the note lands with weight instead of fading in
circle: true            # a hand-drawn circle around the column
circle_at: 0.3          # when the hand starts the circle
draw_on: true           # the rows draw themselves on, top to bottom
cell: 108               # row pitch, px
paper: true             # the sheet plate: edge, lift, cut corner
```

There is no `annotate` key and no `connector`, in this system or in the
template. A shot that asks for either renders with no note and no error, so
grep your shot lists for both before you render.

Two rules that come from getting them wrong:

A graphic that is drawn rather than measured has to say so on the frame. A
hand-built envelope is a diagram, not a recording, and the difference matters
on a channel whose promise is that the record is the story. `trace` and
`spectrum` both take `foot` for exactly this sentence.

A card takes a push, not a rack. The card already fills the frame, so a rack
carries its title off the left edge and its venue line off the right. Save the
rack for a record or a list with somewhere to rack to.

## Transitions

```yaml
transition:
  in: dissolve        # cut | dissolve | veil | sweep
  dur: 0.35
```

`cut` is the default and the correct choice most of the time. A cut says the
next thing follows. The others say something about *how*:

- `dissolve` — the outgoing frame dims to the field while the incoming rises out
  of it. Both sides pass through black at the crossing, so type never collides
  with type. Use when two shots are the same idea continuing.
- `veil` — the outgoing frame goes to the field, the field holds for a beat,
  then the incoming arrives. This is a breath, and it is the strongest thing in
  the system. Use it at a turn in the argument, twice a film at most.
- `sweep` — a hard edge travels across the frame, revealing the next shot behind
  it. Use rarely; it is the one transition with a visible mechanism.

A transition only ever belongs to the *incoming* shot (`in`), because a shot's
end and the next shot's start are the same instant and two rules there would
fight. The chrome does not transition: captions and HUD are drawn once, over the
composite, so they stay rock steady through a dissolve.

## Film texture

`episode.yaml`:

```yaml
motion:
  texture: film       # off | film
  grain: 0.05
  weave: 0.5          # sub-pixel gate weave, px
```

`off` is the legacy look. `film` is grain over three tiles cycled by frame, so
the pattern does not repeat on a visible period, plus a gate weave under a pixel
that moves the content and not the chrome. The weave is meant to be unfelt; if
you can see it, it is too big.

Grain at one pixel per noise pixel was tried and reverted. It looks finer on a
still frame and it costs everything: the same sixty seconds rendered forty times
larger, because a codec spends its bits on noise before anything else.

What ships is 0.035, two screen pixels per noise pixel, held for two frames. The
hold matters as much as the size: grain that changes every frame is the most
expensive thing a codec can be asked to encode, and every one of these films is
re-encoded down to the ~24 MB upload copy a viewer actually sees, where grain
turns to mud first. Measured on a flat black patch of EP001, the grain spans 7
luma levels in the master and 6 in the upload copy, so it survives the re-encode
almost intact. Judge grain on that copy, never on the master.

## Composition, and the budget

The 9:16 frame is tall, so the film reads bottom-up: the thing being said
(captions, lower third), the evidence (middle), the label (upper third). Content
lives between y=280 and y=1520 and the caption box owns y=1520 to y=1720.

Restraint is enforced as a budget per shot:

- one camera move;
- one entrance mode across the shot's type, not a different one per row;
- at most two marks on any one record;
- a shot under 2 seconds gets no camera move at all (there is no time for a
  move to read, and a 1.9-second push is a jolt);
- the first element does not arrive before 0.05 of the shot, and the last lands
  by 0.85, so every shot has air at both ends and a held frame to be read in.

## What generalises

The mechanics generalise. The shape does not, and must not.

What carries across is the restraint: the palette, the margins, the caption
band, the rule that nothing arrives before 0.05 and everything has landed by
0.85, the ban on showing off. The primitives are asked for in `shots.yaml`, so
an episode that asks for nothing renders unchanged, and adding the system to a
film is editing a shot list, not writing code.

What must not carry across is the structure. EP001 opens on the printout
because the printout is the most arresting thing in that story. A series where
every film opens on a document, then reads it, then comments on it, is a
template, and a template is what a viewer scrolls past. Each film needs the one
thing in its own record that would stop a stranger: a document, a recording, a
face, a place, a contradiction, a number that does not fit. Find that thing
first, then build the opening around it.

The test for every film, asked honestly: if this were the only one somebody
ever saw, would the first second hold them? And then: is this the same answer I
gave last time? Same answer every time means copies, not a series.
