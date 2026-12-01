# Troubleshooting

| Symptom | Cause / fix |
|---|---|
| "not enough disk space for …" | The guard keeps 2 GB free. `faceless storage cleanup --apply` (temporary files only), or free space on the disk. |
| Topic stays "insufficient" | Evidence lacks two independent sites for some claims. Add a reputable source (research add-source / fetch), re-run the check, or accept after checking by hand (`faceless accept-evidence`). |
| Evidence "stale" | The script or research changed after the check. Run the check again. |
| "a WHO question must start with 'Who'" | Same validation as the import: reword the question. |
| "too similar to topic …" | A near-duplicate exists (≥ 75 % of the content words). Choose another wording/subject. |
| Task "dead" | Failed `max_attempts` times. Read its log in the Video factory, fix the cause, press Retry. |
| Task "failed" with class `gate` | A human step is needed (approval, missing input). No automatic retry. |
| Publication "needs_check" | An upload may or may not have reached the platform. Look on the platform, then "It is online" (record URL) or "It is not online". |
| Missed slots | Shown in the Publishing center; reschedule or leave them. They are never published automatically. |
| Dashboard blank / pending | Backend not running or still starting; see README (port 8000 forwarded). |
| QA "not_run" | The check could not run (e.g. no render yet, FFmpeg missing). It is never counted as passed. |
