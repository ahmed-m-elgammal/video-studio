#!/usr/bin/env python3
"""Publish one episode to YouTube, reading everything from the episode folder.

    python scripts/upload_youtube.py --episode episodes/ep001-wow-signal --video episodes/ep001-wow-signal/out/wow-signal-master.mp4
    python scripts/upload_youtube.py --episode episodes/ep001-wow-signal --video /tmp/wow-signal.mp4 --dry-run

There is no title flag and no description flag. The title, description, tags,
privacy and schedule come from episode.yaml, and the source list at the bottom of
the description is built from the URLs in sources.md. That is the point: the
words that go on YouTube are the words in the repo, reviewed in a pull request,
not retyped into a form at midnight.

Before it touches the network it runs the same source check the renderer runs,
so an unsourced claim cannot be published either.

Environment variables (repository secrets in Actions):
    YT_CLIENT_ID        OAuth client ID
    YT_CLIENT_SECRET    OAuth client secret
    YT_REFRESH_TOKEN    long-lived refresh token

Quota, per the YouTube Data API v3 quota calculator:
    videos.insert    its own bucket, 1 unit per call, 100 uploads per day
    thumbnails.set   50 units from the shared 10,000 units per day pool
Daily quotas reset at midnight Pacific time.
"""

from __future__ import annotations

import argparse
import http.client
import json
import mimetypes
import os
import random
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import httplib2

import check_sources

TOKEN_URI = "https://oauth2.googleapis.com/token"
SCOPES = ["https://www.googleapis.com/auth/youtube.upload"]

VALID_PRIVACY = ("public", "unlisted", "private")
MAX_TITLE = 100
MAX_DESCRIPTION = 5000
MAX_TAGS_TOTAL = 500
MAX_THUMBNAIL_BYTES = 50 * 1024 * 1024

# The resumable protocol requires a multiple of 256 KiB. 8 MiB keeps each
# request small enough to survive a flaky connection without adding much
# overhead on a 20-minute file.
CHUNK_SIZE = 8 * 1024 * 1024

MAX_RETRIES = 8
RETRIABLE_STATUS_CODES = frozenset({429, 500, 502, 503, 504})

# httplib2 retries on its own by default, which fights the retry loop below and
# makes failures take far longer than they should.
httplib2.RETRIES = 1

ADVICE = {
    "quotaExceeded": (
        "A quota bucket is used up. Uploads have their own bucket of 100 per day; "
        "every other call shares 10,000 units per day. Quotas reset at midnight "
        "Pacific time."
    ),
    "rateLimitExceeded": "Too many requests in a short window. Wait a minute and run the job again.",
    "uploadLimitExceeded": (
        "The channel itself is being rate-limited on uploads, which happens to new "
        "channels. Wait a day, or verify the channel at https://www.youtube.com/verify."
    ),
    "forbidden": (
        "The authorised account is not allowed to do this. Check that the refresh "
        "token was created by the account that owns the channel, and that the "
        "https://www.googleapis.com/auth/youtube.upload scope was granted."
    ),
    "youtubeSignupRequired": (
        "The Google account that authorised the token has no YouTube channel. Create "
        "one, then run scripts/get_refresh_token.py again."
    ),
    "authError": "Google rejected the credentials. Run scripts/get_refresh_token.py again and replace YT_REFRESH_TOKEN.",
    "invalidCredentials": "Google rejected the credentials. Run scripts/get_refresh_token.py again and replace YT_REFRESH_TOKEN.",
    "invalidCategoryId": (
        "That category ID is not valid for the channel's region. 28 is Science & "
        "Technology in most regions; check the full list in SETUP.md."
    ),
    "invalidTitle": f"The title must be 1 to {MAX_TITLE} characters and cannot contain < or >.",
    "invalidDescription": f"The description must be at most {MAX_DESCRIPTION} characters.",
    "mediaBodyRequired": "The API received no file content. Check that the video path points at a real, non-empty file.",
    "uploadTooLarge": "The file is larger than YouTube accepts (256 GiB).",
    "backendError": "A temporary fault on YouTube's side. Run the job again.",
}


class UploadError(Exception):
    """A problem worth stopping the run for, with a message meant for a human."""


def emit_error(message: str) -> None:
    """Print a failure to stderr, and as a GitHub annotation when running in Actions."""
    for line in message.splitlines():
        print(f"ERROR: {line}", file=sys.stderr)
    if os.environ.get("GITHUB_ACTIONS") == "true":
        first = message.splitlines()[0] if message.splitlines() else "upload failed"
        print(f"::error::{first}", flush=True)


