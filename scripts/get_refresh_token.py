#!/usr/bin/env python3
"""One-time local helper: get a YouTube refresh token for the publish workflow.

Run this on your own machine, never in Actions. It opens a browser, you sign in
with the Google account that owns the channel, it catches the redirect on
localhost, and it prints the refresh token to paste into the repository secrets
as YT_REFRESH_TOKEN.

Reads YT_CLIENT_ID and YT_CLIENT_SECRET from the environment, or from a .env
file in the repository root (copy .env.example to .env).
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

from google.auth.exceptions import RefreshError, TransportError
from google.auth.transport.requests import Request
from google_auth_oauthlib.flow import InstalledAppFlow

SCOPES = ["https://www.googleapis.com/auth/youtube.upload"]
TOKEN_URI = "https://oauth2.googleapis.com/token"

REPO_ROOT = Path(__file__).resolve().parent.parent


def load_env_file() -> None:
    """Load .env from the repo root or the working directory, if either exists."""
    try:
        from dotenv import load_dotenv
    except ImportError:
        print(
            "python-dotenv is not installed, so only environment variables are read. "
            "Install the requirements to use a .env file.",
            flush=True,
        )
        return

    for candidate in (Path.cwd() / ".env", REPO_ROOT / ".env"):
        if candidate.is_file():
            load_dotenv(dotenv_path=candidate, override=False)
            print(f"Read {candidate}", flush=True)
            return
    print("No .env file found, so only environment variables are read.", flush=True)


def required_env(name: str) -> str:
    value = os.environ.get(name, "").strip()
    if value:
        return value
    print(
        f"\n{name} is not set.\n"
        "Either copy .env.example to .env in the repository root and fill it in:\n"
        "    cp .env.example .env\n"
        "or export the two values for this shell:\n"
        f"    export {name}=...\n",
        file=sys.stderr,
    )
    raise SystemExit(1)


def main() -> int:
    print("YouTube refresh token helper", flush=True)
    print("", flush=True)

    load_env_file()
    client_id = required_env("YT_CLIENT_ID")
    client_secret = required_env("YT_CLIENT_SECRET")

    # Build the same shape Google gives you in the downloaded Desktop app JSON,
    # so this works whether or not you kept that file around.
    client_config = {
        "installed": {
            "client_id": client_id,
            "client_secret": client_secret,
            "auth_uri": "https://accounts.google.com/o/oauth2/auth",
            "token_uri": TOKEN_URI,
            "auth_provider_x509_cert_url": "https://www.googleapis.com/oauth2/v1/certs",
            "redirect_uris": ["http://localhost"],
        }
    }

    flow = InstalledAppFlow.from_client_config(client_config, SCOPES)

    print("A browser window will open in a moment.", flush=True)
    print("Sign in with the Google account that owns the channel.", flush=True)
    print("", flush=True)
    print(
        "If Google shows 'Google hasn't verified this app', click Advanced, then "
        "'Go to <your project> (unsafe)'. That warning is expected: the app is your "
        "own and has not gone through Google's review. It does not affect the upload.",
        flush=True,
    )
    print("", flush=True)

    try:
        credentials = flow.run_local_server(
            port=0,
            prompt="consent",
            open_browser=True,
            authorization_prompt_message="Open this URL to authorise:\n{url}",
            success_message="Authorised. Close this tab and go back to the terminal.",
        )
    except (RefreshError, TransportError) as error:
        print(f"\nThe authorisation flow failed: {error}", file=sys.stderr)
        return 1

    refresh_token = credentials.refresh_token
    if not refresh_token:
        print(
            "\nGoogle returned no refresh token. That happens when the account has "
            "already authorised this client and the consent prompt was skipped.\n"
            "Fix it: open https://myaccount.google.com/permissions, remove access for "
            "this app, then run this script again.",
            file=sys.stderr,
        )
        return 1

    # Prove the triple works before printing it, so a mistake surfaces here
    # rather than inside a CI run a week later.
    print("Checking that the token can be exchanged for an access token...", flush=True)
    try:
        credentials.refresh(Request())
    except RefreshError as error:
        print(f"\nThe refresh token was issued but Google rejected it: {error}", file=sys.stderr)
        return 1
    except TransportError as error:
        print(f"\nCould not reach Google to check the token: {error}", file=sys.stderr)
        return 1
    print("Token works.", flush=True)

    print("", flush=True)
    print("=" * 70, flush=True)
    print("Add these three as repository secrets", flush=True)
    print("(Settings > Secrets and variables > Actions > New repository secret)", flush=True)
    print("=" * 70, flush=True)
    print(f"YT_CLIENT_ID     = {client_id}", flush=True)
    print(f"YT_CLIENT_SECRET = {client_secret}", flush=True)
    print(f"YT_REFRESH_TOKEN = {refresh_token}", flush=True)
    print("=" * 70, flush=True)
    print("", flush=True)
    print("Treat this output as secret: do not paste it into a chat, an issue, or a commit.", flush=True)
    print(
        "The refresh token stops working if you revoke the app, change the client "
        "secret, or leave the OAuth app in Testing status for more than seven days.",
        flush=True,
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
