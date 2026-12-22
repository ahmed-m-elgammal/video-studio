#!/usr/bin/env python3
"""Rebuild ep101's shot list in the story look.

    python stories/pilot-wallet/rebuild_shots.py stories/pilot-wallet/ep101-wallet-part-one

One shot per narration line, which is the convention in this lane and what makes
shorts.md work. The times come out of script.md, so the beat table below only says
what is on screen: a background, the figures, the props and the card.

The beat table is the source of truth for the picture. Change a line in script.md
and re-run this; change what a beat looks like and change it here, not in the YAML.
"""

from __future__ import annotations

import copy
import re
import sys
from pathlib import Path

import yaml

LINE = re.compile(r"^##\s+L(\d+)\s+·\s+(\d+):(\d+)\.(\d+)\s*$", re.M)


def figure(pose, x=540, y=1450, s=1.0, **rest):
    out = {"pose": pose, "x": x, "y": y, "s": s}
    out.update(rest)
    return out


def prop(name, at=None, **rest):
    out = {"type": name}
    if at is not None:
        out["at"] = list(at)
    out.update(rest)
    return out


def card(**kw):
    return kw


# --------------------------------------------------------------------- the beats
# Each entry is what the picture does while the line is spoken. Coordinates are on
# the 1080x1920 frame; a figure's (x, y) is its hips, so a standing figure at
# y 1450 has its feet at about 1630 and its head at about 1150.