def required_env(name: str) -> str:
    value = os.environ.get(name, "").strip()
    if not value:
        raise UploadError(
            f"{name} is empty. It has to come from a repository secret; see SETUP.md step 6."
        )
    return value


def authorised_service():
    """Return a YouTube client, refreshing the access token from the refresh token."""
    # Imported here so --dry-run and the validation path work without the
    # Google client libraries installed.
    from google.auth.exceptions import RefreshError, TransportError
    from google.auth.transport.requests import Request
    from google.oauth2.credentials import Credentials
    from googleapiclient.discovery import build

    client_id = required_env("YT_CLIENT_ID")
    client_secret = required_env("YT_CLIENT_SECRET")
    refresh_token = required_env("YT_REFRESH_TOKEN")

    if any(character.isspace() for character in refresh_token):
        raise UploadError(
            "YT_REFRESH_TOKEN contains whitespace, which means it was pasted with a "
            "line break. Paste it again as a single line."
        )

    credentials = Credentials(
        token=None,
        refresh_token=refresh_token,
        token_uri=TOKEN_URI,
        client_id=client_id,
        client_secret=client_secret,
        scopes=SCOPES,
    )

    try:
        credentials.refresh(Request())
    except RefreshError as error:
        raise UploadError(
            "Google refused to exchange YT_REFRESH_TOKEN for an access token.\n"
            f"Google said: {error}\n"
            "The usual cause: the OAuth app is still in the Testing publishing "
            "status, where Google expires refresh tokens after 7 days. Set the app "
            "to In production (SETUP.md step 4) and run scripts/get_refresh_token.py "
            "again.\n"
            "Other causes: the token was revoked in your Google Account permissions, "
            "the client ID or secret changed after the token was issued, or the token "
            "belongs to a different OAuth client."
        ) from error
    except TransportError as error:
        raise UploadError(
            "Could not reach Google's token endpoint to refresh the access token. "
            f"Network problem? Details: {error}"
        ) from error

    return build("youtube", "v3", credentials=credentials)


def google_error(error) -> tuple[int, str, str]:
    """Pull the HTTP status, the reason code and Google's own message out of an error."""
    status = getattr(error.resp, "status", 0)
    reason = ""
    message = ""
    body = error.content
    if isinstance(body, bytes):
        body = body.decode("utf-8", "replace")
    try:
        payload = json.loads(body)
        detail = payload.get("error", {})
        message = detail.get("message", "") or ""
        entries = detail.get("errors") or []
        if entries:
            reason = entries[0].get("reason", "") or ""
        if not reason:
            reason = detail.get("status", "") or ""
    except (ValueError, AttributeError):
        message = str(body)[:500]
    return status, reason, message


def describe(error, call: str) -> str:
    """Build the failure message: what failed, which call, what Google said."""
    status, reason, message = google_error(error)
    headline = f"{call} failed with HTTP {status}"
    if reason:
        headline += f" ({reason})"
    lines = [headline + "."]
    if message:
        lines.append(f'Google said: "{message}"')
    advice = ADVICE.get(reason)
    if advice:
        lines.append(advice)
    return "\n".join(lines)


def as_bool(raw, flag: str) -> bool:
    if isinstance(raw, bool):
        return raw
    value = str(raw or "").strip().lower()
    if value in {"true", "1", "yes", "y"}:
        return True
    if value in {"false", "0", "no", "n", ""}:
        return False
    raise UploadError(f"{flag} has to be true or false, got {raw!r}.")


def parse_publish_at(raw: str) -> str | None:
    """Validate the schedule time and return it as RFC 3339 in UTC."""
    value = (raw or "").strip()
    if not value:
        return None

    normalised = value[:-1] + "+00:00" if value[-1] in "Zz" else value
    try:
        moment = datetime.fromisoformat(normalised)
    except ValueError:
        raise UploadError(
            f"publish_at {value!r} is not an ISO 8601 timestamp. Use a form like "
            "2026-12-24T18:00:00Z or 2026-12-24T20:00:00+02:00."
        ) from None

    if moment.tzinfo is None:
        raise UploadError(
            f"publish_at {value!r} has no timezone offset, so it is ambiguous. Add Z "
            "for UTC, or an offset such as +02:00."
        )

    moment = moment.astimezone(timezone.utc)
    now = datetime.now(timezone.utc)
    if moment <= now:
        raise UploadError(
            f"publish_at {value!r} is in the past, and YouTube would publish the "
            "video immediately. Leave publish_at empty to publish now, or pick a "
            "future time."
        )
    if (moment - now).total_seconds() < 15 * 60:
        print(
            f"WARNING: publish_at is less than 15 minutes away ({moment:%Y-%m-%d %H:%M} UTC). "
            "YouTube may not accept a schedule that close to now.",
            flush=True,
        )
    return moment.strftime("%Y-%m-%dT%H:%M:%SZ")


