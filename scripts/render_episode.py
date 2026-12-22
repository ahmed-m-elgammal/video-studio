#!/usr/bin/env python3
"""Render one episode to a master and a review copy.

    python scripts/render_episode.py episodes/ep001-wow-signal
    python scripts/render_episode.py episodes/ep001-wow-signal --dry-run

The episode is the input; nothing about the film is typed here. The script:

  1. runs check_sources.py, so an unsourced claim stops the render;
  2. reads episode.yaml, script.md and shots.yaml, and checks that the shots
     cover the whole episode with no gap and no overlap;
  3. writes out/scene/index.html, a page that draws every shot from shots.yaml;
  4. synthesises each narration line at its declared time, mixes the voice with
     the episode's music, and masters it;
  5. renders the frames with the explainer-video engine, muxes the audio, and
     encodes two files: the master to publish, and a small review copy.

The engine is pinned to a commit and cloned into .engine/ on first use, so a
render on your laptop and a render in Actions use the same code. --dry-run stops
after step 3 and prints the commands it would run, which is the fast way to
check an episode's timing before spending ten minutes on frames.
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

import yaml

import check_sources

REPO_ROOT = Path(__file__).resolve().parent.parent
TEMPLATE = REPO_ROOT / "scripts" / "scene_template.html"

# The one person in every film. There is exactly one of these, it is versioned
# here, and every episode draws it. An episode may change where it stands, how
# big it is and what is around it. It may never draw a different person.
PERSONA_DIR = REPO_ROOT / "assets"
# One character, two poses. A shot picks a pose the way it picks a framing.
POSES = {"seated": "listener.svg", "standing": "listener-standing.svg"}
PAYLOAD_MARKER = "/*__EPISODE_JSON__*/"
# The story lane's typefaces, copied beside the scene page on every story render.
STORY_FONTS = REPO_ROOT / "stories" / "style" / "fonts"

# The engine. Pinned, because a render should not change under you because
# someone pushed to main.
ENGINE_REPO = "https://github.com/doorlessai/explainer-video"
ENGINE_PIN = "47369c4ae24036b039a5edf14ee260b03a516355"

SHOT_KINDS = {
    "title": "a kicker, one display line, an underline and an optional sub-line",
    "counter": "a number counting from `from` to `to`, with a unit and optional sub-line",
    "progress": "a bar filling to full over the shot, split into `segments` cells",
    "stat": "one large value, a label, and an optional bar",
    "lines": "rows of text appearing one after another",
    "record": "a column of characters with a value bar beside each, optionally circled",
    "spectrum": "a noise floor with one spike, an axis label and an optional band bracket",
    "timeline": "a baseline with `ticks` marks filling in, with end labels",
    "card": "a framed document card: title, authors, venue, date, stamp",
    "finale": "two or three large lines, with an optional small note",
    "figure": "the Listener in the dark: `scene` is dark, desk or antenna, with framing and an optional spike",
    "listener": "the close: the Listener, small, with the carrier still up on screen",
    "burst": "a fast cascade of `count` marks, with a hard punch on the first frame",
    "still": "a plain paragraph of text",
    "trace": "a signal that draws itself: `points`, or a `shape`, on an axis",
    "scene": "the story-lane rig: a background, a pose, props and a camera",
}

# The story lane's vocabulary, kept here so a typo fails in Python instead of
# drawing nothing in the browser. Both lists mirror scripts/scene_template.html.
STORY_BACKGROUNDS = {
    "plain", "paper", "depot", "street", "gate", "car", "room", "corridor", "night",
}
STORY_PROPS = {
    "note", "money", "wallet", "van", "car", "puddle", "waterFront", "rain", "splashes",
    "doc", "photo", "keyCard", "ticket", "magnifier", "barrier", "gatePost", "reader",
    "plate", "badge", "phone", "boxes", "coat", "folder", "quote", "contact",
}
STORY_POSES = {
    "stand", "stand_worry", "walk_a", "walk_b", "reach", "hold", "hold_low", "carry",
    "lift", "sit_stack", "sit_stack_up", "sit_car", "sit_car_read", "phone", "gate",
    "gate_talk", "coat_stand", "count", "look_down",
}
STORY_CARDS = {"number", "lines", "mono", "span"}

# The motion system. Every one of these is optional on a shot, and a shot that
# names none of them renders exactly as it did before the system existed: see
# docs/motion-system.md and scripts/check_motion.py.
CAMERA_MOVES = {"push", "pull", "drift", "rack", "hold"}
CAMERA_EASES = {"linear", "smooth", "in", "out"}
TRANSITIONS = {"cut", "dissolve", "veil", "sweep"}
ENTRANCES = {"rise", "settle", "track", "mask", "cut"}
ENV_PARTS = {"light", "horizon", "ticks", "mass"}
TRACE_SHAPES = {"rise-fall", "rise", "decay", "noise", "pulse"}
MOTION_TEXTURES = {"off", "film"}
MOTION_FLAGS = (
    "resolve", "head", "paper", "draw_on", "land", "grow", "steps",
)

REQUIRED_SHOT_KEYS = ("id", "kind", "start", "end")

# Two files come out of one render.
#
# The master is the one that gets published: H.264 High, a high quality ceiling and
# a bitrate ceiling high enough that YouTube's re-encoder is never handed a thin
# source. The review copy is small enough to download and watch on a phone while
# deciding whether the cut is right. They are never interchangeable, so their names
# say which is which.
# The master does not re-encode the picture at all. The renderer already encodes
# the frames at CRF 18 from its own lossless frame pipe, and encoding that again at
# a higher setting cannot put back what the first pass removed; it only adds a
# generation. So the master keeps the picture bit for bit and takes the audio
# straight from the 48 kHz mix at 256 kbps, which is the one place a copy can
# actually gain something. A bitrate floor on this content would be theatre: a
# CRF 16 pass over a near-black film with static type comes out around 0.5 Mbps
# because there is almost nothing in it to spend bits on.
MASTER_AUDIO = "256k"
SILENT_FLOOR_DB = -50.0

REVIEW_ENCODE = {
    "scale": "720:1280",
    "crf": "30",
    "preset": "veryfast",
    "audio": "96k",
}

# What has to be on the machine before a render can finish, and what each one is for.
REQUIRED_TOOLS = {
    "git": "clone the engine at its pinned commit",
    "node": "render the frames",
    "npm": "install the engine's packages",
    "ffmpeg": "build the voice track and mux the film",
    "ffprobe": "check the finished file",
}


class RenderError(Exception):
    """A problem worth stopping for, with a message meant for a person."""


# ------------------------------------------------------------------- shots.yaml


def load_persona(pose: str) -> dict:
    """Read one Listener pose into primitives the scene can draw.

    Deliberately a small subset: a silhouette needs filled shapes and, where the
    drawing uses an open line (the headphone band, the arm), a stroked one. An
    unsupported element is an error rather than a silently missing limb.
    """
    import xml.etree.ElementTree as ElementTree

    asset = PERSONA_DIR / POSES[pose]
    if not asset.is_file():
        raise RenderError(
            f"{asset} is missing. It is the shared Listener asset that every episode draws; "
            "a render without it would show a film with no person in it."
        )
    try:
        root = ElementTree.parse(asset).getroot()
    except ElementTree.ParseError as error:
        raise RenderError(f"{asset} is not valid XML: {error}") from error

    view_box = [float(value) for value in (root.get("viewBox") or "0 0 300 300").split()]
    if len(view_box) != 4:
        raise RenderError(f"{asset}: viewBox has to be four numbers, got {root.get('viewBox')!r}.")
    vx, vy, vw, vh = view_box

    parts: list[dict] = []

    def walk(element, inherited):
        tag = element.tag.split("}")[-1]
        attrs = dict(inherited)
        for key in ("fill", "stroke-width", "stroke-linecap", "stroke-linejoin"):
            if element.get(key) is not None:
                attrs[key] = element.get(key)
        if tag in {"svg", "g", "title", "desc", "metadata"}:
            for child in element:
                walk(child, attrs)
            return

        stroke_width = float(attrs.get("stroke-width") or 0)
        stroked = attrs.get("fill") == "none" and stroke_width > 0

        if tag == "ellipse":
            parts.append({
                "t": "e",
                "cx": float(element.get("cx", 0)), "cy": float(element.get("cy", 0)),
                "rx": float(element.get("rx", 0)), "ry": float(element.get("ry", 0)),
            })
        elif tag == "circle":
            radius = float(element.get("r", 0))
            parts.append({
                "t": "e",
                "cx": float(element.get("cx", 0)), "cy": float(element.get("cy", 0)),
                "rx": radius, "ry": radius,
            })
        elif tag == "rect":
            x = float(element.get("x", 0))
            y = float(element.get("y", 0))
            w = float(element.get("width", 0))
            h = float(element.get("height", 0))
            # A background plate is the artboard, not the drawing: skip it.
            if x <= vx and y <= vy and w >= vw and h >= vh:
                return
            parts.append({"t": "r", "x": x, "y": y, "w": w, "h": h,
                          "rx": float(element.get("rx") or 0)})
        elif tag == "path":
            path_data = (element.get("d") or "").strip()
            if not path_data:
                raise RenderError(f"{asset}: a <path> has no d attribute.")
            if stroked:
                parts.append({"t": "p", "d": path_data, "sw": stroke_width,
                              "cap": attrs.get("stroke-linecap") or "butt",
                              "join": attrs.get("stroke-linejoin") or "miter"})
            else:
                parts.append({"t": "p", "d": path_data})
        elif tag == "polygon":
            parts.append({"t": "g", "pts": (element.get("points") or "").strip()})
        else:
            raise RenderError(
                f"{asset} uses <{tag}>, which the scene cannot draw. "
                "The asset may only use ellipse, circle, rect, path and polygon: a silhouette is filled shapes."
            )

    walk(root, {})
    if not parts:
        raise RenderError(f"{asset} has no shapes in it.")
    return {"viewBox": view_box, "parts": parts}


def load_shots(path: Path, duration: float) -> list[dict]:
    if not path.is_file():
        raise RenderError(f"{path} is missing. Every episode needs a shot list.")

    try:
        raw = yaml.safe_load(path.read_text(encoding="utf-8"))
    except yaml.YAMLError as error:
        raise RenderError(f"{path} is not valid YAML:\n{error}") from error

    if isinstance(raw, dict) and "shots" in raw:
        raw = raw["shots"]
    if not isinstance(raw, list) or not raw:
        raise RenderError(f"{path} has to be a list of shots, one per stretch of narration.")

    shots: list[dict] = []
    seen: set[str] = set()
    for index, shot in enumerate(raw, start=1):
        if not isinstance(shot, dict):
            raise RenderError(f"{path}: shot {index} is not a mapping.")
        missing = [key for key in REQUIRED_SHOT_KEYS if key not in shot]
        if missing:
            raise RenderError(f"{path}: shot {index} is missing {', '.join(missing)}.")
        shot_id = str(shot["id"])
        if shot_id in seen:
            raise RenderError(f"{path}: shot id {shot_id!r} is used twice.")
        seen.add(shot_id)
        kind = str(shot["kind"])
        if kind not in SHOT_KINDS:
            raise RenderError(
                f"{path}: shot {shot_id} has kind {kind!r}. The kinds are: "
                + ", ".join(sorted(SHOT_KINDS))
                + ". Add one to scripts/scene_template.html if you need a new look."
            )
        try:
            start = float(shot["start"])
            end = float(shot["end"])
        except (TypeError, ValueError):
            raise RenderError(f"{path}: shot {shot_id} has a start or end that is not a number.")
        if end <= start:
            raise RenderError(f"{path}: shot {shot_id} ends at {end}s, at or before its start {start}s.")
        shot["id"] = shot_id
        shot["kind"] = kind
        shot["start"] = round(start, 3)
        shot["end"] = round(end, 3)
        validate_shot(path, shot)
        shots.append(shot)

    shots.sort(key=lambda item: item["start"])

    # Coverage: a gap is a black frame nobody planned, an overlap is two shots
    # fighting over the same second.
    if abs(shots[0]["start"]) > 0.02:
        raise RenderError(
            f"{path}: the first shot starts at {shots[0]['start']}s, not 0. "
            "The episode has to be covered from the first frame."
        )
    for previous, following in zip(shots, shots[1:]):
        if following["start"] - previous["end"] > 0.02:
            raise RenderError(
                f"{path}: {previous['end']}s to {following['start']}s is a gap between "
                f"shot {previous['id']} and shot {following['id']}. Nothing would be drawn there."
            )
        if previous["end"] - following["start"] > 0.02:
            raise RenderError(
                f"{path}: shot {previous['id']} ends at {previous['end']}s but shot "
                f"{following['id']} starts at {following['start']}s. Shots cannot overlap."
            )
    if abs(shots[-1]["end"] - duration) > 0.02:
        raise RenderError(
            f"{path}: the last shot ends at {shots[-1]['end']}s but the episode is "
            f"{duration}s long. Change the shot or the duration; they have to agree."
        )
    return shots


def validate_scene(path: Path, shot_id: str, scene) -> None:
    """A story beat: a background, at least one pose, and known prop names."""
    if not isinstance(scene, dict):
        raise RenderError(f"{path}: shot {shot_id} (scene) needs a `scene:` mapping.")
    background = scene.get("bg")
    if background is not None and str(background) not in STORY_BACKGROUNDS:
        raise RenderError(
            f"{path}: shot {shot_id} (scene) has bg {background!r}. The backgrounds are: "
            + ", ".join(sorted(STORY_BACKGROUNDS))
        )
    figures = scene.get("figures")
    if figures is None:
        figures = [{"pose": scene.get("pose")}] if scene.get("pose") else []
    if not isinstance(figures, list):
        raise RenderError(f"{path}: shot {shot_id} (scene) needs `figures` as a list.")
    for figure in figures:
        if not isinstance(figure, dict):
            raise RenderError(f"{path}: shot {shot_id} (scene) has a figure that is not a mapping.")
        for key in ("pose", "to"):
            name = figure.get(key)
            if name is None:
                continue
            if str(name) not in STORY_POSES:
                raise RenderError(
                    f"{path}: shot {shot_id} (scene) has {key} {name!r}. The poses are: "
                    + ", ".join(sorted(STORY_POSES))
                )
        if figure.get("pose") is None and figure.get("to") is None:
            raise RenderError(f"{path}: shot {shot_id} (scene) has a figure with no pose.")
    props = scene.get("props") or []
    if not isinstance(props, list):
        raise RenderError(f"{path}: shot {shot_id} (scene) needs `props` as a list.")
    for prop in props:
        if not isinstance(prop, dict) or "type" not in prop:
            raise RenderError(f"{path}: shot {shot_id} (scene) has a prop with no `type`.")
        name = str(prop["type"])
        if name not in STORY_PROPS:
            raise RenderError(
                f"{path}: shot {shot_id} (scene) has prop {name!r}. The props are: "
                + ", ".join(sorted(STORY_PROPS))
            )
        if "at" in prop:
            at = prop["at"]
            if not isinstance(at, list) or len(at) != 2:
                raise RenderError(f"{path}: shot {shot_id} (scene) prop {name} has `at` that is not [x, y].")
        elif not prop.get("hold") and name != "rain":
            raise RenderError(
                f"{path}: shot {shot_id} (scene) prop {name} needs `at: [x, y]` or `hold: L|R|both`."
            )
    cards = scene.get("type")
    if cards is None:
        cards = []
    elif isinstance(cards, dict):
        cards = [cards]
    if not isinstance(cards, list):
        raise RenderError(f"{path}: shot {shot_id} (scene) has `type` that is neither a card nor a list.")
    for card in cards:
        if not isinstance(card, dict):
            raise RenderError(f"{path}: shot {shot_id} (scene) has a type card that is not a mapping.")
        kind = card.get("card")
        if kind is not None and str(kind) not in STORY_CARDS:
            raise RenderError(
                f"{path}: shot {shot_id} (scene) has type card {kind!r}. The cards are: "
                + ", ".join(sorted(STORY_CARDS))
            )


def validate_shot(path: Path, shot: dict) -> None:
    """Per-kind checks, so a missing field fails here and not inside the browser."""
    kind = shot["kind"]
    shot_id = shot["id"]
    if kind in {"title", "card"} and not shot.get("display") and not shot.get("title"):
        raise RenderError(f"{path}: shot {shot_id} ({kind}) needs `display` or `title`.")
    if kind == "counter":
        if "from" not in shot or "to" not in shot:
            raise RenderError(f"{path}: shot {shot_id} (counter) needs `from` and `to`.")
    if kind == "stat" and not shot.get("value"):
        raise RenderError(f"{path}: shot {shot_id} (stat) needs `value`.")
    if kind == "still" and not shot.get("text"):
        raise RenderError(f"{path}: shot {shot_id} (still) needs `text`.")
    if kind == "scene":
        validate_scene(path, shot_id, shot.get("scene"))
    if kind in {"lines", "finale"} and not shot.get("rows"):
        raise RenderError(f"{path}: shot {shot_id} ({kind}) needs `rows`.")
    if kind == "record":
        chars = shot.get("chars")
        values = shot.get("values")
        if not isinstance(chars, str) or not chars:
            raise RenderError(f"{path}: shot {shot_id} (record) needs a `chars` string.")
        if not isinstance(values, list) or len(values) != len(chars):
            raise RenderError(
                f"{path}: shot {shot_id} (record) needs `values` with one number per "
                f"character; {chars} has {len(chars)} characters."
            )
        for name, low, high in (("top", -200.0, 1600.0), ("cell", 60.0, 220.0), ("note_size", 40.0, 220.0)):
            if name in shot:
                try:
                    value = float(shot[name])
                except (TypeError, ValueError):
                    raise RenderError(f"{path}: shot {shot_id} (record) has `{name}` that is not a number.")
                if not low <= value <= high:
                    raise RenderError(
                        f"{path}: shot {shot_id} (record) has {name} {value}; it is {low:g} to {high:g}."
                    )
        if "note_color" in shot and not isinstance(shot["note_color"], str):
            raise RenderError(
                f"{path}: shot {shot_id} (record) has `note_color` that is not a colour string."
            )
    if kind in {"figure", "listener"}:
        scene = str(shot.get("scene") or "dark")
        if scene not in {"dark", "desk", "antenna"}:
            raise RenderError(
                f"{path}: shot {shot_id} ({kind}) has scene {scene!r}. The scenes are dark, desk and antenna; "
                "add one to scripts/scene_template.html if you need a new one."
            )
        shot["scene"] = scene
        if "persona" in shot or "shape" in shot or "svg" in shot:
            raise RenderError(
                f"{path}: shot {shot_id} tries to set its own figure. There is one Listener, in "
                "assets/listener.svg and assets/listener-standing.svg, and every episode draws those "
                "files. Change the framing here; change the person there, for every film at once."
            )
        pose = str(shot.get("pose") or "seated")
        if pose not in POSES:
            raise RenderError(
                f"{path}: shot {shot_id} ({kind}) asks for pose {pose!r}. The poses are "
                f"{', '.join(sorted(POSES))}; the Listener has no others, and a film does not get "
                "a third one."
            )
        shot["pose"] = pose
    if kind == "burst":
        try:
            shot["count"] = int(shot.get("count", 0))
        except (TypeError, ValueError):
            raise RenderError(f"{path}: shot {shot_id} (burst) needs `count` as a number.")
        if shot["count"] < 2:
            raise RenderError(f"{path}: shot {shot_id} (burst) needs a count of at least 2.")
    if "grain" in shot:
        try:
            grain = float(shot["grain"])
        except (TypeError, ValueError):
            raise RenderError(f"{path}: shot {shot_id} has `grain` that is not a number.")
        if not 0.0 <= grain <= 0.2:
            raise RenderError(
                f"{path}: shot {shot_id} has grain {grain}; it is an alpha, 0 to 0.2. "
                "Lower it on shots that are mostly empty field."
            )
    if "bins" in shot:
        try:
            bins = int(shot["bins"])
        except (TypeError, ValueError):
            raise RenderError(f"{path}: shot {shot_id} has `bins` that is not a number.")
        if not 8 <= bins <= 600:
            raise RenderError(f"{path}: shot {shot_id} has bins {bins}; it is 8 to 600.")
    if kind == "spectrum" and "at" not in shot:
        raise RenderError(
            f"{path}: shot {shot_id} (spectrum) needs `at`, where the spike sits, 0 to 1."
        )
    if kind == "trace":
        points = shot.get("points")
        if points is not None:
            if not isinstance(points, list) or len(points) < 2:
                raise RenderError(
                    f"{path}: shot {shot_id} (trace) needs `points` as a list of at least two numbers."
                )
            for value in points:
                if not isinstance(value, (int, float)):
                    raise RenderError(
                        f"{path}: shot {shot_id} (trace) has a point that is not a number: {value!r}."
                    )
        shape = str(shot.get("shape") or "rise-fall")
        if shape not in TRACE_SHAPES:
            raise RenderError(
                f"{path}: shot {shot_id} (trace) has shape {shape!r}. The shapes are: "
                + ", ".join(sorted(TRACE_SHAPES))
                + ", or give it `points`."
            )
        shot["shape"] = shape
    for flag in MOTION_FLAGS:
        if flag in shot and not isinstance(shot[flag], bool):
            raise RenderError(
                f"{path}: shot {shot_id} has `{flag}: {shot[flag]!r}`. It is true or false."
            )
    # `reveal` means two different things, so it is checked per kind: on a record
    # it is the original integer that means "how much of the column is already
    # up", and on a spectrum it is the new flag for the sweep.
    if kind == "spectrum" and "reveal" in shot and not isinstance(shot["reveal"], bool):
        raise RenderError(
            f"{path}: shot {shot_id} (spectrum) has `reveal: {shot['reveal']!r}`. "
            "On a spectrum it is true or false: whether the floor sweeps in."
        )
    if kind == "record" and "reveal" in shot:
        try:
            float(shot["reveal"])
        except (TypeError, ValueError):
            raise RenderError(
                f"{path}: shot {shot_id} (record) has `reveal: {shot['reveal']!r}`. "
                "On a record it is the number of seconds of reveal to skip, as a number."
            )
    if "camera" in shot:
        validate_camera(path, shot)
    if "transition" in shot:
        validate_transition(path, shot)
    if "env" in shot:
        validate_env(path, shot)
    if "type" in shot:
        validate_type(path, shot)


def validate_camera(path: Path, shot: dict) -> None:
    """The camera rig: shorthands, or keyframes, never both."""
    shot_id = shot["id"]
    spec = shot["camera"]
    if not isinstance(spec, dict):
        raise RenderError(f"{path}: shot {shot_id} has `camera` that is not a mapping.")
    span = shot["end"] - shot["start"]

    if "keys" in spec:
        if spec.get("move"):
            raise RenderError(
                f"{path}: shot {shot_id} gives the camera both `keys` and `move`. "
                "A move is shorthand for keys; use one or the other."
            )
        keys = spec["keys"]
        if not isinstance(keys, list) or len(keys) < 2:
            raise RenderError(
                f"{path}: shot {shot_id} camera `keys` needs at least two keyframes, [at, dx, dy, scale]."
            )
        previous = -1.0
        for index, key in enumerate(keys, start=1):
            if not isinstance(key, (list, tuple)) or len(key) != 4:
                raise RenderError(
                    f"{path}: shot {shot_id} camera key {index} is {key!r}; it has to be [at, dx, dy, scale]."
                )
            try:
                at, dx, dy, scale = (float(v) for v in key)
            except (TypeError, ValueError):
                raise RenderError(f"{path}: shot {shot_id} camera key {index} has a value that is not a number.")
            if not 0.0 <= at <= 1.0:
                raise RenderError(
                    f"{path}: shot {shot_id} camera key {index} sits at {at}; `at` is a fraction of the shot, 0 to 1."
                )
            if at < previous:
                raise RenderError(
                    f"{path}: shot {shot_id} camera keys are out of order at key {index}. "
                    "They are read in time order, so the `at` values have to climb."
                )
            previous = at
            if scale <= 0:
                raise RenderError(f"{path}: shot {shot_id} camera key {index} has scale {scale}; it has to be positive.")
    else:
        move = str(spec.get("move") or "drift")
        if move not in CAMERA_MOVES:
            raise RenderError(
                f"{path}: shot {shot_id} camera move {move!r}. The moves are: "
                + ", ".join(sorted(CAMERA_MOVES))
                + ", or give it `keys`."
            )
        if move == "rack" and not (spec.get("from") or spec.get("to")):
            raise RenderError(
                f"{path}: shot {shot_id} is a camera rack with no framings. "
                "Give it `from: {x, y, scale}` and `to: {x, y, scale}` to move between."
            )
        if move in {"push", "pull", "drift", "rack"} and span < 2.0:
            print(
                f"  warning: {path.name} shot {shot_id} is {span:.1f}s and asks for a camera {move}. "
                "A move that short does not read as a move."
            )

    if "ease" in spec and str(spec["ease"]) not in CAMERA_EASES:
        raise RenderError(
            f"{path}: shot {shot_id} camera ease {spec['ease']!r}. The eases are: "
            + ", ".join(sorted(CAMERA_EASES))
            + "."
        )
    if "parallax" in spec:
        try:
            parallax = float(spec["parallax"])
        except (TypeError, ValueError):
            raise RenderError(f"{path}: shot {shot_id} camera parallax is not a number.")
        if not 0.0 <= parallax <= 1.0:
            raise RenderError(
                f"{path}: shot {shot_id} camera parallax is {parallax}; it is a depth ratio, 0 to 1."
            )


def validate_transition(path: Path, shot: dict) -> None:
    """A transition belongs to the shot it brings in."""
    shot_id = shot["id"]
    spec = shot["transition"]
    if not isinstance(spec, dict):
        raise RenderError(f"{path}: shot {shot_id} has `transition` that is not a mapping.")
    if "out" in spec:
        raise RenderError(
            f"{path}: shot {shot_id} sets `transition.out`. A transition belongs to the shot it "
            "brings in, because a shot's end and the next shot's start are the same instant. Use `in`."
        )
    kind = str(spec.get("in") or "cut")
    if kind not in TRANSITIONS:
        raise RenderError(
            f"{path}: shot {shot_id} transition {kind!r}. The transitions are: "
            + ", ".join(sorted(TRANSITIONS))
            + "."
        )
    try:
        dur = float(spec.get("dur", 0.35))
    except (TypeError, ValueError):
        raise RenderError(f"{path}: shot {shot_id} transition `dur` is not a number.")
    if not 0.0 < dur <= 1.5:
        raise RenderError(
            f"{path}: shot {shot_id} transition lasts {dur}s. It has to be over 0 and at most 1.5."
        )
    span = shot["end"] - shot["start"]
    if dur > span * 0.4:
        print(
            f"  warning: {path.name} shot {shot_id} spends {dur:.2f}s of a {span:.2f}s shot in a "
            f"{kind}. The shot has to survive on its own for the rest."
        )


def validate_env(path: Path, shot: dict) -> None:
    shot_id = shot["id"]
    env = shot["env"]
    if not isinstance(env, dict):
        raise RenderError(f"{path}: shot {shot_id} has `env` that is not a mapping.")
    unknown = set(env) - ENV_PARTS
    if unknown:
        raise RenderError(
            f"{path}: shot {shot_id} env has {', '.join(sorted(unknown))}, which nothing draws. "
            "The parts are: " + ", ".join(sorted(ENV_PARTS)) + "."
        )
    for part, values in env.items():
        if not isinstance(values, dict):
            raise RenderError(f"{path}: shot {shot_id} env.{part} is not a mapping.")
    lights = 1 if "light" in env else 0
    if lights > 1:
        raise RenderError(f"{path}: shot {shot_id} has more than one light in `env`.")


def validate_type(path: Path, shot: dict) -> None:
    shot_id = shot["id"]
    spec = shot["type"]
    if not isinstance(spec, dict):
        raise RenderError(f"{path}: shot {shot_id} has `type` that is not a mapping.")
    for key in ("enter", "label_enter"):
        if key in spec and str(spec[key]) not in ENTRANCES:
            raise RenderError(
                f"{path}: shot {shot_id} type {key} {spec[key]!r}. The entrances are: "
                + ", ".join(sorted(ENTRANCES))
                + "."
            )
    if "stagger" in spec:
        try:
            stagger = float(spec["stagger"])
        except (TypeError, ValueError):
            raise RenderError(f"{path}: shot {shot_id} type `stagger` is not a number.")
        if not 0.0 <= stagger <= 1.0:
            raise RenderError(
                f"{path}: shot {shot_id} type stagger is {stagger}; it is a fraction of the shot, 0 to 1."
            )


def motion_payload(episode: dict) -> dict:
    """The film-level motion settings, checked here so a typo cannot pass quietly."""
    motion = episode.get("motion") or {}
    if not isinstance(motion, dict):
        raise RenderError("episode.yaml has `motion` that is not a mapping.")
    texture = str(motion.get("texture") or "off")
    if texture not in MOTION_TEXTURES:
        raise RenderError(
            f"episode.yaml motion texture {texture!r}. The textures are: "
            + ", ".join(sorted(MOTION_TEXTURES))
            + "."
        )
    grain = float(motion.get("grain", 0.05))
    if not 0.0 <= grain <= 0.2:
        raise RenderError(f"episode.yaml motion grain is {grain}; it is an alpha, 0 to 0.2.")
    weave = float(motion.get("weave", 0.5))
    if not 0.0 <= weave <= 3.0:
        raise RenderError(f"episode.yaml motion weave is {weave} pixels; it is under a pixel or two by design.")
    return {"texture": texture, "grain": grain, "weave": weave}


# ---------------------------------------------------------------------- scene


def build_payload(
    episode: dict, lines: list[check_sources.ScriptLine], shots: list[dict], fps: int = 30
) -> dict:
    duration = float(episode["duration"])
    timed = []
    for index, line in enumerate(lines):
        end = lines[index + 1].start if index + 1 < len(lines) else duration
        timed.append({"start": round(line.start, 3), "end": round(end, 3), "text": line.text})

    hud = episode.get("hud") or {}
    return {
        "slug": episode["slug"],
        "number": int(episode["number"]),
        "title": episode["title"],
        "duration": duration,
        "fps": int(fps),
        "aspect": str(episode["aspect"]),
        "hud": {
            "left": str(hud.get("left") or f"RECORD {int(episode['number']):03d}"),
            "right": str(hud.get("right") or str(episode["style"]).upper()),
        },
        "lines": timed,
        "personas": {pose: load_persona(pose) for pose in POSES},
        "motion": motion_payload(episode),
        "chrome": str(episode.get("chrome") or "documentary"),
        "fonts": "fonts/",
        "shots": shots,
    }


def write_scene(payload: dict, out_dir: Path) -> Path:
    template = TEMPLATE.read_text(encoding="utf-8")
    if PAYLOAD_MARKER not in template:
        raise RenderError(
            f"{TEMPLATE} has no {PAYLOAD_MARKER} marker, so the episode data cannot be injected."
        )
    data = json.dumps(payload, ensure_ascii=False, indent=1).replace("</", "<\\/")
    scene_dir = out_dir / "scene"
    scene_dir.mkdir(parents=True, exist_ok=True)
    if payload.get("chrome") == "story":
        copy_story_fonts(scene_dir)
    scene = scene_dir / "index.html"
    scene.write_text(template.replace(PAYLOAD_MARKER, data), encoding="utf-8")
    return scene


def copy_story_fonts(scene_dir: Path) -> None:
    """The look's typefaces travel with the scene: the page loads them beside itself.

    A story frame is drawn with Archivo Black, Inter and Space Mono, bundled in
    stories/style/fonts so the render is the same on any machine. The scene page
    asks for them as `fonts/<file>`, so they are copied next to it on every render.
    """
    if not STORY_FONTS.is_dir():
        raise RenderError(
            f"{STORY_FONTS} is missing, so the story typefaces cannot be loaded and "
            "the film would render in a fallback font."
        )
    target = scene_dir / "fonts"
    target.mkdir(parents=True, exist_ok=True)
    for face in sorted(STORY_FONTS.glob("*.woff2")):
        shutil.copyfile(face, target / face.name)


# --------------------------------------------------------------------- engine


def run(command: list[str], cwd: Path | None = None, what: str = "") -> None:
    """Run a command, streaming its output, and stop with a useful message on failure."""
    printable = " ".join(command)
    print(f"  $ {printable}")
    result = subprocess.run(command, cwd=str(cwd) if cwd else None)
    if result.returncode != 0:
        raise RenderError(
            f"{what or command[0]} failed with exit code {result.returncode}. The command was:\n"
            f"    {printable}\n"
            "The output above is the reason. Nothing was written to out/."
        )


def require_tools() -> None:
    """Fail at the top, with the missing tool named, instead of 40 lines into the audio."""
    missing = [name for name in REQUIRED_TOOLS if shutil.which(name) is None]
    if not missing:
        return
    lines = [f"{name} is not on PATH (needed to {REQUIRED_TOOLS[name]})." for name in missing]
    raise RenderError(
        "\n".join(lines)
        + "\nOn Ubuntu or Debian: sudo apt-get update && sudo apt-get install -y ffmpeg nodejs npm git"
        + "\nThe Render episode workflow installs all of these before it runs this script."
    )


def engine_ready(engine_dir: Path) -> Path:
    """Clone the pinned engine if needed and make sure it can run."""
    if not (engine_dir / "core" / "render" / "render-video.mjs").is_file():
        if engine_dir.exists() and any(engine_dir.iterdir()):
            raise RenderError(
                f"{engine_dir} exists but is not the explainer-video engine (no "
                "core/render/render-video.mjs). Delete it, or pass --engine-dir somewhere else."
            )
        print(f"Cloning the engine into {engine_dir} (first run only)")
        run(["git", "clone", "--quiet", ENGINE_REPO, str(engine_dir)], what="git clone")
    run(["git", "-C", str(engine_dir), "checkout", "--quiet", ENGINE_PIN], what="git checkout")

    if not (engine_dir / "node_modules").is_dir():
        print("Installing the engine's node packages (first run only, about a minute)")
        run(["npm", "install", "--no-audit", "--no-fund", "--loglevel", "error"], cwd=engine_dir, what="npm install")

    if not chromium_available():
        print("No Chrome found, so installing the engine's headless Chromium")
        run(
            ["npx", "--yes", "playwright-core", "install", "chromium"],
            cwd=engine_dir,
            what="playwright-core install chromium",
        )
    return engine_dir


def chromium_available() -> bool:
    if os.environ.get("CHROME_PATH") and Path(os.environ["CHROME_PATH"]).exists():
        return True
    for candidate in (
        "/usr/bin/google-chrome",
        "/usr/bin/google-chrome-stable",
        "/usr/bin/chromium",
        "/usr/bin/chromium-browser",
        "/snap/bin/chromium",
    ):
        if Path(candidate).exists():
            return True
    cache = Path.home() / ".cache" / "ms-playwright"
    if cache.is_dir() and any(cache.glob("chromium-*")):
        return True
    return False


# ---------------------------------------------------------------------- audio


def synthesize(engine_dir: Path, lines: list[check_sources.ScriptLine], episode: dict, audio_dir: Path) -> list[Path]:
    """One wav per line, so every line lands at the time script.md declares."""
    audio_dir.mkdir(parents=True, exist_ok=True)
    tts = engine_dir / "core" / "audio" / "tts_align.py"
    if not tts.is_file():
        raise RenderError(f"{tts} is missing from the engine, so the narration cannot be voiced.")

    voice = str(episode.get("voice") or "en-US-AndrewMultilingualNeural")
    rate = str(episode.get("rate") or "+0%")
    python = shutil.which("python3") or sys.executable

    wavs: list[Path] = []
    for line in lines:
        out_wav = audio_dir / f"{line.line_id}.wav"
        if out_wav.exists() and out_wav.stat().st_size > 0:
            print(f"  {line.line_id}: reusing {out_wav.name}")
            wavs.append(out_wav)
            continue
        print(f"  {line.line_id}: {len(line.text)} characters -> {voice} {rate}")
        run(
            [
                python,
                str(tts),
                "--text",
                line.text,
                "--voice",
                voice,
                "--rate",
                rate,
                "--out-wav",
                str(out_wav),
            ],
            what=f"narration for {line.line_id}",
        )
        if not out_wav.exists() or out_wav.stat().st_size == 0:
            raise RenderError(
                f"The voice for {line.line_id} produced no audio. The engine's TTS falls back to a "
                "local voice when edge-tts is unreachable; if this is a CI run, check that the "
                "job has network access and that edge-tts installed from requirements.txt."
            )
        wavs.append(out_wav)
    return wavs


def build_voice_track(wavs: list[Path], lines: list[check_sources.ScriptLine], duration: float, out_path: Path) -> Path:
    """Place every line's audio at its declared start time on one 48k stereo track."""
    if not wavs:
        raise RenderError("There is no narration to place.")
    inputs: list[str] = []
    filters: list[str] = []
    for index, (wav, line) in enumerate(zip(wavs, lines)):
        inputs += ["-i", str(wav)]
        delay_ms = int(round(line.start * 1000))
        filters.append(f"[{index}:a]adelay={delay_ms}|{delay_ms}[a{index}]")
    mix_inputs = "".join(f"[a{index}]" for index in range(len(wavs)))
    filter_complex = ";".join(filters) + (
        f";{mix_inputs}amix=inputs={len(wavs)}:normalize=0:dropout_transition=0[out]"
    )
    out_path.parent.mkdir(parents=True, exist_ok=True)
    run(
        [
            "ffmpeg", "-y", "-v", "error",
            *inputs,
            "-filter_complex", filter_complex,
            "-map", "[out]",
            "-ar", "48000", "-ac", "2",
            "-t", f"{duration:.3f}",
            str(out_path),
        ],
        what="placing the narration on the timeline",
    )
    return out_path


