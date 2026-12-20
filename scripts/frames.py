#!/usr/bin/env python3
"""Render single frames out of one episode, without rendering the film.

    python scripts/frames.py episodes/ep001-wow-signal --every-shot
    python scripts/frames.py episodes/ep001-wow-signal --times 0.4,2.0,17.1 --out /tmp/f
    python scripts/frames.py episodes/ep001-wow-signal --every-shot --json

This writes the scene exactly as a render would, then asks a headless browser for
the frames at the times you name. It is the fast way to look at a film, and it is
what scripts/check_motion.py uses to prove that a film draws the same pixels
twice.

`--every-shot` takes one frame from 65% of the way through every shot: late
enough that the shot's arrivals have landed and early enough that it has not
started to leave.
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import render_episode as render  # noqa: E402
import check_sources  # noqa: E402

PROBE = HERE / "frame_probe.mjs"


def build_scene(folder: Path, fps: int = 30, template: Path | None = None) -> tuple[Path, dict]:
    """Write out/scene/index.html for an episode and return it with the payload.

    `template` renders the same episode through a different scene template, which
    is how the backwards-compatibility check compares the current renderer with
    the one that came before it.
    """
    episode = check_sources.load_episode(folder)
    lines = check_sources.parse_script(folder / "script.md")
    shots = render.load_shots(folder / "shots.yaml", float(episode["duration"]))
    payload = render.build_payload(episode, lines, shots, fps)

    if template is None:
        return render.write_scene(payload, folder / "out"), payload

    source = Path(template).read_text(encoding="utf-8")
    if render.PAYLOAD_MARKER not in source:
        raise render.RenderError(f"{template} has no {render.PAYLOAD_MARKER} marker.")
    data = json.dumps(payload, ensure_ascii=False, indent=1).replace("</", "<\\/")
    scene_dir = folder / "out" / "scene-reference"
    scene_dir.mkdir(parents=True, exist_ok=True)
    scene = scene_dir / "index.html"
    scene.write_text(source.replace(render.PAYLOAD_MARKER, data), encoding="utf-8")
    return scene, payload


def shot_times(payload: dict, at: float = 0.65) -> list[float]:
    """One time per shot, a fixed fraction of the way through it."""
    times = []
    for shot in payload["shots"]:
        span = shot["end"] - shot["start"]
        times.append(round(shot["start"] + span * at, 3))
    return times


def probe(scene: Path, times: list[float], out_dir: Path, engine_dir: Path) -> dict:
    """Ask the headless browser for the frames and return its manifest."""
    if not PROBE.is_file():
        raise render.RenderError(f"{PROBE} is missing; the frames cannot be rendered.")
    command = [
        "node", str(PROBE),
        "--scene", str(scene.resolve()),
        "--times", ",".join(f"{t:.3f}" for t in times),
        "--out", str(out_dir.resolve()),
        "--engine", str(engine_dir.resolve()),
    ]
    result = subprocess.run(command, capture_output=True, text=True)
    if result.returncode != 0:
        raise render.RenderError(
            "the frame probe failed:\n" + (result.stderr or result.stdout)[-2000:]
        )
    try:
        return json.loads(result.stdout)
    except ValueError as error:
        raise render.RenderError(
            f"the frame probe returned something unreadable: {error}\n{result.stdout[:500]}"
        ) from error


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Render single frames out of one episode.")
    parser.add_argument("episode", help="Episode folder, e.g. episodes/ep001-wow-signal")
    parser.add_argument("--times", default="", help="Comma-separated times in seconds.")
    parser.add_argument("--every-shot", action="store_true", help="One frame from 65%% of every shot.")
    parser.add_argument("--at", type=float, default=0.65, help="Where in each shot --every-shot samples.")
    parser.add_argument("--out", default="/tmp/frames", help="Where the PNGs go.")
    parser.add_argument("--fps", type=int, default=30)
    parser.add_argument("--engine-dir", default=str(render.REPO_ROOT / ".engine"))
    parser.add_argument("--template", default=None, help="Render through a different scene template.")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)

    folder = Path(args.episode.rstrip("/"))
    if not folder.is_dir():
        print(f"ERROR: {folder} is not a folder.", file=sys.stderr)
        return 1

    try:
        scene, payload = build_scene(folder, args.fps, Path(args.template) if args.template else None)
        if args.times.strip():
            times = [float(v) for v in args.times.split(",") if v.strip()]
        elif args.every_shot:
            times = shot_times(payload, args.at)
        else:
            times = shot_times(payload, args.at)
        manifest = probe(scene, times, Path(args.out), Path(args.engine_dir))
    except render.RenderError as error:
        print(f"ERROR: {error}", file=sys.stderr)
        return 1

    if args.json:
        print(json.dumps(manifest, indent=1))
    else:
        print(f"{folder.name}: {len(manifest['frames'])} frames -> {args.out}")
        for frame in manifest["frames"]:
            print(f"  {frame['t']:7.3f}s  {frame['sha256'][:16]}  {frame['file']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