# ------------------------------------------------------------- episode reading


def build_description(episode: dict, sources: dict[str, dict]) -> str:
    """The episode's own description, then the source list, built from sources.md."""
    body = str(episode.get("description") or "").strip()
    names = [str(name) for name in (episode.get("sources") or [])]
    if names:
        lines = ["", "Sources:"]
        for name in names:
            entry = sources.get(name)
            if entry is None:
                raise UploadError(
                    f"episode.yaml lists source '{name}' but sources.md does not define it."
                )
            label = (entry.get("source") or "").strip().rstrip(".")
            url = entry["url"].strip()
            lines.append(f"- {label}: {url}" if label else f"- {url}")
        body = body + "\n" + "\n".join(lines)
    return body


def resolve_thumbnail(episode: dict, folder: Path, override: str) -> str:
    if override:
        return override
    declared = str(episode.get("thumbnail") or "").strip()
    if not declared:
        return ""
    candidate = (folder / declared) if not os.path.isabs(declared) else Path(declared)
    return str(candidate)


def check_video(path_value: str) -> Path:
    path = Path(path_value).expanduser()
    if not path.is_file():
        raise UploadError(
            f"Video file not found: {path} (looked in {path.resolve().parent}). "
            "If an earlier job produced it, make sure it was downloaded before this step."
        )
    size = path.stat().st_size
    if size == 0:
        raise UploadError(f"Video file is empty: {path}")
    return path


def check_thumbnail(path_value: str) -> Path | None:
    value = (path_value or "").strip()
    if not value:
        return None
    path = Path(value).expanduser()
    if not path.is_file():
        raise UploadError(f"Thumbnail file not found: {path}")
    if path.suffix.lower() not in {".jpg", ".jpeg", ".png"}:
        raise UploadError(
            f"Thumbnail must be a JPEG or PNG, got {path.suffix or 'no extension'}: {path}"
        )
    size = path.stat().st_size
    if size > MAX_THUMBNAIL_BYTES:
        raise UploadError(f"Thumbnail is {size / 1024 / 1024:.1f} MB; YouTube accepts at most 50 MB.")
    if size > 2 * 1024 * 1024:
        print(
            f"WARNING: thumbnail is {size / 1024 / 1024:.1f} MB. YouTube recommends under 2 MB "
            "and 1280x720 or larger.",
            flush=True,
        )
    return path


def check_text(title: str, description: str, tags: list[str], category: str, language: str) -> None:
    if not title:
        raise UploadError("The episode title is empty. Fill in title in episode.yaml.")
    if len(title) > MAX_TITLE:
        raise UploadError(f"The title is {len(title)} characters; YouTube allows {MAX_TITLE}.")
    if "<" in title or ">" in title:
        raise UploadError("The title contains < or >, which YouTube does not allow.")

    if len(description) > MAX_DESCRIPTION:
        raise UploadError(
            f"The description is {len(description)} characters; YouTube allows {MAX_DESCRIPTION}. "
            "Shorten description in episode.yaml."
        )
    if "<" in description or ">" in description:
        raise UploadError("The description contains < or >, which YouTube does not allow.")

    total = sum(len(tag) for tag in tags)
    if total > MAX_TAGS_TOTAL:
        raise UploadError(
            f"Tags total {total} characters; YouTube allows {MAX_TAGS_TOTAL} across all tags."
        )

    if not category.strip().isdigit():
        raise UploadError(
            f"category has to be a numeric ID such as 28, got {category!r}. See SETUP.md."
        )
    if not language.strip():
        raise UploadError("language is empty. Use a two-letter code such as en.")