def mix(engine_dir: Path, voice_track: Path, episode: dict, out_path: Path) -> Path:
    """Voice plus the episode's music, mastered to -14 LUFS."""
    mixer = engine_dir / "core" / "audio" / "mix_master.py"
    if not mixer.is_file():
        raise RenderError(f"{mixer} is missing from the engine, so the audio cannot be mixed.")
    python = shutil.which("python3") or sys.executable
    command = [
        python,
        str(mixer),
        "--duration", f"{float(episode['duration']):.3f}",
        "--bgm", str(episode.get("bgm") or "docu_drone"),
        "--voice", str(voice_track),
        "--out", str(out_path),
    ]
    if episode.get("bgm_gain") is not None:
        command += ["--bgm-gain", str(episode["bgm_gain"])]
    run(command, what="the audio mix")
    if not out_path.exists() or out_path.stat().st_size == 0:
        raise RenderError(f"The mix produced no file at {out_path}.")
    return out_path


def silent_track(duration: float, out_path: Path) -> Path:
    run(
        [
            "ffmpeg", "-y", "-v", "error",
            "-f", "lavfi", "-i", "anullsrc=channel_layout=stereo:sample_rate=48000",
            "-t", f"{duration:.3f}", str(out_path),
        ],
        what="building a silent audio track",
    )
    return out_path


