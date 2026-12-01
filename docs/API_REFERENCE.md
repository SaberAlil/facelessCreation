# API reference

Generated from the running FastAPI app (`create_app().openapi()`); interactive docs at
`http://127.0.0.1:8000/api/docs`. Every POST/PUT/DELETE needs the header `X-Faceless: 1`;
the Host must be localhost. Errors: `{"detail", "hint"}` with 404 (not found), 409 (a
gate/rule blocks it), 422 (invalid input).

| Method | Path | Summary |
|---|---|---|
| GET | `/api/analytics/export` | An Export |
| POST | `/api/analytics/import` | An Import |
| GET | `/api/analytics/snapshots` | An Snapshots |
| GET | `/api/analytics/summary` | An Summary |
| GET | `/api/calendar` | Calendar |
| POST | `/api/calendar/import` | Calendar Import |
| POST | `/api/daily/{day}` | Daily |
| GET | `/api/daily/{day}` | Daily Plan |
| GET | `/api/doctor` | Doctor |
| GET | `/api/health` | Health |
| GET | `/api/jobs` | Jobs |
| POST | `/api/jobs` | New Job |
| GET | `/api/jobs/{job_id}` | Job Detail |
| POST | `/api/jobs/{job_id}/approve-assets` | Approving the pictures confirms their licences (shown next to each one). |
| POST | `/api/jobs/{job_id}/approve-final` | Approve Final |
| POST | `/api/jobs/{job_id}/approve-script` | Approve Script |
| GET | `/api/jobs/{job_id}/assets` | Assets |
| POST | `/api/jobs/{job_id}/assets/repick` | Pick every automatic picture again (with the current sources and rules); pictures |
| POST | `/api/jobs/{job_id}/assets/replace` | Replace |
| POST | `/api/jobs/{job_id}/assets/rights` | Rights |
| GET | `/api/jobs/{job_id}/captions` | Captions |
| PUT | `/api/jobs/{job_id}/captions` | Put Captions |
| POST | `/api/jobs/{job_id}/captions/mark-reviewed` | Captions Reviewed |
| POST | `/api/jobs/{job_id}/draft` | Draft |
| GET | `/api/jobs/{job_id}/evidence` | Evidence |
| POST | `/api/jobs/{job_id}/evidence` | Evidence Run |
| POST | `/api/jobs/{job_id}/evidence/accept` | Evidence Accept |
| GET | `/api/jobs/{job_id}/export` | Export Files |
| GET | `/api/jobs/{job_id}/export/{name}` | Export File |
| GET | `/api/jobs/{job_id}/files/{name}` | File |
| GET | `/api/jobs/{job_id}/options` | Get Options |
| PUT | `/api/jobs/{job_id}/options` | Put Options |
| POST | `/api/jobs/{job_id}/publications` | Pubs Plan |
| GET | `/api/jobs/{job_id}/qa` | Qa Get |
| POST | `/api/jobs/{job_id}/qa` | Qa Run |
| GET | `/api/jobs/{job_id}/research` | Get Research |
| PUT | `/api/jobs/{job_id}/research` | Put Research |
| GET | `/api/jobs/{job_id}/review` | Review |
| POST | `/api/jobs/{job_id}/run/{stage}` | Run Stage |
| POST | `/api/jobs/{job_id}/scenes/{scene_id}/picture` | Scene Picture |
| POST | `/api/jobs/{job_id}/scenes/{scene_id}/upload` | Scene Upload |
| GET | `/api/jobs/{job_id}/script` | Get Script |
| PUT | `/api/jobs/{job_id}/script` | Put Script |
| GET | `/api/library` | Library List |
| POST | `/api/make` | Create the job if needed, then run every automatic stage until an approval. |
| GET | `/api/overview` | Overview |
| GET | `/api/publications` | Pubs |
| POST | `/api/publications/{pub_id}/record` | Pubs Record |
| POST | `/api/publications/{pub_id}/reschedule` | Pubs Reschedule |
| POST | `/api/publications/{pub_id}/resolve` | Pubs Resolve |
| POST | `/api/publications/{pub_id}/run` | Pubs Run |
| GET | `/api/queue` | Queue List |
| GET | `/api/queue/{task_id}` | Queue Task |
| POST | `/api/queue/{task_id}/cancel` | Queue Cancel |
| POST | `/api/queue/{task_id}/retry` | Queue Retry |
| POST | `/api/reports/weekly` | Report Weekly |
| POST | `/api/revenue` | Revenue Add |
| GET | `/api/schedule` | Schedule |
| GET | `/api/settings` | Get App Settings |
| PUT | `/api/settings` | Put App Settings |
| GET | `/api/storage` | Storage Info |
| POST | `/api/storage/backup` | Storage Backup |
| POST | `/api/storage/cleanup` | Storage Cleanup |
| POST | `/api/studio/control` | Control |
| GET | `/api/studio/overview` | Overview |
| GET | `/api/system` | System |
| GET | `/api/tasks` | Tasks |
| GET | `/api/tasks/{task_id}` | Task |
| GET | `/api/topics` | One month of the 5WKnow plan (default: this month, else the first). |
| GET | `/api/topics/search` | Topic Search |
| PUT | `/api/topics/{topic_id}` | Topic Revise |
| GET | `/api/topics/{topic_id}/duplicates` | Topic Duplicates |
| POST | `/api/topics/{topic_id}/make` | Create the Short + long video and write both scripts (stops at review). |
| GET | `/api/voices/{voice}/sample` | A short spoken sample of a voice (made once, then cached). |