def build_body(
    title: str,
    description: str,
    tags: list[str],
    category: str,
    language: str,
    privacy: str,
    made_for_kids: bool,
    publish_at: str | None,
) -> dict:
    snippet = {
        "title": title.strip(),
        "description": description,
        "categoryId": category.strip(),
        # defaultLanguage is the language of the title and description;
        # defaultAudioLanguage is the language spoken in the video.
        "defaultLanguage": language.strip(),
        "defaultAudioLanguage": language.strip(),
    }
    if tags:
        snippet["tags"] = tags

    status = {
        "privacyStatus": privacy,
        # madeForKids is read-only. The declaration the channel owner sets on
        # insert is selfDeclaredMadeForKids.
        "selfDeclaredMadeForKids": made_for_kids,
    }
    if publish_at is not None:
        if privacy != "private":
            print(
                f"publish_at is set, so privacyStatus is being forced to private "
                f"(was {privacy}). YouTube only accepts a schedule on a private video.",
                flush=True,
            )
        status["privacyStatus"] = "private"
        status["publishAt"] = publish_at
    return {"snippet": snippet, "status": status}


# ------------------------------------------------------------------- the upload


def sleep_before_retry(attempt: int, reason: str) -> None:
    delay = min(2 ** attempt, 60) * (0.5 + random.random() / 2)
    print(f"  retry {attempt}/{MAX_RETRIES} after {delay:.1f}s ({reason})", flush=True)
    time.sleep(delay)


def upload_video(youtube, path: Path, body: dict) -> dict:
    """Run the resumable upload and return the created video resource."""
    from googleapiclient.errors import HttpError
    from googleapiclient.http import MediaFileUpload

    retriable_exceptions = (httplib2.HttpLib2Error, http.client.HTTPException, OSError)
    media = MediaFileUpload(
        str(path), chunksize=CHUNK_SIZE, resumable=True, mimetype="video/*"
    )
    request = youtube.videos().insert(
        part="snippet,status", body=body, media_body=media
    )

    response = None
    attempt = 0
    last_reported = -10

    while response is None:
        try:
            status, response = request.next_chunk()
        except HttpError as error:
            if error.resp.status in RETRIABLE_STATUS_CODES and attempt < MAX_RETRIES:
                attempt += 1
                sleep_before_retry(attempt, f"HTTP {error.resp.status} during upload")
                continue
            raise UploadError(describe(error, "videos.insert")) from error
        except retriable_exceptions as error:
            if attempt < MAX_RETRIES:
                attempt += 1
                sleep_before_retry(attempt, f"{type(error).__name__} during upload")
                continue
            raise UploadError(
                "videos.insert failed: the upload kept dropping after "
                f"{MAX_RETRIES} retries ({type(error).__name__}: {error})."
            ) from error

        if status is not None:
            percent = int(status.progress() * 100)
            if percent >= last_reported + 10:
                last_reported = percent
                print(f"  uploaded {percent}%", flush=True)

    if not isinstance(response, dict) or "id" not in response:
        raise UploadError(
            "videos.insert returned no video ID, which should not happen. "
            f"Response was: {str(response)[:500]}"
        )
    return response


def set_thumbnail(youtube, video_id: str, path: Path) -> None:
    from googleapiclient.errors import HttpError
    from googleapiclient.http import MediaFileUpload

    mime_type = mimetypes.guess_type(path.name)[0] or "image/jpeg"
    media = MediaFileUpload(str(path), mimetype=mime_type, resumable=False)
    try:
        youtube.thumbnails().set(videoId=video_id, media_body=media).execute()
    except HttpError as error:
        raise UploadError(describe(error, f"thumbnails.set for video {video_id}")) from error


def write_outputs(values: dict[str, str]) -> None:
    """Publish values to the calling workflow step, when running in Actions."""
    path = os.environ.get("GITHUB_OUTPUT")
    if not path:
        return
    with open(path, "a", encoding="utf-8") as handle:
        for key, value in values.items():
            handle.write(f"{key}={value}\n")