# --------------------------------------------------------------------- render


def make_master(render_file: Path, mix_wav: Path, target: Path) -> Path:
    """The publish file: the renderer's picture untouched, the mix as 256k AAC."""
    # The mix runs a fraction of a second past the picture. Cutting to the
    # picture's own duration keeps the master exactly as long as the render,
    # rather than trimming the last syllable with -shortest.
    duration = float((probe_json(render_file).get("format") or {}).get("duration") or 0)
    run(
        [
            "ffmpeg", "-y", "-v", "error",
            "-i", str(render_file),
            "-i", str(mix_wav),
            "-map", "0:v:0", "-map", "1:a:0",
            "-c:v", "copy",
            "-c:a", "aac", "-b:a", MASTER_AUDIO,
            "-t", f"{duration:.3f}",
            "-movflags", "+faststart",
            str(target),
        ],
        what="the master",
    )
    if not target.exists() or target.stat().st_size < 1024:
        raise RenderError(f"The master produced no usable file at {target}.")
    require_audio(target, "the master")
    return target


def make_review(render_file: Path, target: Path) -> Path:
    """The small copy: same cut, 720x1280, lean enough to send to a phone."""
    run(
        [
            "ffmpeg", "-y", "-v", "error",
            "-i", str(render_file),
            "-vf", f"scale={REVIEW_ENCODE['scale']}",
            "-c:v", "libx264",
            "-preset", REVIEW_ENCODE["preset"],
            "-crf", REVIEW_ENCODE["crf"],
            "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-b:a", REVIEW_ENCODE["audio"],
            "-movflags", "+faststart",
            str(target),
        ],
        what="the review encode",
    )
    if not target.exists() or target.stat().st_size < 1024:
        raise RenderError(f"The review copy produced no usable file at {target}.")
    require_audio(target, "the review copy")
    return target