BEATS = [
    # L01 · the hook. The number, the wallet, and what it cost him.
    dict(
        camera={"move": "push", "amount": 0.03},
        scene={
            "bg": "paper",
            "props": [
                prop("wallet", (540, 1520), s=1.55, rot=-4, **{"in": 0.15}),
                prop("note", (200, 1180), rot=-18, s=0.95, **{"in": 0.9, "from": [-260, 1400]}),
                prop("note", (880, 1240), rot=14, s=0.9, **{"in": 1.15, "from": [1340, 1440]}),
            ],
            "type": [
                card(card="number", value="£4,000", sub="EIGHTY NOTES · ALL FIFTIES", at=[540, 470], **{"in": 0.35}),
                card(card="lines", rows=["HE GAVE IT BACK"], size=62, at=[540, 980], **{"in": 2.0}),
            ],
            "grade": ["#22465C", 0.04],
            "vig": 0.08,
        },
    ),
    # L02 · the promise: what was actually in it.
    dict(
        camera={"move": "push", "amount": 0.035},
        scene={
            "bg": "paper",
            "props": [
                prop("contact", (330, 1010), rx=180, ry=32, op=0.09),
                prop("photo", (330, 900), w=400, h=310, rot=-6, **{"in": 0.15}),
                prop("keyCard", (770, 880), rot=8, s=1.5, **{"in": 0.45}),
                prop("money", (330, 1480), w=400, h=240, layers=10, rot=2, **{"in": 0.75}),
                prop("ticket", (770, 1470), rot=-7, s=1.25, **{"in": 1.0}),
            ],
            "type": card(card="lines", rows=["WHAT WAS IN IT"], size=58, at=[540, 380], **{"in": 0.1}),
            "grade": ["#22465C", 0.04],
            "vig": 0.08,
        },
    ),
    # L03 · the night, the place, the rain.
    dict(
        camera={"move": "drift", "amount": 0.02},
        scene={
            "bg": "street",
            "figures": [figure("walk_a", 300, 1500, 0.95, to="walk_b", move=[0.2, 2.6], look=-6)],
            "props": [
                prop("van", (700, 700), s=1.1, **{"z": "back"}),
                prop("gatePost", (960, 1660), h=380, **{"z": "back"}),
                prop("puddle", (320, 1640), rx=300, ry=70),
            ],
            "type": card(card="mono", value="21:40", sub="TRAFFORD PARK · RAIN SINCE FOUR", at=[540, 400]),
            "grade": ["#22465C", 0.06],
            "vig": 0.14,
        },
    ),
    # L04 · who he is: the years and the bay.
    dict(
        camera={"move": "push", "amount": 0.03},
        scene={
            "bg": "depot",
            "figures": [figure("stand", 430, 1480, 1.0, blink=True)],
            "props": [
                prop("boxes", (870, 1560), cols=2, rows=2, s=0.85, **{"z": "back"}),
            ],
            "type": card(card="lines", rows=["TOM ALDRIDGE · 34", "SIX YEARS · BAY FOUR"], size=54,
                         at=[540, 400], kicker="THE LATE SHIFT"),
            "grade": ["#22465C", 0.04],
            "vig": 0.08,
        },
    ),
    # L05 · two hundred and forty of them; thirty he could name.
    dict(
        camera={"move": "drift", "amount": 0.014},
        scene={
            "bg": "depot",
            "figures": [figure("stand", 880, 1500, 0.78, blink=True)],
            "type": card(card="number", value="240", sub="ON THAT SHIFT · THIRTY BY NAME", at=[470, 520], **{"in": 0.15}),
            "grade": ["#22465C", 0.04],
            "vig": 0.08,
        },
    ),
    # L06 · the yard's rule: every minute logged.
    dict(
        camera={"move": "push", "amount": 0.025},
        scene={
            "bg": "depot",
            "figures": [figure("reach", 380, 1500, 0.95, to="stand_worry", move=[0.4, 2.0])],
            "props": [
                prop("gatePost", (780, 1620), h=520, **{"z": "back"}),
                prop("reader", (780, 1140), s=1.15, on=True, **{"in": 0.3}),
            ],
            "type": card(card="mono", value="23:41 IN", sub="EVERY MINUTE LOGGED", at=[400, 400]),
            "grade": ["#22465C", 0.05],
            "vig": 0.1,
        },
    ),
    # L07 · the brass plate he never read.
    dict(
        camera={"move": "drift", "amount": 0.018},
        scene={
            "bg": "corridor",
            "figures": [figure("walk_a", 300, 1520, 0.95, to="walk_b", move=[0.2, 2.4])],
            "props": [prop("plate", (720, 700), w=520, h=170, **{"in": 0.2})],
            "type": card(card="lines", rows=["NEVER ONCE READ IT"], size=54, at=[540, 1080], **{"in": 0.9}),
            "grade": ["#22465C", 0.04],
            "vig": 0.08,
        },
    ),
    # L08 · the break, the folder, the walk to the car.
    dict(
        camera={"move": "drift", "amount": 0.02},
        scene={
            "bg": "street",
            "figures": [figure("carry", 380, 1500, 0.95, to="walk_a", move=[0.3, 2.6])],
            "props": [
                prop("car", (790, 860), s=0.9, light=False, **{"z": "back"}),
                prop("folder", (0, 0), hold="both", dx=6, dy=6, rot=-8, s=0.9),
                prop("puddle", (300, 1660), rx=280, ry=64),
            ],
            "type": card(card="mono", value="21:40", sub="ON HIS BREAK", at=[400, 380]),
            "grade": ["#22465C", 0.06],
            "vig": 0.14,
        },
    ),
    # L09 · the wallet under the van, in the puddle, open.
    dict(
        camera={"move": "push", "amount": 0.03},
        scene={
            "bg": "street",
            "figures": [figure("stand_worry", 806, 1440, 1.04, rot=-6, look=-16, tilt=-11, to="reach", move=[0.5, 2.2])],
            "props": [
                prop("van", (540, 560), s=1.22, **{"z": "back"}),
                prop("puddle", (400, 1272), rx=468, ry=130),
                prop("wallet", (410, 1206), rot=-12, s=1.45, **{"in": 0.25}),
                prop("waterFront", (400, 1332), rx=430, ry=76),
            ],
            "grade": ["#22465C", 0.07],
            "vig": 0.13,
        },
    ),
    # L10 · he picked it up and it was heavy.
    dict(
        camera={"move": "push", "amount": 0.03},
        scene={
            "bg": "street",
            "figures": [figure("hold_low", 540, 1430, 1.12, look=-4, tilt=8)],
            "props": [
                prop("van", (620, 620), s=0.95, **{"z": "back"}),
                prop("wallet", (0, 0), hold="both", dy=-24, rot=-6, s=1.0),
                prop("puddle", (540, 1700), rx=360, ry=70),
            ],
            "grade": ["#22465C", 0.07],
            "vig": 0.13,
        },
    ),
    # L11 · eighty notes, a rubber band, all fifties.
    dict(
        camera={"move": "push", "amount": 0.03},
        scene={
            "bg": "plain",
            "props": [
                prop("money", (540, 1560), w=700, h=380, layers=12),
                prop("note", (160, 900), rot=-16, s=1.0, **{"in": 0.3, "from": [-280, 500]}),
                prop("note", (920, 840), rot=15, s=0.95, **{"in": 0.55, "from": [1360, 460]}),
                prop("note", (880, 1140), rot=-9, s=0.85, **{"in": 0.8, "from": [1360, 1400]}),
            ],
            "type": card(card="number", value="80", sub="NOTES · £50 EACH", at=[540, 400], **{"in": 0.4}),
            "grade": ["#22465C", 0.04],
            "vig": 0.08,
        },
    ),
    # L12 · four thousand pounds. The number the film turns on.
    dict(
        camera={"move": "push", "amount": 0.025},
        scene={
            "bg": "plain",
            "props": [prop("money", (540, 1560), w=700, h=380, layers=12)],
            "type": card(card="number", value="£4,000", sub="EIGHTY NOTES", at=[540, 640], s=1.1, **{"in": 0.15}),
            "grade": ["#22465C", 0.04],
            "vig": 0.08,
        },
    ),
    # L13 · counted twice, in the car, door shut, engine off.
    dict(
        camera={"move": "hold"},
        scene={
            "bg": "car",
            "figures": [figure("sit_car", 540, 1400, 1.05, to="sit_car_read", move=[0.3, 2.0])],
            "props": [
                prop("money", (770, 1620), w=320, h=160, layers=7, rot=-3),
                prop("note", (200, 1700), rot=-14, s=0.7),
            ],
            "type": card(card="mono", value="×2", sub="COUNTED TWICE · DOOR SHUT", at=[540, 380]),
            "grade": ["#0E1C26", 0.07],
            "vig": 0.16,
        },
    ),
    # L14 · the clutch, the quote, the glovebox.
    dict(
        camera={"move": "drift", "amount": 0.012},
        scene={
            "bg": "car",
            "figures": [figure("sit_car", 480, 1420, 1.0)],
            "props": [prop("quote", (790, 1360), rot=-10, s=1.0, **{"in": 0.5})],
            "type": card(card="number", value="£900", sub="THE GARAGE'S QUOTE · THREE WEEKS", at=[540, 420]),
            "grade": ["#0E1C26", 0.07],
            "vig": 0.16,
        },
    ),
    # L15 · long enough for the windscreen to fog.
    dict(
        camera={"move": "hold"},
        scene={
            "bg": "car",
            "fog": 1.0,
            "figures": [figure("sit_car_read", 540, 1420, 1.05)],
            "grade": ["#0E1C26", 0.07],
            "vig": 0.16,
        },
    ),
    # L16 · what was not in it.
    dict(
        camera={"move": "drift", "amount": 0.014},
        scene={
            "bg": "plain",
            "props": [prop("wallet", (540, 1230), s=1.4, rot=-3)],
            "type": card(card="lines", rows=["NO LICENCE", "NO BANK CARD", "NO NAME"], size=64, at=[540, 500]),
            "grade": ["#22465C", 0.04],
            "vig": 0.08,
        },
    ),
    # L17 · the key card, the ticket, the town fifteen miles away.
    dict(
        camera={"move": "push", "amount": 0.025},
        scene={
            "bg": "paper",
            "props": [
                prop("contact", (330, 1020), rx=170, ry=34, op=0.1),
                prop("contact", (750, 1090), rx=110, ry=26, op=0.1),
                prop("keyCard", (330, 960), rot=-7, s=1.5, **{"in": 0.2}),
                prop("ticket", (750, 1010), rot=6, s=1.3, **{"in": 0.5}),
            ],
            "type": [
                card(card="mono", value="214", sub="THE MIDLAND", at=[300, 400]),
                card(card="mono", value="4471", sub="ALDERLEY EDGE", at=[790, 400]),
            ],
            "grade": ["#22465C", 0.04],
            "vig": 0.08,
        },
    ),
    # L18 · the photograph: a man and a boy, and the boy is holding a crab.
    dict(
        camera={"move": "push", "amount": 0.03},
        scene={
            "bg": "night",
            "figures": [figure("hold_low", 540, 1450, 1.12, look=-6, tilt=-3)],
            "props": [prop("photo", (0, 0), hold="both", dy=-20, w=600, h=460, rot=-4, s=1.0, **{"in": 0.2})],
            "grade": ["#0E1C26", 0.08],
            "vig": 0.18,
        },
    ),
    # L19 · he looked longer than he needed to, then put it back.
    dict(
        camera={"move": "drift", "amount": 0.012},
        scene={
            "bg": "car",
            "figures": [figure("sit_car_read", 540, 1420, 1.05, to="sit_car", move=[0.6, 2.4])],
            "props": [prop("photo", (0, 0), hold="both", dy=-26, w=420, h=330, rot=-6, s=1.0)],
            "type": card(card="lines", rows=["LONGER THAN HE NEEDED TO"], size=52, at=[540, 380], **{"in": 0.4}),
            "grade": ["#0E1C26", 0.07],
            "vig": 0.16,
        },
    ),
    # L20 · he rang the hotel and left his name.
    dict(
        camera={"move": "hold"},
        scene={
            "bg": "plain",
            "figures": [figure("phone", 420, 1480, 1.0)],
            "props": [prop("phone", (0, 0), hold="R", dx=46, dy=0, s=0.8, rot=8)],
            "type": card(card="mono", value="22:20", sub="THE MIDLAND · RECEPTION", at=[540, 400]),
            "grade": ["#22465C", 0.04],
            "vig": 0.08,
        },
    ),
    # L21 · twenty-two fifty, the phone rang.
    dict(
        camera={"move": "push", "amount": 0.02},
        scene={
            "bg": "plain",
            "figures": [figure("stand_worry", 760, 1520, 0.95, look=-10)],
            "props": [prop("phone", (400, 900), s=1.7, ringing=True, **{"in": 0.2})],
            "type": card(card="mono", value="22:50", sub="THE PHONE RANG", at=[400, 400]),
            "grade": ["#22465C", 0.04],
            "vig": 0.08,
        },
    ),
    # L22 · the voice on the phone. Three lines, quoted.
    dict(
        camera={"move": "hold"},
        scene={
            "bg": "night",
            "figures": [figure("phone", 300, 1520, 0.9)],
            "props": [prop("phone", (0, 0), hold="R", dx=46, dy=0, s=0.78, rot=8)],
            "type": card(card="lines", rows=["YOU FOUND A WALLET", "I'LL COME TO THE GATE", "DON'T GIVE IT TO ANYONE ELSE"],
                         size=50, at=[560, 620], stagger=0.24),
            "caption": False,
            "grade": ["#0E1C26", 0.08],
            "vig": 0.18,
        },
    ),
    # L23 · the car at the gate, and the man in the good coat.
    dict(
        camera={"move": "drift", "amount": 0.018, "parallax": 0.3},
        scene={
            "bg": "gate",
            "figures": [
                figure("gate", 330, 1600, 0.94, look=12, tilt=5),
                figure("coat_stand", 640, 1560, 1.0, coat=True, outfit="coat", look=-8, tilt=-3),
            ],
            "props": [
                prop("car", (720, 902), s=0.92, **{"z": "back"}),
                prop("barrier", (900, 1560), s=0.9, arm=-1, **{"z": "back"}),
            ],
            "type": card(card="mono", value="23:04", sub="THE GATE", at=[380, 380]),
            "grade": ["#0E1C26", 0.08],
            "vig": 0.2,
        },
    ),
    # L24 · older than Tom, and no name either way.
    dict(
        camera={"move": "drift", "amount": 0.014},
        scene={
            "bg": "gate",
            "figures": [
                figure("gate", 360, 1600, 0.94, look=10),
                figure("coat_stand", 740, 1580, 1.06, coat=True, outfit="coat", look=-4),
            ],
            "props": [prop("car", (800, 960), s=0.8, light=False, **{"z": "back"})],
            "type": card(card="lines", rows=["SIXTY, MAYBE SEVENTY", "NO NAME GIVEN"], size=54, at=[540, 380]),
            "grade": ["#0E1C26", 0.08],
            "vig": 0.2,
        },
    ),
    # L25 · the wallet opened, counted with a thumb, all eighty.
    dict(
        camera={"move": "push", "amount": 0.03},
        scene={
            "bg": "gate",
            "figures": [figure("count", 540, 1560, 1.1, look=0, tilt=10)],
            "props": [
                prop("wallet", (0, 0), hold="both", dy=-10, rot=-4, s=1.15),
                prop("note", (860, 1200), rot=14, s=0.8, **{"in": 0.6, "from": [1360, 900]}),
            ],
            "type": card(card="lines", rows=["ALL EIGHTY OF THEM"], size=50, at=[540, 380], **{"in": 0.4}),
            "grade": ["#0E1C26", 0.08],
            "vig": 0.2,
        },
    ),
    # L26 · "Eighty," he said.
    dict(
        camera={"move": "hold"},
        scene={
            "bg": "gate",
            "figures": [figure("coat_stand", 800, 1600, 0.88, coat=True, outfit="coat", look=-10)],
            "type": card(card="number", value="80", sub="HE SAID", at=[430, 620], s=1.2, **{"in": 0.1}),
            "grade": ["#0E1C26", 0.08],
            "vig": 0.2,
        },
    ),
    # L27 · the three questions at the gate.
    dict(
        camera={"move": "hold"},
        scene={
            "bg": "gate",
            "figures": [
                figure("gate", 250, 1600, 0.82, look=8),
                figure("coat_stand", 830, 1600, 0.82, coat=True, outfit="coat", look=-8),
            ],
            "type": card(card="lines", rows=["DID YOU LOOK INSIDE", "FOUR THOUSAND"], size=52, at=[540, 620], stagger=0.3),
            "grade": ["#0E1C26", 0.08],
            "vig": 0.2,
        },
    ),
    # L28 · and your name.
    dict(
        camera={"move": "push", "amount": 0.02},
        scene={
            "bg": "gate",
            "props": [prop("badge", (540, 1080), rot=-6, s=1.7, **{"in": 0.2})],
            "type": card(card="lines", rows=["TOM ALDRIDGE", "NIGHTS · BAY FOUR"], size=56, at=[540, 400], **{"in": 0.5}),
            "grade": ["#0E1C26", 0.08],
            "vig": 0.2,
        },
    ),
    # L29 · thank you, Tom Aldridge. The car went out of the gate.
    dict(
        camera={"move": "pull", "amount": 0.02},
        scene={
            "bg": "gate",
            "figures": [figure("gate", 300, 1600, 0.95, look=14)],
            "props": [
                prop("car", (760, 940), s=0.95, **{"z": "back"}),
                prop("barrier", (920, 1580), s=0.9, arm=-1, **{"z": "back"}),
            ],
            "type": card(card="mono", value="23:06", sub="THE CAR LEFT", at=[380, 380]),
            "grade": ["#0E1C26", 0.08],
            "vig": 0.2,
        },
    ),
    # L30 · back inside, stacking boxes for another hour.
    dict(
        camera={"move": "drift", "amount": 0.014},
        scene={
            "bg": "depot",
            "figures": [figure("carry", 380, 1500, 1.0, to="lift", move=[0.4, 2.2])],
            "props": [prop("boxes", (770, 1500), cols=2, rows=2, s=0.9, **{"z": "back"})],
            "type": card(card="lines", rows=["ANOTHER HOUR"], size=56, at=[540, 400]),
            "grade": ["#22465C", 0.04],
            "vig": 0.08,
        },
    ),
    # L31 · four minutes past one: the badge comes off.
    dict(
        camera={"move": "push", "amount": 0.02},
        scene={
            "bg": "corridor",
            "figures": [
                figure("walk_a", 340, 1520, 0.95, to="walk_b", move=[0.2, 2.2], look=4),
                figure("walk_b", 700, 1540, 0.9, coat=True, outfit="coat", to="walk_a", move=[0.2, 2.2]),
            ],
            "props": [prop("badge", (890, 1320), rot=14, s=1.0, **{"in": 0.6})],
            "type": card(card="mono", value="01:04", sub="THE MEETING ROOM", at=[380, 380]),
            "grade": ["#22465C", 0.05],
            "vig": 0.12,
        },
    ),
    # L32 · dismissed with immediate effect, gross misconduct.
    dict(
        camera={"move": "push", "amount": 0.025, "parallax": 0.25},
        scene={
            "bg": "room",
            "figures": [figure("stand", 236, 1400, 1.0, face="flat", look=9, tilt=7)],
            "props": [prop("doc", (660, 680), w=640, h=820, rot=-4,
                          opts={"label": "KESTREL DISTRIBUTION", "stamp": "DISMISSED", "bars": 9, "seal": True},
                          **{"in": 0.2})],
            "grade": ["#22465C", 0.04],
            "vig": 0.1,
        },
    ),
    # L33 · what have I done; the letter will explain.
    dict(
        camera={"move": "drift", "amount": 0.012},
        scene={
            "bg": "room",
            "figures": [figure("stand_worry", 300, 1560, 0.92, look=6)],
            "props": [prop("doc", (790, 1360), w=420, h=560, rot=8, opts={"label": "KESTREL", "bars": 6}, **{"in": 0.4})],
            "type": card(card="lines", rows=["WHAT HAVE I DONE", "THE LETTER WILL EXPLAIN"], size=50, at=[540, 400], stagger=0.3),
            "grade": ["#22465C", 0.04],
            "vig": 0.1,
        },
    ),
    # L34 · can I get my coat.
    dict(
        camera={"move": "hold"},
        scene={
            "bg": "corridor",
            "figures": [figure("stand_worry", 340, 1520, 0.95, look=8)],
            "props": [prop("coat", (800, 1240), s=1.5, **{"in": 0.25})],
            "type": card(card="lines", rows=["CAN I GET MY COAT", "SOMEONE WILL BRING IT OUT"], size=48,
                         at=[540, 400], stagger=0.3),
            "grade": ["#22465C", 0.05],
            "vig": 0.12,
        },
    ),
    # L35 · home, with the quote still in the glovebox.
    dict(
        camera={"move": "drift", "amount": 0.012},
        scene={
            "bg": "car",
            "figures": [figure("sit_car", 480, 1420, 1.05, look=6)],
            "props": [prop("quote", (830, 1380), rot=-12, s=0.9)],
            "grade": ["#0E1C26", 0.08],
            "vig": 0.18,
        },
    ),
    # L36 · the money went back at four minutes past eleven.
    dict(
        camera={"move": "push", "amount": 0.03},
        scene={
            "bg": "gate",
            "props": [
                prop("money", (420, 1560), w=440, h=260, layers=9, **{"z": "back"}),
                prop("wallet", (420, 1390), s=1.35, rot=-6, **{"in": 0.3}),
                prop("puddle", (420, 1700), rx=380, ry=80),
            ],
            "type": card(card="mono", value="23:04", sub="FOUR MINUTES PAST ELEVEN", at=[540, 380]),
            "grade": ["#0E1C26", 0.08],
            "vig": 0.2,
        },
    ),
    # L37 · his name went back with it.
    dict(
        camera={"move": "push", "amount": 0.02},
        scene={
            "bg": "gate",
            "props": [
                prop("wallet", (330, 1320), s=1.4, rot=-8, **{"in": 0.05}),
                prop("badge", (760, 1340), rot=8, s=1.3, **{"in": 0.2}),
            ],
            "type": card(card="lines", rows=["HIS NAME WENT WITH IT"], size=56, at=[540, 500], **{"in": 0.35}),
            "caption": False,
            "grade": ["#0E1C26", 0.08],
            "vig": 0.2,
        },
    ),
    # L38 · the two hours. The span is on screen, and it fills.
    dict(
        camera={"move": "pull", "amount": 0.02},
        scene={
            "bg": "paper",
            "props": [
                prop("wallet", (250, 1330), s=0.95, rot=-8, drift=True, **{"in": 1.2}),
                prop("badge", (830, 1330), rot=8, s=0.95, drift=True, phase=2.2, **{"in": 1.6}),
            ],
            "type": [
                card(card="span", from_="23:04", to="01:04", note="TWO HOURS", at=[540, 640], **{"in": 0.1, "dur": 7.0}),
                card(card="lines", rows=["THE MONEY WENT BACK", "HIS NAME WENT WITH IT"], size=58,
                     at=[540, 1010], **{"in": 3.4}),
            ],
            "grade": ["#22465C", 0.04],
            "vig": 0.08,
        },
    ),
]