def run(argv: list[str]) -> None:
    parser = argparse.ArgumentParser(
        description="Publish one episode folder to YouTube, with its metadata from episode.yaml.",
    )
    parser.add_argument("--episode", required=True, help="Episode folder, e.g. episodes/ep001-wow-signal")
    parser.add_argument("--video", required=True, help="Path to the mp4 to upload.")
    parser.add_argument("--thumbnail", default="", help="Override the episode's thumbnail path.")
    parser.add_argument(
        "--publish-at",
        default=None,
        help="Override publish_at from episode.yaml, ISO 8601 with an offset.",
    )
    parser.add_argument(
        "--privacy",
        default=None,
        choices=VALID_PRIVACY,
        help="Override privacy from episode.yaml (use for a test upload as unlisted).",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Print the exact request body and stop before touching the network.",
    )
    args = parser.parse_args(argv)

    folder = Path(args.episode.rstrip("/"))
    if not folder.is_dir():
        raise UploadError(f"{folder} is not a folder. Pass an episode folder, e.g. episodes/ep001-wow-signal.")

    # The gate, again. Publish is the last place it can catch a claim with no source.
    problems, warnings, _ = check_sources.check(folder)
    for warning in warnings:
        print(f"WARNING: {warning}", flush=True)
    if problems:
        raise UploadError(
            f"{folder.name} did not pass the source check, so it was not uploaded:\n- "
            + "\n- ".join(problems)
        )

    episode = check_sources.load_episode(folder)
    sources = check_sources.parse_sources(folder / "sources.md")
    description = build_description(episode, sources)
    title = str(episode["title"]).strip()
    tags = [str(tag).strip() for tag in episode.get("tags") or [] if str(tag).strip()]
    category = str(episode.get("category") or "28")
    language = str(episode.get("language") or "en")
    privacy = args.privacy or str(episode["privacy"])
    made_for_kids = as_bool(episode.get("made_for_kids", False), "made_for_kids")
    publish_raw = args.publish_at if args.publish_at is not None else str(episode.get("publish_at") or "")

    check_text(title, description, tags, category, language)
    publish_at = parse_publish_at(publish_raw)
    video_path = check_video(args.video)
    thumbnail_path = check_thumbnail(resolve_thumbnail(episode, folder, args.thumbnail))
    body = build_body(title, description, tags, category, language, privacy, made_for_kids, publish_at)

    size_mb = video_path.stat().st_size / 1024 / 1024
    print(f"Episode {folder.name} -> YouTube", flush=True)
    print(f"  video:    {video_path} ({size_mb:.1f} MB)", flush=True)
    print(f"  title:    {title}", flush=True)
    print(f"  tags:     {len(tags)} ({sum(len(t) for t in tags)} characters)", flush=True)
    print(f"  category: {category}", flush=True)
    print(f"  language: {language}", flush=True)
    print(f"  privacy:  {body['status']['privacyStatus']}", flush=True)
    print(f"  kids:     {made_for_kids}", flush=True)
    if publish_at:
        print(f"  publish:  scheduled for {publish_at}", flush=True)
    print(f"  thumbnail: {thumbnail_path or 'not set'}", flush=True)

    if args.dry_run:
        print("", flush=True)
        print("Dry run: nothing was uploaded. The request body would be:", flush=True)
        print(json.dumps(body, indent=2, ensure_ascii=False), flush=True)
        return

    youtube = authorised_service()
    video = upload_video(youtube, video_path, body)

    video_id = video["id"]
    url = f"https://youtu.be/{video_id}"
    print(f"Uploaded. Video ID: {video_id}", flush=True)
    print(f"Watch URL: {url}", flush=True)

    # Publish the URL before the thumbnail step, so a thumbnail failure still
    # leaves the workflow with a usable link.
    write_outputs(
        {
            "video_id": video_id,
            "video_url": url,
            "watch_url": f"https://www.youtube.com/watch?v={video_id}",
            "privacy": body["status"]["privacyStatus"],
            "publish_at": publish_at or "",
            "episode": folder.name,
        }
    )

    thumbnail_note = "not set"
    if thumbnail_path is not None:
        print(f"Setting thumbnail from {thumbnail_path}", flush=True)
        set_thumbnail(youtube, video_id, thumbnail_path)
        thumbnail_note = f"set from {thumbnail_path.name}"
        print("Thumbnail set.", flush=True)

    print("", flush=True)
    print("Done.", flush=True)
    print(f"  Episode:   {folder.name}", flush=True)
    print(f"  Video ID:  {video_id}", flush=True)
    print(f"  Watch URL: {url}", flush=True)
    print(f"  Privacy:   {body['status']['privacyStatus']}", flush=True)
    if publish_at:
        print(f"  Scheduled: {publish_at} (private until then)", flush=True)
    print(f"  Thumbnail: {thumbnail_note}", flush=True)


def main(argv: list[str] | None = None) -> int:
    try:
        run(sys.argv[1:] if argv is None else argv)
    except UploadError as error:
        emit_error(str(error))
        return 1
    except KeyboardInterrupt:
        emit_error("Interrupted.")
        return 130
    return 0


if __name__ == "__main__":
    sys.exit(main())
