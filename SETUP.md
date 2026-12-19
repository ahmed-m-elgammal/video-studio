# Setup

One-time work: a Google Cloud project, an OAuth client, a refresh token, and three repository secrets. After this, publishing an episode is a workflow run and the run ends with the watch URL in its summary.

Steps 1 to 6 are the one-time setup. Step 7 is the first test upload. Step 8 is what you do every time after that.

The render path needs nothing from Google. It needs Node 22, `npm`, `ffmpeg` and Chrome or Chromium; the render workflow installs all of that itself, and locally you install them once.

| Path | What it is |
| --- | --- |
| `.github/workflows/publish.yml` | The manual workflow: inputs, secret check, upload, run summary. |
| `scripts/upload_youtube.py` | Does the upload: reads `episode.yaml`, refreshes the token, resumable upload, metadata, thumbnail, prints the URL. |
| `scripts/get_refresh_token.py` | One-time local script that gets you the refresh token. Never runs in Actions. |
| `requirements.txt` | Python dependencies, for publishing and rendering. |
| `.env.example` | Template for the two client values the local script needs. |
| `.gitignore` | Keeps `.env`, the downloaded client JSON, renders and the engine checkout out of git. |

---

## 1. Create the Google Cloud project and enable the API

1. Go to <https://console.cloud.google.com/projectcreate>.
2. Name it something you will recognise, for example `dead-air-upload`. Create it.
3. Check the project selector at the top of the page shows the new project.
4. Go to **APIs & Services > Library**, search for **YouTube Data API v3**, open it,
   and click **Enable**.

You do not need an API key for this. Uploads use OAuth, not a key.

## 2. Set up the OAuth consent screen

Google has been renaming this area. Depending on when your project was created it
is either **APIs & Services > OAuth consent screen**, or **Google Auth Platform**
with **Branding**, **Audience** and **Clients** pages. The fields are the same.

1. Fill in the app name (for example `dead air upload`), your user support email,
   and your developer contact email. Save.
2. **Audience / User type: External.** If the only choice is Internal, the project
   belongs to a Google Workspace organisation; switch to a personal Google account
   or a project outside the org.
3. **Scopes**: add exactly one, `https://www.googleapis.com/auth/youtube.upload`.
   It is the only permission the upload needs. Save.
4. **Test users**: add the Google address that owns the channel. Save.

If the console insists on a homepage or privacy policy link at this stage, put your
repo URL there. Nothing checks those links unless you apply for app verification,
which this setup does not need.

## 3. Create the OAuth client

1. **APIs & Services > Credentials > Create credentials > OAuth client ID**.
2. Application type: **Desktop app**. Give it a name. Create.
3. Copy the **client ID** and **client secret** from the dialog, or click **Download
   JSON** and keep the file somewhere outside the repo.

The downloaded file is named `client_secret_....json` and is git-ignored, but keep it
out of the repo anyway.

## 4. **Publish the app. This is the step that decides whether this keeps working.**

1. Open **OAuth consent screen > Audience** (or **Google Auth Platform > Audience**).
2. Under **Publishing status** it says **Testing**. Click **Publish app** and confirm.
3. The status now reads **In production**. That is the whole step.

**Why it matters: while the app is in Testing, Google expires refresh tokens after
seven days. The upload works, then fails about a week later with `invalid_grant`,
and nothing about the workflow changed. Publishing to production is what makes the
refresh token long-lived. If you skip this, you will be back here in seven days
re-running step 5 and wondering what broke.**

Two things you will see once the app is published:

- **A warning screen on the consent screen**, "Google hasn't verified this app", with
  an **Advanced** link and then **Go to <your project> (unsafe)**. This is expected:
  Google has not reviewed your app because you have not asked it to. For an app only
  you authorise, that is fine and has no effect on the upload. The script prints this
  reminder when it opens the browser.
- Google caps unverified apps at 100 new users. You have one user. Irrelevant here.

*Alternative, if you would rather not see that warning:* when you first create the
project, Google offers **Personal mode** for a project used by a single account.
Personal mode apps skip the warning screen, skip verification, and their refresh
tokens do not expire after seven days. It is a one-time choice at project creation
and cannot be switched later, and only the Google account that created the app can
authorise it. If you already made the project as External, just publish it as above.