def bitrate_mbps(path: Path) -> str:
    """The file's own average bitrate, from the file, not from the settings."""
    info = probe_json(path)
    duration = float((info.get("format") or {}).get("duration") or 0)
    size = float((info.get("format") or {}).get("size") or 0)
    if duration <= 0:
        return "unknown"
    return f"{size * 8 / duration / 1_000_000:.1f} Mbps"


def probe_json(path: Path) -> dict:
    try:
        result = subprocess.run(
            [
                "ffprobe", "-v", "error",
                "-show_entries", "format=duration,size:stream=codec_name,width,height,r_frame_rate",
                "-of", "json", str(path),
            ],
            capture_output=True,
            text=True,
        )
    except FileNotFoundError:
        return {}
    if result.returncode != 0:
        return {}
    try:
        return json.loads(result.stdout)
    except ValueError:
        return {}



def audio_streams(path: Path) -> list[dict]:
    """Every audio stream the file actually carries, read from the file."""
    info = probe_json(path)
    return [s for s in (info.get("streams") or []) if s.get("codec_name") and not s.get("width")]


def require_audio(path: Path, what: str) -> None:
    """A finished film has sound.

    The engine does not fail when the audio it is handed is missing: it writes
    the frames, prints ok, exits 0 and leaves a silent file behind. So every
    stage that is supposed to carry audio asks the file it just produced
    whether it has any, instead of trusting the exit code.
    """
    if not path.exists():
        raise RenderError(f"{what} produced no file at {path}.")
    if not audio_streams(path):
        raise RenderError(
            f"{what} at {path} has no audio stream, so it is a silent film. "
            f"This is almost always a mix that was never built: the engine "
            f"writes a silent file and exits 0 when its --audio input is "
            f"missing. Regenerate out/audio and render again."
        )


