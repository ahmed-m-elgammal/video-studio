#!/usr/bin/env python3
"""The truth gate: every factual claim in the narration has to name its evidence.

An episode's script.md marks each factual claim with a footnote marker such as
[^bigear-detection]. sources.md defines that marker and gives it a URL. This
script reads both files and fails if any claim is missing its entry, if any
entry has no usable URL, or if episode.yaml cites a source that sources.md does
not define.

It cannot tell whether the writer marked every claim. Marking is the writer's
discipline; the review step is reading sources.md against script.md. What it can
do is make an unmarked claim impossible to ship quietly, because a claim with no
marker is a claim with no source, and the gate refuses a marker with no source.

    python scripts/check_sources.py episodes/ep001-wow-signal
    python scripts/check_sources.py episodes/*/          # every episode

Exit code 0 when every episode passes, 1 when any fails. It is the first thing
render and publish run, so a render or an upload cannot happen on an unsourced
script.
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

import yaml

CLAIM_MARKER = re.compile(r"\[\^([A-Za-z0-9][A-Za-z0-9_-]*)\]")
LINE_HEADING = re.compile(r"^##\s+(L\d{1,3})\s*[·:\-]\s*(\d{1,3}):(\d{2}(?:\.\d{1,3})?)\s*$")
SOURCE_HEADING = re.compile(r"^###\s+([A-Za-z0-9][A-Za-z0-9_-]*)\s*$")
URL_LINE = re.compile(r"^URL:\s*(\S+)\s*$", re.IGNORECASE)
FIELD_LINE = re.compile(r"^(Claim|Source|URL):\s*(.*)$", re.IGNORECASE)

REQUIRED_EPISODE_KEYS = (
    "number",
    "slug",
    "title",
    "description",
    "tags",
    "sources",
    "publish_at",
    "privacy",
    "style",
    "duration",
    "aspect",
)


class EpisodeError(Exception):
    """A problem with the episode files, phrased for the person who wrote them."""


# ---------------------------------------------------------------- episode.yaml


def load_episode(folder: Path) -> dict:
    """Read and sanity-check episode.yaml. Raises EpisodeError on anything wrong."""
    path = folder / "episode.yaml"
    if not path.is_file():
        raise EpisodeError(f"{folder} has no episode.yaml, so it is not an episode folder.")

    try:
        data = yaml.safe_load(path.read_text(encoding="utf-8"))
    except yaml.YAMLError as error:
        raise EpisodeError(f"{path} is not valid YAML:\n{error}") from error

    if not isinstance(data, dict):
        raise EpisodeError(f"{path} has to be a mapping of keys to values.")

    missing = [key for key in REQUIRED_EPISODE_KEYS if key not in data]
    if missing:
        raise EpisodeError(
            f"{path} is missing {', '.join(missing)}. "
            "Copy episodes/_template/episode.yaml and fill in every key."
        )

    if not isinstance(data.get("tags"), list):
        raise EpisodeError(f"{path}: tags has to be a list, one tag per line.")
    if not isinstance(data.get("sources"), list):
        raise EpisodeError(f"{path}: sources has to be a list of source names from sources.md.")

    try:
        duration = float(data["duration"])
    except (TypeError, ValueError):
        raise EpisodeError(f"{path}: duration has to be a number of seconds, got {data['duration']!r}.")
    if duration <= 0:
        raise EpisodeError(f"{path}: duration has to be greater than zero.")
    data["duration"] = duration

    if str(data.get("aspect")) not in {"9:16", "16:9"}:
        raise EpisodeError(f"{path}: aspect has to be 9:16 or 16:9, got {data.get('aspect')!r}.")
    if str(data.get("privacy")) not in {"public", "unlisted", "private"}:
        raise EpisodeError(
            f"{path}: privacy has to be public, unlisted or private, got {data.get('privacy')!r}."
        )
    if data.get("publish_at") is None:
        data["publish_at"] = ""

    # The folder name carries the number and slug, and the two must agree or the
    # rest of the tooling (which trusts the folder name) will disagree with the
    # upload (which trusts episode.yaml).
    expected_suffix = f"{int(data['number']):03d}-{data['slug']}"
    if not folder.name.endswith(expected_suffix):
        raise EpisodeError(
            f"{folder.name} does not match episode.yaml (number {data['number']}, "
            f"slug {data['slug']}). The folder should be named ep{expected_suffix}."
        )
    return data


# ------------------------------------------------------------------ script.md


class ScriptLine:
    __slots__ = ("line_id", "start", "text", "claims", "raw")

    def __init__(self, line_id: str, start: float, text: str, claims: list[str], raw: str):
        self.line_id = line_id
        self.start = start
        self.text = text
        self.claims = claims
        self.raw = raw

    def __repr__(self) -> str:  # pragma: no cover - debugging aid
        return f"<ScriptLine {self.line_id} {self.start:.2f}s>"


def parse_script(path: Path) -> list[ScriptLine]:
    """Split script.md into timed lines, with the claim markers pulled out of the words."""
    if not path.is_file():
        raise EpisodeError(f"{path} is missing. Every episode needs its narration.")

    lines: list[ScriptLine] = []
    current_id = None
    current_start = 0.0
    body: list[str] = []

    def flush() -> None:
        if current_id is None:
            return
        raw = " ".join(part.strip() for part in body if part.strip())
        claims = CLAIM_MARKER.findall(raw)
        spoken = CLAIM_MARKER.sub("", raw)
        spoken = re.sub(r"\s+", " ", spoken).strip()
        lines.append(ScriptLine(current_id, current_start, spoken, claims, raw))

    for raw_line in path.read_text(encoding="utf-8").splitlines():
        heading = LINE_HEADING.match(raw_line.strip())
        if heading:
            flush()
            current_id = heading.group(1)
            current_start = int(heading.group(2)) * 60 + float(heading.group(3))
            body = []
            continue
        if raw_line.startswith("## "):
            # A section that is not a narration line (for example a notes block).
            flush()
            current_id = None
            body = []
            continue
        if current_id is not None:
            body.append(raw_line)
    flush()

    if not lines:
        raise EpisodeError(
            f"{path} has no narration lines. A line looks like '## L01 · 00:00.6' "
            "followed by the words, one line per block."
        )
    return lines


# ----------------------------------------------------------------- sources.md


def parse_sources(path: Path) -> dict[str, dict]:
    """Read sources.md into {name: {url, claim, source}}. Raises on a missing URL."""
    if not path.is_file():
        raise EpisodeError(f"{path} is missing. Every episode needs its sources.")

    entries: dict[str, dict] = {}
    current = None
    fields: dict[str, str] = {}

    def flush() -> None:
        if current is None:
            return
        if not fields.get("url"):
            raise EpisodeError(
                f"{path}: source '{current}' has no 'URL:' line. Every claim needs a URL "
                "a reader can open."
            )
        entries[current] = dict(fields)

    in_fence = False
    for raw_line in path.read_text(encoding="utf-8").splitlines():
        if raw_line.strip().startswith("```"):
            in_fence = not in_fence
            continue
        if in_fence:
            continue
        heading = SOURCE_HEADING.match(raw_line.strip())
        if heading:
            flush()
            current = heading.group(1)
            fields = {}
            continue
        if current is None:
            continue
        if raw_line.startswith("## "):
            flush()
            current = None
            continue
        matched = FIELD_LINE.match(raw_line.strip())
        if matched:
            fields[matched.group(1).lower()] = matched.group(2).strip()
    flush()
    return entries


# ---------------------------------------------------------------------- check


def check(folder: Path) -> tuple[list[str], list[str], dict]:
    """Run every check for one episode. Returns (problems, warnings, stats)."""
    problems: list[str] = []
    warnings: list[str] = []

    try:
        episode = load_episode(folder)
        lines = parse_script(folder / "script.md")
        sources = parse_sources(folder / "sources.md")
    except EpisodeError as error:
        return [str(error)], warnings, {}

    # Timings have to march forward and stay inside the episode.
    previous = -1.0
    for line in lines:
        if line.start < 0:
            problems.append(f"{line.line_id} starts at a negative time.")
        if line.start <= previous:
            problems.append(
                f"{line.line_id} starts at {line.start:.1f}s, which is not after the line "
                f"before it ({previous:.1f}s). Lines have to be in order."
            )
        previous = line.start
    duration = float(episode["duration"])
    if lines[-1].start >= duration:
        problems.append(
            f"The last line ({lines[-1].line_id}) starts at {lines[-1].start:.1f}s, at or after "
            f"the episode duration of {duration:.1f}s."
        )

    # Duplicate line ids would make the timings ambiguous.
    seen: set[str] = set()
    for line in lines:
        if line.line_id in seen:
            problems.append(f"{line.line_id} appears more than once in script.md.")
        seen.add(line.line_id)
        if not line.text:
            problems.append(f"{line.line_id} has no words. Delete the line or write it.")

    # Every claim marker needs an entry, and every entry needs a URL.
    used: dict[str, list[str]] = {}
    for line in lines:
        for claim in line.claims:
            used.setdefault(claim, []).append(line.line_id)

    for claim, line_ids in used.items():
        if claim not in sources:
            problems.append(
                f"script.md marks a claim [{claim}] in {', '.join(line_ids)} but sources.md "
                f"has no '### {claim}' entry for it."
            )
    for name, entry in sources.items():
        url = entry.get("url", "")
        if not (url.startswith("http://") or url.startswith("https://")):
            problems.append(f"sources.md entry '{name}' has URL {url!r}, which is not a link.")
        if name not in used:
            warnings.append(
                f"sources.md defines '{name}' but no line in script.md cites it. Remove it or "
                "cite it, so the file stays the record of what was actually used."
            )

    # episode.yaml cites sources for the description; each has to exist.
    for name in episode.get("sources") or []:
        if str(name) not in sources:
            problems.append(
                f"episode.yaml lists source '{name}', which sources.md does not define."
            )

    stats = {
        "episode": folder.name,
        "lines": len(lines),
        "claims": sum(len(line.claims) for line in lines),
        "sources": len(sources),
        "duration": duration,
        "last_line_at": lines[-1].start,
    }
    return problems, warnings, stats


def report(folder: Path, quiet: bool = False) -> bool:
    """Check one episode and print the result. Returns True when it passes."""
    problems, warnings, stats = check(folder)
    if not quiet:
        print(f"checking {folder}")
    if stats:
        print(
            f"  {stats['lines']} lines, {stats['claims']} marked claims, "
            f"{stats['sources']} sources, {stats['duration']:.1f}s episode"
        )
    for warning in warnings:
        print(f"  warning: {warning}", flush=True)
    for problem in problems:
        sys.stdout.flush()
        print(f"  FAIL: {problem}", file=sys.stderr, flush=True)
    if problems:
        print(f"  {len(problems)} problem(s) in {folder.name}. Nothing was rendered or uploaded.", file=sys.stderr)
        return False
    if not quiet:
        print("  every marked claim has a source")
    return True


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Fail if any factual claim in an episode's script has no source in its sources.md.",
    )
    parser.add_argument(
        "episodes",
        nargs="+",
        help="Episode folders, e.g. episodes/ep001-wow-signal. Glob them to check them all.",
    )
    parser.add_argument("--quiet", action="store_true", help="Only print problems.")
    args = parser.parse_args(argv)

    ok = True
    for value in args.episodes:
        folder = Path(value.rstrip("/"))
        if folder.name.startswith("_"):
            # _template is the shape an episode copies, not an episode.
            continue
        if not folder.is_dir():
            print(f"FAIL: {folder} is not a folder.", file=sys.stderr)
            ok = False
            continue
        if not report(folder, quiet=args.quiet):
            ok = False
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
