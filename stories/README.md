# The story lane

Films in this folder are fiction. The studio's rule, that every episode is about a
signal somebody actually recorded with a primary document behind it, is the rule
for `episodes/`. It does not apply here, and this file is the exception, written
down rather than assumed.

Decided by Ali on 22 December 2026, when he put the story channel into this repo
instead of starting a second one.

## What replaces it

A story film here has to hold three things, and they are the same three things the
documentary episodes hold, in a different form:

- **One number a viewer can carry.** Eighty notes. Four thousand pounds. Four
  four seven one. The number is planted early and it is what the film turns on.
- **A document that decides something.** A letter, a log, a cash page, a judgment.
  The plot turns because of paper, not because a character decides to confess.
- **A split at the end.** The documentary films end on what was recorded against
  what was claimed. The story films end on what the record says against what
  happened, and the gap between them is the point.

What is not allowed here is the thing the rule existed to stop: a mood with no
number, and an ending where the answer is that we may never know.

## What it changes about the tooling

Nothing. A story part is an episode folder: `episode.yaml`, `script.md`,
`shots.yaml`, `sources.md`. `scripts/check_sources.py` still runs, and it passes
because no line claims a fact, not because a claim was dropped. Each part's
`sources.md` says, in its own words, that the film is fiction and what real
procedure it borrowed.

Episodes in `episodes/` are unchanged. Their rule, and their gate, are exactly
what they were.