def mean_volume_db(path: Path) -> float | None:
    """The file's mean level in dBFS, or None when it cannot be measured."""
    result = subprocess.run(
        ["ffmpeg", "-hide_banner", "-nostats", "-i", str(path),
         "-af", "volumedetect", "-f", "null", "-"],
        capture_output=True, text=True,
    )
    for line in result.stderr.splitlines():
        if "mean_volume:" in line:
            try:
                return float(line.split("mean_volume:")[1].split("dB")[0].strip())
            except (IndexError, ValueError):
                return None
    return None


def render_command(
    engine_dir: Path, scene: Path, audio: Path, episode: dict, out_mp4: Path, fps: int
) -> list[str]:
    """The node command, with every path absolute.

    The engine resolves its target against the working directory, and the working
    directory has to be the engine so its imports resolve. Absolute paths keep the
    two from disagreeing: a relative episode path here means node looks for the
    scene inside the engine checkout and finds nothing.
    """
    renderer = (engine_dir / "core" / "render" / "render-video.mjs").resolve()
    return [
        "node",
        str(renderer),
        str(scene.resolve()),
        "--aspect", str(episode["aspect"]),
        "--fps", str(fps),
        "--duration", f"{float(episode['duration']):.3f}",
        "--audio", str(audio.resolve()),
        "--out", str(out_mp4.resolve()),
    ]


