# Studio upgrade checkpoint

Base 07095cc. Separate branch. Existing renderer, review gates and export retained.

Implemented, untested in local runtime: numeric distinction, source URL encoding, revision validation, pair evidence aggregation, 2 GiB preparation guard, daily preparation endpoint and Angular production screen, manually imported per-video analytics observations. New regression tests are included but not executed here. The daily task records survive restart, but work is resubmitted manually; no durable worker lease or unattended approvals yet. Review rows are not a completed render. Metrics are manual observations, not live API or calculated channel earnings. Publishing remains manual; no account authorization or actual upload performed. No new paid dependency.

Next: evidence entailment and full claim coverage; transactional pair creation; durable scheduler/leases and safe reserve/storage policy; evidence-backed scene selection; full visual QA; authorized platform adapters after current policy review; actual analytics and growth engine; full local tests and five-topic benchmark. Do not merge until tests pass. Run backend pytest and ruff, frontend npm test and ng build.