## 5. Get the refresh token, once, on your own machine

In the repo root:

```bash
python3 -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env
```

Open `.env` and paste the client ID and client secret from step 3. Then:

```bash
python scripts/get_refresh_token.py
```

1. A browser opens. Sign in with the Google account that owns the channel. If the
   channel sits on a Brand Account, pick the Brand Account.
2. You will see the unverified-app warning. **Advanced > Go to ... (unsafe)**, then
   allow the `youtube.upload` permission.
3. The terminal prints the three values, after checking that the token actually works.
   Copy the `YT_REFRESH_TOKEN` line.

That output is a secret. Do not paste it into a chat, an issue, or a commit. If you
lose the token, run the script again; nothing breaks.

## 6. Put the three values in GitHub secrets

1. Repo **Settings > Secrets and variables > Actions > New repository secret**.
2. Add all three, spelled exactly:

   | Name | Value |
   | --- | --- |
   | `YT_CLIENT_ID` | the client ID from step 3 |
   | `YT_CLIENT_SECRET` | the client secret from step 3 |
   | `YT_REFRESH_TOKEN` | the refresh token from step 5 |

3. Paste each value as a single line, with no leading or trailing spaces. A pasted
   newline is the most common reason the token is rejected.

The workflow checks all three exist before it does anything else, and it never prints
them.

## 7. First run

1. Render something first: **Actions > Render episode**, episode `episodes/ep001-wow-signal`. It ends with two artifacts on the run: `episode-master`, which is the file to publish, and `episode-review`, a small copy to look at first.
2. **Actions > Publish episode**. Set the episode folder, leave `video_path` and `render_run_id` empty so it takes the newest successful render, and set `privacy` to `unlisted` for a first test. Leave `dry_run` on for the very first pass if you want to read the request body before it goes anywhere.
3. Open the run. The last step writes a summary with the watch URL. If anything failed, the log names the API call and quotes Google's own error message.

Delete the test video in YouTube Studio afterwards, or keep it unlisted.

## 8. Every upload after that

Write the episode, run **Render episode**, then **Publish episode** with the episode folder. The only inputs you normally touch are the episode folder and, for a first upload, `privacy`.

Two details worth knowing:

- `publish_at` in `episode.yaml` takes an offset, for example `2026-12-24T20:00:00+02:00`. With it set, the video is uploaded as `private` with that publish time and the run log says so. A time in the past is refused rather than quietly published immediately, and a time without an offset is refused, because guessing the offset could publish hours off.
- Custom thumbnails need a phone-verified channel (below). Set `thumbnail:` in `episode.yaml`, relative to the episode folder.

---

## The two things that will actually bite you

**1. The seven-day token.** If the app stays in **Testing** publishing status, Google
expires the refresh token seven days after it is issued. The symptom is a run that
worked last week failing with `invalid_grant` and a message about the token. Fix:
publish the app (step 4), then run `scripts/get_refresh_token.py` again and replace
the `YT_REFRESH_TOKEN` secret. The upload script prints this diagnosis when it sees
that error, so you do not have to remember it.

**2. Custom thumbnails need a phone-verified channel.** `thumbnails.set` returns
`403 forbidden` on a channel that has not verified a phone number. Verify at
<https://www.youtube.com/verify>. The same verification is what allows videos longer
than 15 minutes, so if you are uploading 20-minute cuts, do this before the first
real upload, not after.

## Quota: the part that changed

Uploads no longer come out of the shared 10,000-units-per-day pool. Per the current
quota calculator:

- `videos.insert` has its own bucket: **100 uploads per day**, 1 unit each, 100 per
  minute.
- `thumbnails.set` costs **50 units** from the shared 10,000-units-per-day pool.
- Everything resets at **midnight Pacific time**.

So the ceiling is 100 uploads a day, and thumbnails are effectively free at this
scale. Check <https://developers.google.com/youtube/v3/determine_quota_cost> if you
ever need the current numbers. Guides that quote a per-upload unit cost are describing
an older model.

