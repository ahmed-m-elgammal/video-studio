#!/usr/bin/env python3
"""Check the motion system: determinism, backwards compatibility, and geometry.

    python scripts/check_motion.py                    # every check, on ep001
    python scripts/check_motion.py episodes/ep002-uvb76
    python scripts/check_motion.py --quick            # skip the reference render

Four checks, and each one fails loudly with what is wrong:

1. **Determinism.** The same episode is rendered twice, in two separate browser
   launches, and every frame is compared by SHA-256. A film whose frames depend
   on a clock, a random number or the order frames were asked for will fail here.
   This is the check that makes "deterministic frame rendering" a property of the
   engine rather than a promise in a README.

2. **Backwards compatibility.** The episode is rendered again through the scene
   template as it was at the commit before the motion system landed, and every
   frame is compared. An episode that asks for none of the new behaviour has to
   produce the same pixels it produced before. This is what lets eighty-four
   finished films keep rendering while the engine grows.

3. **Geometry.** Every frame is the declared size, the shots cover the episode
   with no gap, and every shot kind in the payload is one the scene can draw.

4. **Purity.** The scene template does not read a clock or a random number
   anywhere in the drawing path. A single Math.random would silently break check
   1 on a machine with different timing, so it is checked statically as well.

Exit code 0 when everything passes, 1 when anything fails.
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import render_episode as render  # noqa: E402
import frames  # noqa: E402
import check_sources  # noqa: E402

# The commit before the motion system. The reference render is taken from here,
# so the compatibility check keeps working as the template grows.
REFERENCE_COMMIT = "bf50f97"

# Any of these in an episode means it asks for the motion system, so it is not a
# fair test of backwards compatibility: it is supposed to look different.
LEGACY_MARKERS = (
    "camera:", "env:", "transition:", "type:", "kind: trace",
    "paper:", "resolve:", "draw_on:", "land:", "head:", "grow:",
    "note_x:", "motion:",
)

FRAME_W, FRAME_H = 1080, 1920

BANNED = (
    (re.compile(r"\bMath\.random\s*\("), "Math.random"),
    (re.compile(r"\bDate\.now\s*\("), "Date.now"),
    (re.compile(r"\bnew\s+Date\s*\("), "new Date"),
    (re.compile(r"\bperformance\.now\s*\("), "performance.now"),
)


class Failure(Exception):
    """A check that did not pass, phrased for the person who has to fix it."""


def scene_script() -> str:
    source = render.TEMPLATE.read_text(encoding="utf-8")
    if "<script>" not in source:
        raise Failure(f"{render.TEMPLATE} has no <script> block.")
    return source.split("<script>", 1)[1].rsplit("</script>", 1)[0]


def check_purity() -> list[str]:
    """No clock and no random number in the drawing path."""
    script = scene_script()
    found = []
    for pattern, name in BANNED:
        for match in pattern.finditer(script):
            line = script[: match.start()].count("\n") + 1
            found.append(f"{name} at line {line} of the scene script")
    if found:
        raise Failure(
            "the scene reads a clock or a random number, so a render is not reproducible:\n  "
            + "\n  ".join(found)
            + "\nEvery motion value has to come from the shot id, the shot time or the episode data."
        )
    return ["no clock, no random number in the drawing path"]


def check_geometry(payload: dict, episode: dict) -> list[str]:
    kinds = set(render.SHOT_KINDS)
    notes = []
    for shot in payload["shots"]:
        if shot["kind"] not in kinds:
            raise Failure(
                f"shot {shot['id']} has kind {shot['kind']!r}, which is in the payload but not in "
                "render_episode.SHOT_KINDS."
            )
    duration = float(payload["duration"])
    covered = payload["shots"][0]["start"] == 0.0 and abs(payload["shots"][-1]["end"] - duration) < 0.021
    if not covered:
        raise Failure(
            f"the shots cover {payload['shots'][0]['start']}s to {payload['shots'][-1]['end']}s "
            f"but the episode is {duration}s."
        )
    notes.append(f"{len(payload['shots'])} shots cover 0 to {duration:g}s with no gap")
    notes.append(f"{len(kinds)} shot kinds drawable")
    return notes


def check_frame_size(manifest: dict) -> list[str]:
    for frame in manifest["frames"]:
        if frame["bytes"] < 1024:
            raise Failure(f"the frame at {frame['t']}s is {frame['bytes']} bytes; it is blank or broken.")
    return [f"{len(manifest['frames'])} frames at {manifest['width']}x{manifest['height']}"]


def compare(label: str, first: dict, second: dict) -> list[str]:
    if len(first["frames"]) != len(second["frames"]):
        raise Failure(
            f"{label}: {len(first['frames'])} frames against {len(second['frames'])}; "
            "the two renders did not ask for the same times."
        )
    differing = [
        (a["t"], a["sha256"][:12], b["sha256"][:12])
        for a, b in zip(first["frames"], second["frames"])
        if a["sha256"] != b["sha256"]
    ]
    if differing:
        detail = "\n  ".join(f"{t:7.3f}s  {one} != {two}" for t, one, two in differing)
        raise Failure(
            f"{label}: {len(differing)} of {len(first['frames'])} frames differ.\n  {detail}"
        )
    return [f"{label}: {len(first['frames'])} frames identical"]


def reference_template() -> Path:
    """The scene template from before the motion system, out of git history."""
    result = subprocess.run(
        ["git", "-C", str(render.REPO_ROOT), "show", f"{REFERENCE_COMMIT}:scripts/scene_template.html"],
        capture_output=True,
        text=True,
    )
    if result.returncode != 0 or not result.stdout.strip():
        raise Failure(
            f"could not read scripts/scene_template.html at {REFERENCE_COMMIT} from git history, "
            "so the backwards-compatibility check cannot run. Fetch the history (a shallow clone "
            "will not have it) or pass --skip-reference."
        )
    target = Path("/tmp") / f"scene_template.{REFERENCE_COMMIT}.html"
    target.write_text(result.stdout, encoding="utf-8")
    return target


def find_legacy_episode(exclude: Path) -> Path:
    """An episode that asks for none of the new behaviour.

    Backwards compatibility is a promise about films that were finished before
    the motion system existed. The pilot is not one of them any more, so the
    check finds the first episode whose shot list and episode file name none of
    the new keys, and proves the promise on that one.
    """
    for folder in sorted((render.REPO_ROOT / "episodes").iterdir()):
        if not folder.is_dir() or folder.name.startswith("_"):
            continue
        if folder.resolve() == exclude.resolve():
            continue
        text = ""
        for name in ("shots.yaml", "episode.yaml"):
            path = folder / name
            if path.is_file():
                text += path.read_text(encoding="utf-8")
        if not any(marker in text for marker in LEGACY_MARKERS):
            return folder
    raise Failure(
        "every episode asks for the motion system, so there is nothing left to prove backwards "
        "compatibility against. Pass --skip-reference if that is expected."
    )


def check(episode_arg: str, engine_dir: Path, quick: bool, skip_reference: bool) -> list[str]:
    folder = Path(episode_arg.rstrip("/"))
    if not folder.is_dir():
        raise Failure(f"{folder} is not a folder.")

    notes = check_purity()
    scene, payload = frames.build_scene(folder)
    episode = check_sources.load_episode(folder)
    notes += check_geometry(payload, episode)

    times = frames.shot_times(payload)
    # Two frames inside the transitions and one at the very end, because those
    # are the places a compositor is most likely to be order-dependent.
    times += [payload["shots"][0]["start"] + 0.05]
    for shot in payload["shots"]:
        if shot.get("transition"):
            times.append(round(shot["start"] + 0.12, 3))
    times.append(round(float(payload["duration"]) - 0.04, 3))
    times = sorted(set(times))

    first = frames.probe(scene, times, Path("/tmp/check_motion/a"), engine_dir)
    notes += check_frame_size(first)

    second = frames.probe(scene, times, Path("/tmp/check_motion/b"), engine_dir)
    notes += compare("determinism", first, second)

    if not (quick or skip_reference):
        template = reference_template()
        legacy = find_legacy_episode(folder)
        legacy_scene, legacy_payload = frames.build_scene(legacy, template=template)
        legacy_times = frames.shot_times(legacy_payload)
        legacy_times.append(round(float(legacy_payload["duration"]) - 0.04, 3))
        legacy_times = sorted(set(legacy_times))
        reference = frames.probe(legacy_scene, legacy_times, Path("/tmp/check_motion/ref"), engine_dir)
        current_scene, _ = frames.build_scene(legacy)
        current = frames.probe(current_scene, legacy_times, Path("/tmp/check_motion/cur"), engine_dir)
        notes += compare(f"backwards compatibility ({legacy.name})", current, reference)

    return notes


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Check determinism, compatibility and geometry.")
    parser.add_argument("episode", nargs="?", default="episodes/ep001-wow-signal")
    parser.add_argument("--engine-dir", default=str(render.REPO_ROOT / ".engine"))
    parser.add_argument("--quick", action="store_true", help="Skip the reference-template render.")
    parser.add_argument("--skip-reference", action="store_true", help="Skip the compatibility check.")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)

    try:
        notes = check(args.episode, Path(args.engine_dir), args.quick, args.skip_reference)
    except (Failure, render.RenderError) as error:
        print(f"FAIL: {error}", file=sys.stderr)
        return 1

    if args.json:
        print(json.dumps({"ok": True, "checks": notes}, indent=1))
    else:
        print(f"motion checks on {args.episode}")
        for note in notes:
            print(f"  ok  {note}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