def line_times(script: Path) -> list[tuple[str, float]]:
    text = script.read_text(encoding="utf-8")
    out = []
    for match in LINE.finditer(text):
        number, minutes, seconds, tenths = match.groups()
        out.append((f"L{int(number):02d}", int(minutes) * 60 + int(seconds) + int(tenths) / 10))
    return out


def clock(seconds: float) -> str:
    total = int(seconds)
    return f"{total // 60:02d}:{total % 60:02d}"


def build(folder: Path, duration: float) -> list[dict]:
    times = line_times(folder / "script.md")
    if len(times) != len(BEATS):
        raise SystemExit(f"{folder.name}: {len(times)} lines but {len(BEATS)} beats. They have to match.")
    shots = []
    for index, (line_id, start) in enumerate(times):
        begin = 0.0 if index == 0 else round(max(0.0, start - 0.3), 3)
        end = round(times[index + 1][1] - 0.3, 3) if index + 1 < len(times) else round(duration, 3)
        if index + 1 < len(times) and times[index + 1][1] - 0.3 < begin:
            end = round(times[index + 1][1], 3)
        beat = BEATS[index]
        scene = copy.deepcopy(beat["scene"])
        # The caption plate owns the bottom of the frame, so a figure placed below
        # 1400 is pulled up: the picture keeps its front-to-back order, and no
        # one's feet disappear behind the narration.
        for figure_spec in scene.get("figures", []):
            y = figure_spec.get("y", 1450)
            if y > 1400:
                figure_spec["y"] = round(1400 + (y - 1400) * 0.35)
        scene["chip"] = clock(start)
        shot = {
            "id": f"s{index + 1:02d}",
            "kind": "scene",
            "start": begin,
            "end": end,
            "scene": scene,
        }
        if beat.get("camera"):
            shot["camera"] = beat["camera"]
        shots.append(shot)
    # the span card names its fields "from"/"to"; "from" is a YAML keyword clash in
    # python keyword form, so it is carried as from_ and renamed here.
    for shot in shots:
        cards = shot["scene"].get("type")
        for card in cards if isinstance(cards, list) else [cards] if cards else []:
            if "from_" in card:
                card["from"] = card.pop("from_")
    return shots


def main(argv: list[str]) -> int:
    if len(argv) != 2:
        print(__doc__)
        return 2
    folder = Path(argv[1])
    import check_sources

    episode = check_sources.load_episode(folder)
    shots = build(folder, float(episode["duration"]))
    (folder / "shots.yaml").write_text(
        yaml.safe_dump(shots, sort_keys=True, allow_unicode=True, width=100),
        encoding="utf-8",
    )
    print(f"{folder.name}: {len(shots)} shots -> shots.yaml")
    return 0


if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))
    sys.exit(main(sys.argv))
