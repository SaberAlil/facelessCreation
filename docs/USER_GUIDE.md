# 5WKnow Studio — user guide

## A normal day (approval mode)

1. **Studio** page → "Prepare today": the five questions are queued. Each gets research,
   a Short script, a long script and an evidence check, then waits for you.
2. **Waiting for you** lists scripts to review. Open a video, read the script, look at the
   **Quality** page (evidence per claim with the source passages), approve.
3. The narration, visuals, captions and render run by themselves. Approve the final video.
4. The export appears in the video's Publish step: title, description, captions, upload
   checklist and thumbnails. Upload manually, then record the URL in **Publishing**.

## Pages

- **Studio**: today's topics, counts, queue, reserve, disk, machine, controls (mode,
  scheduler, pause, emergency stop).
- **Calendar / Topics**: the plan; search, reword a question (with a reason), duplicates.
- **Videos**: each video's steps. **Quality**: evidence + QA manifest for one video.
- **Factory**: the persistent queue (retry, cancel, logs).
- **Publishing**: scheduled publications, dry runs, manual URLs, missed slots, live
  authorization (off by default).
- **Insights**: analytics import (CSV/JSON), revenue (actual vs forecast), weekly report.
- **System**: disk, forecast, cleanup, backups.

## Analytics file format

CSV or JSON rows with: `platform` (youtube|tiktok), `remote_id` (the platform's video id),
`observed_at` (ISO time **with** time zone), `period` (lifetime|day|range; day/range also
need `period_start`/`period_end` as YYYY-MM-DD). Optional metrics: `views, engaged_views,
impressions, ctr_percent, avg_view_duration_s, avg_percent_viewed, completion_rate_percent,
stayed_to_watch_percent, watch_time_hours, likes, comments, shares, saves,
subscribers_gained, followers_gained, returning_viewers, revenue, rpm` (+ `currency` when
revenue/rpm are given). Empty = unavailable. One invalid row rejects the file.

## Duration rules (measured on the final file)

Shorts: longer than 60 s and shorter than 90 s (target 80 s). Long videos: 360–600 s.
