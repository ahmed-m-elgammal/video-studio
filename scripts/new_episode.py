#!/usr/bin/env python3
"""Scaffold the next episode folder from episodes/_template.

    python scripts/new_episode.py \
        --title "The Wow! Signal" \
        --slug wow-signal \
        --brief "On 15 August 1977 a radio telescope in Ohio heard something for 72 seconds and never again."

That creates episodes/ep001-wow-signal/ (the number is one more than the highest
episode already in episodes/) with a filled-in episode.yaml, a script skeleton
carrying the brief, and an empty shot list. Nothing is invented: the brief goes
into the description, and the title and slug go where they belong.

This is what the "New episode" workflow runs. Running it by hand does exactly
the same thing, which is deliberate: the workflow is a button on this script,
not a second implementation of it.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
EPISODES = REPO_ROOT / "episodes"
TEMPLATE = EPISODES / "_template"
EPISODE_DIR = re.compile(r"^ep(\d{3,})-[a-z0-9][a-z0-9-]*$")
SLUG = re.compile(r"^[a-z0-9][a-z0-9-]{1,48}$")


class ScaffoldError(Exception):
    """Something the person running this can fix."""


def next_number() -> int:
    """One more than the highest episode number already in episodes/."""
    highest = 0
    for path in EPISODES.iterdir() if EPISODES.is_dir() else []:
        matched = EPISODE_DIR.match(path.name)
        if matched:
            highest = max(highest, int(matched.group(1)))
    return highest + 1


def render(text: str, values: dict[str, str]) -> str:
    """Replace {{name}} tokens. Leftover tokens are a bug, not something to ship."""
    for key, value in values.items():
        text = text.replace("{{" + key + "}}", value)
    leftovers = re.findall(r"\{\{([a-z_]+)\}\}", text)
    if leftovers:
        raise ScaffoldError(
            f"the template uses {', '.join(sorted(set(leftovers)))} which this script does not fill. "
            "Fix episodes/_template or add the value here."
        )
    return text


def indent(text: str, spaces: int) -> str:
    pad = " " * spaces
    return "\n".join(pad + line if line.strip() else "" for line in text.strip().splitlines())


def build_episode(
    title: str,
    slug: str,
    brief: str,
    tags: list[str] | None = None,
    number: int | None = None,
    force: bool = False,
) -> Path:
    if not TEMPLATE.is_dir():
        raise ScaffoldError(f"episodes/_template is missing. It is the shape every episode copies.")
    if not SLUG.match(slug):
        raise ScaffoldError(
            f"slug {slug!r} has to be lowercase letters, digits and hyphens, "
            "start with a letter or digit, and be 2 to 49 characters."
        )
    if not title.strip():
        raise ScaffoldError("title is empty.")
    if not brief.strip():
        raise ScaffoldError(
            "brief is empty. The brief is the story in a sentence or two; it becomes the "
            "episode description and the first line of the script skeleton."
        )

    number = next_number() if number is None else int(number)
    folder_name = f"ep{number:03d}-{slug}"
    target = EPISODES / folder_name
    if target.exists() and not force:
        raise ScaffoldError(
            f"{target} already exists. Pick another slug, or pass --force to scaffold into it."
        )

    values = {
        "number": str(number),
        "slug": slug,
        "title": json.dumps(title.strip()),
        "description": indent(brief, 2),
        "tags": "\n".join(f"  - {tag}" for tag in (tags or [])),
        "brief": brief.strip().replace("\n", " "),
        "folder": folder_name,
    }

    if target.exists():
        shutil.rmtree(target)
    shutil.copytree(
        TEMPLATE,
        target,
        ignore=shutil.ignore_patterns("out", "__pycache__", ".DS_Store"),
    )

    # out/ is created here so a render has somewhere to land. It is git-ignored,
    # so it exists on disk and never in a commit.
    (target / "out").mkdir(exist_ok=True)

    filled = 0
    for path in target.rglob("*"):
        if not path.is_file() or path.suffix not in {".yaml", ".yml", ".md"}:
            continue
        text = path.read_text(encoding="utf-8")
        updated = render(text, values)
        if updated != text:
            path.write_text(updated, encoding="utf-8")
            filled += 1

    return target


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Scaffold the next episode folder.")
    parser.add_argument("--title", required=True, help='Episode title, e.g. "The Wow! Signal".')
    parser.add_argument("--slug", required=True, help="Folder slug, e.g. wow-signal.")
    parser.add_argument("--brief", required=True, help="The story in a sentence or two.")
    parser.add_argument(
        "--tags",
        default="",
        help="Comma-separated YouTube tags, e.g. 'wow signal,seti,radio astronomy'.",
    )
    parser.add_argument(
        "--number",
        type=int,
        default=None,
        help="Override the episode number. By default it is one more than the highest existing.",
    )
    parser.add_argument("--force", action="store_true", help="Scaffold into an existing folder.")
    args = parser.parse_args(argv)

    tags = [tag.strip() for tag in args.tags.split(",") if tag.strip()]
    try:
        target = build_episode(
            title=args.title,
            slug=args.slug,
            brief=args.brief,
            tags=tags,
            number=args.number,
            force=args.force,
        )
    except ScaffoldError as error:
        print(f"ERROR: {error}", file=sys.stderr)
        return 1

    relative = target.relative_to(REPO_ROOT)
    print(f"Created {relative}")
    # In Actions this hands the folder to the next step and to the run summary.
    output = os.environ.get("GITHUB_OUTPUT")
    if output:
        with open(output, "a", encoding="utf-8") as handle:
            handle.write(f"folder={relative.as_posix()}\n")
    print("")
    print("Next, in this order:")
    print(f"  1. {relative}/script.md      write the lines, with a time for each")
    print(f"  2. {relative}/sources.md     a URL for every factual claim, marked [^name] in the script")
    print(f"  3. {relative}/shots.yaml     one shot per stretch of narration")
    print(f"  4. python scripts/check_sources.py {relative}")
    print(f"  5. python scripts/render_episode.py {relative}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