def render(engine_dir: Path, scene: Path, audio: Path, episode: dict, out_mp4: Path, fps: int) -> Path:
    out_mp4.parent.mkdir(parents=True, exist_ok=True)
    run(render_command(engine_dir, scene, audio, episode, out_mp4, fps), cwd=engine_dir, what="the frame render")
    if not out_mp4.exists() or out_mp4.stat().st_size < 1024:
        raise RenderError(
            f"The renderer reported success but {out_mp4} is missing or empty. "
            "Read the renderer output above; the usual cause is a scene that threw before "
            "window.READY was set."
        )
    return out_mp4


def display_path(path: Path) -> str:
    """A path relative to the repo when it is inside it, absolute when it is not."""
    try:
        return str(path.relative_to(REPO_ROOT))
    except ValueError:
        return str(path)


def probe(path: Path) -> str:
    """Ask ffprobe what the file actually is, rather than trusting the renderer."""
    try:
        result = subprocess.run(
            [
                "ffprobe", "-v", "error",
                "-show_entries", "format=duration,size:stream=codec_name,width,height,r_frame_rate",
                "-of", "json", str(path),
            ],
            capture_output=True,
            text=True,
        )
    except FileNotFoundError:
        return "ffprobe not found, so the file was not inspected."
    if result.returncode != 0:
        return f"ffprobe could not read {path}: {result.stderr.strip()[:300]}"
    try:
        data = json.loads(result.stdout)
    except ValueError:
        return "ffprobe returned something unreadable."
    streams = data.get("streams") or []
    video = next((s for s in streams if s.get("width")), {})
    audio = next((s for s in streams if s.get("codec_name") and not s.get("width")), {})
    duration = float((data.get("format") or {}).get("duration") or 0)
    size_mb = float((data.get("format") or {}).get("size") or 0) / 1024 / 1024
    return (
        f"{video.get('width')}x{video.get('height')} {video.get('codec_name')} "
        f"{video.get('r_frame_rate')} fps, audio {audio.get('codec_name') or 'none'}, "
        f"{duration:.2f}s, {size_mb:.1f} MB"
    )


