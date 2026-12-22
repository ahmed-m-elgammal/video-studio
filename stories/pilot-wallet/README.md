# The story lane: pilot

A second lane for the studio. Same pipeline, same folder contract, same look. The
difference is the premise: these films are fiction, and the studio's rule that an
episode argues from a document somebody actually recorded does not apply here.

That is the one thing on this branch that needs a decision from Ali. Everything
else is the existing machinery, unchanged.

## The format he set

One story is three films of four to five minutes. Each part ends on a turn that
makes the next part necessary, and part three pays off the first two. Each long
film is cut into a short afterwards.

| Part | Folder | Title | Runtime | Ends on |
| --- | --- | --- | --- | --- |
| one | `ep101-wallet-part-one` | The Wallet | 4:45 | In the two hours it took to lose six years, nobody from Kestrel asked him about the wallet. Not once. |
| two | `ep102-wallet-part-two` | No Property Recovered | 4:30 | G. Ashworth. Director. |
| three | `ep103-wallet-part-three` | Four Four Seven One | 4:55 | It does not mention a wallet, a hotel, or four thousand pounds. |

The hook Ali approved is the first line of part one, word for word, and the second
line is the one he approved with it. The three parts carry one thread each: eighty
notes, then the sentence "no property was recovered", then the ticket number
4,471.

## The story, in one paragraph

Tom Aldridge finds a wallet with four thousand pounds in it in a depot car park in
Trafford Park, rings the hotel whose key card is inside, and hands the wallet back
at the gate at four minutes past eleven. Two hours later he is dismissed for gross
misconduct. The company's record of that night cannot see the wallet at all. The
man whose wallet it was signed the dismissal, and signed for the cash.

## The shorts

Each long film is re-cut, not re-scripted: the short is a contiguous stretch of
the same film, so it is the same picture and the same voice at the same quality.
The three cuts are in [shorts.md](shorts.md), with the first three seconds of each
one written down.

## What is real, and what is not

Everything is invented: the company, the people, the address, the figures, the
documents. `sources.md` in each part says so, and the source gate passes because
no line claims a fact, not because a claim was dropped.

The procedure is borrowed from the real thing so the story behaves the way it
would: ACAS conciliation, a subject access request answered in a month, CCTV kept
for fourteen days, a tribunal that decides the case in front of it and says
nothing about the rest.

## What the pipeline needs

Each part is a normal episode folder: `episode.yaml`, `script.md`, `shots.yaml`,
`sources.md`. The three files are checked the same way the other eighty-five are:

```
python scripts/check_sources.py stories/pilot-wallet/ep101-wallet-part-one
python scripts/frames.py stories/pilot-wallet/ep101-wallet-part-one --every-shot
python scripts/render_episode.py stories/pilot-wallet/ep101-wallet-part-one
```

The shot lists cover 0 to the duration with no gap and no overlap, and the three
episodes pass the source gate today. Nothing here has been through a full render:
a five-minute film is roughly five times the frame count of the sixty-second
episodes, so the render cost per film is the real question for this lane, not the
writing.

## Part one in the look

`ep101` is rebuilt in the story look: every shot is `kind: scene`, with a
background, a pose, props and a card, and the narration sits on a plate at the
bottom because the film is watched with the sound off. Its beat table is
[rebuild_shots.py](rebuild_shots.py): change the picture there and re-run it, and
the times come out of `script.md` again.

`ep102` and `ep103` are still written in the old type-on-black kinds. They render;
they do not look like part one yet.

## The rule for this folder

The root README's rule, that every episode is about a signal somebody actually
recorded with a primary document behind it, is the rule for `episodes/`. It does
not apply to `stories/`. Ali decided that on 22 December 2026 when he put the
story channel in this repo, and `stories/README.md` is the exception written down:
what replaces the recorded-signal rule here is one number a viewer can carry, a
document that decides something, and a split at the end.

Nothing about the documentary episodes changes. Their rule and their gate are what
they were.
