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
| Render 5 minutes at 30 fps, 1080x1920 | 13 to 15 minutes on CI |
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

The prototype is a standalone scene, not yet a shot kind. Wiring it in means:

1. Adding the rig and the prop library to `scripts/scene_template.html` as a new
   shot kind, `scene`, which takes `pose`, `props`, `bg` and `camera`.
2. Letting a beat declare a pose-to-pose move (`from` and `to`), so limbs
   interpolate between two joint sets. That is the whole animation system: no
   keyframe editor, no rigging software, and it stays deterministic.
3. Teaching `frames.py` and `render_episode.py` nothing new: they already render
   whatever the template draws.

That is one to two days of work, and it is the only path here that stays inside
the repo's own rules: data in, frames out, same pixels twice.

## v2: what changed, and what it still cannot do

Ali's note after the first pass was that the visuals should look better. Same rig,
same determinism, same character. What changed in `story-template.html`:

- **A ground.** Every scene now has a floor plane, a horizon, a soft light pool and
  contact shadows that sit under the object rather than beside it. Nothing floats.
- **Depth layers.** Background grid, midground props, the figure, then weather or
  frame furniture in front of it. Rain is three depths at three weights. The car
  scene has a windscreen with rain on the glass and streetlights behind it.
- **Props with the detail the story turns on.** The wallet is open, with cash in one
  leaf and cards in the other. The bundle has a top face, a side face and a band
  wrapped over all three, so it reads as notes rather than a green box. The
  documents carry a letterhead, a fold, a seal and one signature path reused twice.
  The photograph has a folded corner and the crab in the boy's hand.
- **A real figure.** Separated legs, sneakers with soles and laces, hands with a
  thumb and knuckles, sleeve cuffs, a hood, drawstrings with toggles. Six faces:
  flat, smile, worry, open, shock, squint, plus a blink.
- **Type with a typeface.** Archivo Black for numbers, Inter for labels, Space Mono
  for the chip, all three in `fonts/` so the render is the same on any machine.
- **One grade over the frame**, so a set of flat shapes stops reading as stickers.

Two new beats prove the range: the photograph in the car (night, interior, two
light sources) and the man at the gate (two figures in one shot, a car with a
headlight, a coat).

What still looks cheap, and should be said out loud:

- **The figure cannot turn.** Front and slight three-quarter only. Every beat is
  staged to camera.
- **Hands are mittens.** Good at a glance, wrong for a close-up on fingers.
- **The wallet and the notes are still icon-level.** They read at thumbnail size;
  they do not survive a two-second close-up.
- **Rain is lines and water is flat colour.** Convincing weather needs a different
  renderer, not a better prop.
- **Two people in one shot is the limit**, and a hand-over between them is still
  hand-tuned joint numbers per beat.