# ----------------------------------------------------------------------- main


def render_episode(
    folder: Path,
    engine_dir: Path,
    fps: int,
    voice: bool,
    dry_run: bool,
    keep_audio: bool,
) -> Path | None:
    problems, warnings, stats = check_sources.check(folder)
    for warning in warnings:
        print(f"  warning: {warning}")
    if problems:
        for problem in problems:
            print(f"  FAIL: {problem}", file=sys.stderr)
        raise RenderError(
            f"{folder.name} did not pass the source check, so it was not rendered. "
            "Run python scripts/check_sources.py to see the same list on its own."
        )
    print(f"  {stats['lines']} lines, {stats['claims']} marked claims, {stats['sources']} sources")

    episode = check_sources.load_episode(folder)
    lines = check_sources.parse_script(folder / "script.md")
    shots = load_shots(folder / "shots.yaml", float(episode["duration"]))

    out_dir = folder / "out"
    out_dir.mkdir(exist_ok=True)
    scene = write_scene(build_payload(episode, lines, shots, fps), out_dir)
    slug = episode["slug"]
    render_file = out_dir / ".render" / f"{slug}.mp4"
    master = out_dir / f"{slug}-master.mp4"
    review = out_dir / f"{slug}-review.mp4"
    print(f"  {len(shots)} shots over {float(episode['duration']):.1f}s -> {display_path(scene)}")

    if dry_run:
        print("")
        print("Dry run: the scene is written and nothing was rendered. The commands would be:")
        print(f"    npm install                                (in {engine_dir})")
        if voice:
            print(f"    python {engine_dir}/core/audio/tts_align.py --text <each line> --out-wav out/audio/L01.wav ...")
            print(f"    ffmpeg ... amix                            (places the lines at their times)")
            print(f"    python {engine_dir}/core/audio/mix_master.py --duration {episode['duration']} --bgm {episode.get('bgm') or 'docu_drone'} --voice ... --out out/audio/mix.wav")
        command = render_command(
            engine_dir, scene, out_dir / "audio" / "mix.wav", episode, render_file, fps
        )
        print("    " + " ".join(command))
        print(f"    ffmpeg ... -> {display_path(master)}   (master: picture copied, audio {MASTER_AUDIO})")
        print(f"    ffmpeg ... -> {display_path(review)}   (review, {REVIEW_ENCODE['scale']}, CRF {REVIEW_ENCODE['crf']})")
        return None

    require_tools()
    started = time.time()
    engine_ready(engine_dir)

    audio_dir = out_dir / "audio"
    if voice:
        wavs = synthesize(engine_dir, lines, episode, audio_dir)
        track = build_voice_track(wavs, lines, float(episode["duration"]), audio_dir / "voice.wav")
        final_audio = mix(engine_dir, track, episode, audio_dir / "mix.wav")
    else:
        print("  --no-voice: rendering the music bed only")
        silent = silent_track(float(episode["duration"]), audio_dir / "silence.wav")
        final_audio = mix(engine_dir, silent, episode, audio_dir / "mix.wav")

    level = mean_volume_db(final_audio)
    if level is None or level < SILENT_FLOOR_DB:
        raise RenderError(
            f"The audio mix at {final_audio} is silent or unreadable "
            f"(mean {level} dB, floor {SILENT_FLOOR_DB} dB). Rendering it "
            f"would produce a silent film, so this stops here."
        )

    render(engine_dir, scene, final_audio, episode, render_file, fps)
    require_audio(render_file, "the frame render")

    print("  writing the master")
    make_master(render_file, final_audio, master)
    print("  encoding the review copy")
    make_review(render_file, review)

    if not keep_audio:
        shutil.rmtree(audio_dir, ignore_errors=True)
    shutil.rmtree(render_file.parent, ignore_errors=True)

    elapsed = time.time() - started
    print("")
    print(f"Rendered {slug} in {elapsed / 60:.1f} minutes")
    print(f"  master {display_path(master)}: {probe(master)} ({bitrate_mbps(master)})")
    print(f"  review {display_path(review)}: {probe(review)} ({bitrate_mbps(review)})")
    print("  The master is the file to publish. The review copy is for looking at.")
    return master


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Render one episode to out/<slug>-master.mp4 and out/<slug>-review.mp4.")
    parser.add_argument("episode", help="Episode folder, e.g. episodes/ep001-wow-signal")
    parser.add_argument(
        "--engine-dir",
        default=str(REPO_ROOT / ".engine"),
        help="Where the pinned explainer-video checkout lives (default: .engine in the repo root).",
    )
    parser.add_argument("--fps", type=int, default=30, help="Frame rate (default: 30).")
    parser.add_argument("--no-voice", action="store_true", help="Skip the narration, keep the music.")
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Write the scene and print the commands, but render nothing.",
    )
    parser.add_argument("--keep-audio", action="store_true", help="Keep the intermediate wavs in out/audio.")
    args = parser.parse_args(argv)

    folder = Path(args.episode.rstrip("/"))
    if not folder.is_dir():
        print(f"ERROR: {folder} is not a folder.", file=sys.stderr)
        return 1

    print(f"Rendering {folder.name}")
    try:
        render_episode(
            folder=folder,
            engine_dir=Path(args.engine_dir).expanduser().resolve(),
            fps=args.fps,
            voice=not args.no_voice,
            dry_run=args.dry_run,
            keep_audio=args.keep_audio,
        )
    except RenderError as error:
        print(f"ERROR: {error}", file=sys.stderr)
        if os.environ.get("GITHUB_ACTIONS") == "true":
            print(f"::error::{str(error).splitlines()[0]}", flush=True)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
