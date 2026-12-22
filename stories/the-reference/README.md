# The Reference

Story two in the story lane: three films, one story, cut from the same voice and
the same look as the wallet pilot. The rule for the lane is in
[../README.md](../README.md), and this folder does not change it.

## The format he set

| Part | Folder | Title | Runtime | Ends on |
| --- | --- | --- | --- | --- |
| one | `ep104-reference-part-one` | Seven Words | 4:36 | The box Karl filled in, line manager, and the question it leaves: which night did he mean. |
| two | `ep105-reference-part-two` | Not Suitable | 4:15 | The home's answer to one question: you were on the unit that night. |
| three | `ep106-reference-part-three` | Thirty Minutes | 4:32 | The same seven words, true about a unit and used about a man. |

Numbering continues the lane, so these are ep104 to ep106 and the HUD reads STORY
002: the wallet pilot is story one in this repo. If the pilot is a test rather than
a published story, the HUD and the folder numbers are a three-character change.

## The story, in one paragraph

Danny Rourke, thirty-four, five years of nights at a care home in Stockport, is
offered a day job at a hospice and hands his notice in. The offer is withdrawn on
the Monday because of a reference he is not allowed to see. The reference is one
paragraph and seven words, written by Karl Vane, the senior carer who had taken
Danny's shift on the twelfth of March, and who wrote it in the box marked line
manager. The words are the home's own staffing note about night cover, and they
are true about a unit that was left unsupervised for thirty minutes on a night
Danny was at home with a sick child.

## The thread

- Part one: seven words, and the box that says who wrote them.
- Part two: the same seven words from a second employer, and the staffing note
  they were copied from.
- Part three: the rota that says D. Rourke, the handover sheet initialled K.V., and
  thirty minutes between 02:50 and 03:20.

The number a viewer carries is seven. Part one plants the shift Karl took and the
request to keep it off the rota; part three turns that over, because the rota is
the record and the record is what named him.

## The shorts

Three cuts, each a contiguous stretch of its long film, in [shorts.md](shorts.md).

## What is real, and what is not

Everything is invented: the people, the home, the hospice, the agency, the figures,
the documents. `sources.md` in each part says so, and the source gate passes
because no line claims a fact, not because a claim was dropped.

The procedure is borrowed from the real thing: references and subject access under
the UK GDPR, agency compliance in care, handover sheets and incident reporting, and
inspection reports that quote a provider's own notes back at it.

## What the pipeline needs

Each part is a normal episode folder, checked the same way as the rest:

```
python scripts/check_sources.py stories/the-reference/ep104-reference-part-one
python scripts/frames.py stories/the-reference/ep104-reference-part-one --every-shot
python scripts/render_episode.py stories/the-reference/ep104-reference-part-one
```

The shot lists cover 0 to the duration with no gap and no overlap, and the three
parts pass the source gate today. `style` is the studio's registered style because
that is what renders; the cartoon look in `../style/` is not yet a shot kind, and
each shot in these lists is the beat that look will draw once it is.