## Getting the file onto the runner

The publish workflow has two routes, and neither commits a render:

1. **From a render run.** Leave `video_path` empty. The workflow downloads the `episode-master` artifact from the newest successful *Render episode* run, or from the run id you pass in `render_run_id`. This is the normal route, and it is always the master, never the review copy.
2. **From the checkout.** Set `video_path` to a file in the repo. Useful for a one-off re-upload of something small, but GitHub blocks any single file over 100 MiB and warns above 50 MiB, so a real render does not belong in git.

## Troubleshooting

| What you see | Cause | Fix |
| --- | --- | --- |
| `Google refused to exchange YT_REFRESH_TOKEN` with `invalid_grant` | App still in Testing (7-day expiry), or the token was revoked, or the client secret changed | Publish the app (step 4), re-run step 5, replace the secret |
| `YT_REFRESH_TOKEN contains whitespace` | The value was pasted with a line break | Paste it again as one line |
| `thumbnails.set failed with HTTP 403 (forbidden)` | Channel is not phone-verified | <https://www.youtube.com/verify> |
| `videos.insert failed with HTTP 403 (quotaExceeded)` | 100 uploads used today, or 100 in one minute | Wait for midnight Pacific, or slow down |
| `videos.insert failed with HTTP 403 (uploadLimitExceeded)` | New channels are rate-limited on uploads | Wait a day, or verify the channel |
| `videos.insert failed with HTTP 400 (invalidCategoryId)` | Category ID not valid in the channel's region | Use 28, or check the category list |
| `videos.insert failed with HTTP 401 (youtubeSignupRequired)` | The authorised Google account has no YouTube channel | Create one, re-run step 5 |
| `Video file not found` | Wrong path, file ignored by git, or artifact not downloaded | Check `video_path`, or leave it empty to use the artifact |
| `Missing repository secret(s)` | Secret name typo or missing | Step 6, names must match exactly |
| Video uploads but stays private | `publish_at` is in the future, or `privacy` is `private` | Expected; it goes public at the scheduled time |
| Workflow is not in the Actions list | The workflow file is not on the default branch | Merge it, then the Run workflow button appears |
| `did not pass the source check` | A claim in `script.md` has no entry in `sources.md` | Run `python scripts/check_sources.py` for the list |

## Where to change the defaults

- **Episode metadata**: `episode.yaml` in the episode folder.
- **The look of every frame**: `scripts/scene_template.html`.
- **The shots in one film**: `shots.yaml` in the episode folder.
- **Retry behaviour, chunk size, metadata rules**: the constants at the top of `scripts/upload_youtube.py`.
- **The engine commit**: `ENGINE_PIN` in `scripts/render_episode.py`.
- **Python version**: the `python-version` in each workflow. The scripts need 3.10 or newer.

## What was checked when this was built

- The upload script keeps the logic that was already verified against the real Google client libraries: argument validation, timestamp parsing, the request body it builds, the outputs it writes, the resumable retry loop, and the token-refresh failure path. What changed is where the metadata comes from: an episode folder instead of loose flags.
- The API requests still build to the documented endpoints:
  `POST https://youtube.googleapis.com/upload/youtube/v3/videos?part=snippet,status&uploadType=resumable`
  and `POST .../upload/youtube/v3/thumbnails/set?videoId=...&uploadType=media`.
- The API field names were checked against the current YouTube Data API v3 reference: `snippet.title`, `snippet.description`, `snippet.tags`, `snippet.categoryId`, `snippet.defaultLanguage`, `snippet.defaultAudioLanguage`, `status.privacyStatus`, `status.publishAt`, and `status.selfDeclaredMadeForKids`. Note that `status.madeForKids` is read-only in the API; the field you set on upload is `selfDeclaredMadeForKids`, which is what the script sends.
- The OAuth steps (steps 1 to 6) cannot be done for you and were not attempted: they need your Google account. The claims about them come from Google's own docs: the seven-day refresh token expiry for apps in Testing, the unverified-app screen, and the phone verification requirement for custom thumbnails.
