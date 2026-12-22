# The look, and what it costs

Ali's reference: flat vector cartoon, one character with a big round black head and
a simple white face, a red hoodie, white sneakers, drawn over oversized props on a
bright plain background, flat colour, no texture, a chunky dark outline offset
behind the figure, and a small rounded time chip in the corner. Type only where a
number or a document has to land.

`story-template.html` is a working prototype of that look. Open it with `?scene=1`
to `?scene=4`, or screenshot it the way the studio screenshots a scene:

```
google-chrome --headless=new --no-sandbox --disable-gpu --hide-scrollbars \
  --window-size=1080,1920 --screenshot=/tmp/frame.png \
  "file://$PWD/story-template.html?scene=1"
```

## The decision: a rig, not generated art

**Chosen: one parametric character rig plus a procedural prop library, drawn from
data.** The character is a set of joints. A pose is twelve pairs of numbers. The
props are functions: a money stack, a banknote, a wallet, a van, rain, a puddle, a
document with an optional stamp and signature, a magnifier. The background is a
colour and a grid. The offset outline is one CSS drop-shadow, so it costs nothing
and never drifts out of register.

**Rejected: generated illustrations, one per beat.** It looks best in a still and
dies in motion. Across forty beats you cannot keep the same face, the same hoodie
and the same head size, and the channel's whole identity is that one character. It
also cannot move: a still with a slow zoom is not a cartoon. And it is
non-deterministic, which breaks the studio's own rule that the same episode draws
the same pixels twice (`scripts/check_motion.py` hashes frames).

**Rejected: a hybrid with generated backgrounds.** The background here is a flat
colour and a grid. Generating it buys nothing and adds a dependency.

## What it cannot do

Say this to Ali plainly, because the reference is better than the rig:

- **It reads as clean flat vector, not as illustrated.** The reference has a
  drawn line with weight and a little looseness. A rig gives geometric shapes. If
  that hand-drawn quality is the point, it is an illustrator at a desk, not a
  pipeline, and three films a week stops being possible.
- **One character, front and three-quarter only.** No turning round, no back, no
  profile. Every shot is staged to the camera.
- **A small face vocabulary.** Four mouths, two brows, and a look offset. Enough
  for worried, blank, pleased and surprised. Not enough for acting.
- **Props are inventory.** Anything not already a function is drawing work. A
  court room, a street, a car interior: each is a new prop.
- **Two people in one shot** is cheap (a second instance) but a hand-over between
  them is hand-tuned joint coordinates per beat.
- **No real weather or light.** Rain is lines. Night is a colour.

## What it costs

One-off, already mostly built: the rig, the pose set and about ten props. A new
prop is 10 to 20 minutes; a new pose is two minutes.

Per film, once the props a story needs exist:

| Step | Time |
| --- | --- |
| Beats: 40 to 47 declarations, each a pose plus props plus camera | 3 to 4.5 hours |
| Look at every beat as a still, fix the ones that read wrong | 1 to 2 hours |
| Render 5 minutes at 30 fps, 1080x1920 | 14.5 to 16.5 minutes on CI, measured on ep101 (0.12 s a frame) |
| Shorts: three cuts, no re-render | 15 minutes |

So a three-part story is about one and a half working days of authoring and under
an hour of machine time. Three films a week is one person at roughly half their
week, and the bottleneck is the beats, not the render.

The first story of a new kind is slower, because every prop it needs does not
exist yet. The wallet story needed a van, a puddle, rain, a wallet, notes, a money
stack, a document and a magnifier: about two hours of prop work on top.

## Motion

The same file renders a still and a frame. Give it a time and it animates:

```
node motion-test.mjs --scene 2 --seconds 10 --fps 30 --out /tmp/mf --engine ../.engine
ffmpeg -framerate 30 -i /tmp/mf/f%04d.png -c:v libx264 -pix_fmt yuv420p -crf 18 out.mp4
```

A beat is a function of `t`: two joint sets are interpolated for the limbs, props
fly in on a stagger, the card pops, the camera pushes, and the chrome (the time
chip) never moves. Nothing reads a clock or a random number, so the same `t` draws
the same frame every time, which is the property the studio's `check_motion.py`
already relies on.

The ten-second test that was sent to Ali is the eighty-notes beat, scene 2, at
30 fps: arms rise from 0.7s, four notes arrive between 1.1s and 3.2s, the 80 card
lands at 2.6s, and the camera pushes 5.5% across the ten seconds. The chip counts
01:07 to 01:17.

## Where this sits in the pipeline

It is wired in. `scripts/scene_template.html` carries the rig, the prop library,
the backgrounds and the type as the `scene` shot kind, and
`scripts/render_episode.py` validates a scene shot before a frame is drawn:

- a shot says `kind: scene` and a `scene:` mapping of `bg`, `figures`, `props`,
  `type`, `grade` and `chip`;
- a figure names a pose, and `from`/`to` (with `move: [at, seconds]`) makes the
  limbs interpolate across the beat;
- unknown backgrounds, props and poses fail in Python, with the list of what is
  allowed, instead of drawing nothing in the browser.

`stories/pilot-wallet/rebuild_shots.py` is the beat table for part one and
regenerates its `shots.yaml` from `script.md`, so the times cannot drift from the
narration.

The prototype in this folder is kept as the reference for the look: it draws six
composed beats from `?scene=`, and it is where a new prop or pose is worked out
before it is ported. It is not the renderer.
