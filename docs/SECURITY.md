# Security

Local, single user. The API binds to 127.0.0.1 and must not be exposed to the internet.

| Threat | Protection |
|---|---|
| Remote access / DNS rebinding | Host header must be localhost; CORS allows only the local dashboard origin |
| Cross-site requests | Every mutation needs `X-Faceless: 1` (forces a CORS preflight). **Not authentication**: multi-user or remote use would need real accounts and sessions |
| SSRF / unsafe redirects | Research fetches allow public hosts only, re-checked on every redirect; bounded size; robots.txt respected |
| Prompt injection from sources | Source text reaches the model only inside a block marked as data; model output is validated (schemas) and never executed |
| Untrusted model output | Scene types are an allowlist with strict props; all on-screen text comes verbatim from the script/question |
| Arbitrary code in tasks | Queue rows hold an allowlisted type name + validated JSON parameters, never code |
| Path traversal | Job ids are validated (`^[a-z0-9][a-z0-9-]{2,63}$`); file downloads come from fixed allowlists |
| Uploads | Size limits (calendar 20 MB, analytics 5 MB), extension allowlists, all-or-nothing validation |
| Publication URLs | Recorded URLs must be https on the platform's own host; description URLs are re-encoded and other schemes refused |
| Secrets | `.env`, `data/secrets/` and tokens are git-ignored; publishing credentials are never stored in the repository or logs |
| Live publishing | Off by default; needs settings flag + typed authorization + credentials; emergency stop |
| Backups | Created with mode 700 folders; contain the database (no secrets are stored in it) |

Open items: dependency vulnerability scanning (`pip-audit`, `npm audit`) is not automated
yet; SVG sanitisation is not needed while no user SVG is accepted (scene graphics are
generated in code). Review the repository's public visibility with the owner.
