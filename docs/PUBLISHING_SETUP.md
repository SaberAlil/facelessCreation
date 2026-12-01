# Publishing setup

Default: **no uploads**. Every publication is a dry run (all checks, nothing sent) or a
manual upload you record with its URL. Live publishing needs three separate things:

1. `fivew.publish_enabled: true` in your settings file (owner decision);
2. the authorization switch in the Publishing center (type the confirmation phrase);
3. a connected, eligible account (below).

The emergency stop (Studio page or `faceless queue stop`) halts publishing at once.

## YouTube (status: manual export; live adapter not implemented)

Checked 2026-12-01 against Google's documentation:
- Uploads use the YouTube Data API v3 `videos.insert` (resumable), with OAuth 2.0.
- Videos uploaded from **unverified API projects created after 28 July 2020 are locked
  private** until the project passes Google's API audit.
- Default quota: 10,000 units/day; more quota requires the audit.

To enable later: create a Google Cloud project (free), an OAuth client (Desktop), request
the API audit, and store the token outside the repository (`data/secrets/`, mode 600 —
never committed). Then implement `publishing.upload_live` (resumable upload, thumbnail
upload for long videos, captions, playlists, scheduled `publishAt`).

Shorts: YouTube decides Short vs long from the vertical file and length; custom
thumbnails for Shorts are **not** set through the same API flow — use the vertical cover
in the app if YouTube offers it.

## TikTok (status: manual export)

TikTok's Content Posting API requires a registered developer app and an **audit** before
posts can be public; unaudited apps can only post privately (to verify against TikTok's
current developer documentation before enabling anything). This local tool is not an
audited app, so:
- export the vertical master (`<job>.mp4`), `tiktok.txt` caption and vertical cover;
- upload in the TikTok app, set the AI-generated content label when the checklist says so;
- record the post URL in the Publishing center (it is then "published").

## Safety rules implemented

- One publication per platform and video file (`idempotency_key = platform:sha256`).
- A video that changed after planning fails validation.
- An upload whose outcome is unknown (crash, timeout) becomes `needs_check`; it is never
  retried until you confirm on the platform whether it is online.
- Missed slots are listed, never published automatically.
- Live mode refuses without the settings flag, the authorization switch and credentials.
