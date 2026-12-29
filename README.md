# JobRadar

Automated job-discovery pipeline for UAE-based full-stack/backend roles. Polls job sources every 15 minutes, scores matches against your profile, and pushes instant alerts + a daily digest to Discord — so you apply in the first hour, not after 100+ applicants.

## How it works

```
Sources ──► Normalize ──► Dedup (SQLite) ──► Filter & Score ──► Discord
   │                                                     │
   │  LinkedIn guest API (UAE-only)                      ├─ score ≥ 60 → instant ping
   │  Company career boards (Greenhouse, Lever, Ashby,   └─ score 20–59 → 9 AM digest
   │    Workable, SmartRecruiters)                            score < 20 → logged only
   │  RemoteOK / Arbeitnow APIs
   ▼
GitHub Actions — every 15 min + daily digest trigger (free, 24/7)
```

**Scoring signals**: target role (full-stack/backend), tech-stack keyword match, UAE location, freshness (<24h), junior-friendliness, low applicant counts, watchlist companies.

## Sources

| Source | Method | Notes |
|---|---|---|
| LinkedIn | Guest jobs API + job-detail endpoint | UAE locations only, entry/associate level filter, full descriptions fetched for scoring |
| Company ATS boards | Public JSON APIs | Careem, Tamara (Greenhouse) · Checkout.com, Ziina (Ashby) · Salla, Foodics, Bayut/dubizzle (Workable) · Delivery Hero, Namshi, Yassir, Deskera (SmartRecruiters) |
| RemoteOK / Arbeitnow | Public JSON APIs | Remote-first boards |
| Bayt, Naukri Gulf | — | Disabled: Cloudflare/login walls; needs Playwright connector (roadmap) |

## Setup

```bash
python -m venv .venv
.venv\Scripts\pip install -r requirements.txt   # Windows
# source .venv/bin/activate                     # Linux/macOS
cp .env.example .env                            # fill in your values
```

### `.env` configuration

| Variable | Purpose |
|---|---|
| `DISCORD_WEBHOOK_URL` | Discord webhook for alerts (required) |
| `INSTANT_ALERT_SCORE` | Score threshold for instant pings (default `60`) |
| `DIGEST_HOUR` | Local hour for the daily digest (default `9`) |
| `WATCHLIST_COMPANIES` | Comma-separated company names → +15 score |
| `AVOID_COMPANIES` | Comma-separated company names → hard reject |
| `GREENHOUSE_BOARDS` | `label:board-token` pairs, comma-separated |
| `LEVER_BOARDS` | Lever company slugs |
| `ASHBY_BOARDS` | Ashby org names (e.g. `checkout.com`) |
| `WORKABLE_ACCOUNTS` | Workable subdomains (e.g. `salla`) |
| `SMARTRECRUITERS` | SmartRecruiters company slugs |
| `LINKEDIN_COOKIE` | Optional `li_at`/`JSESSIONID` cookies for authenticated session |

### Run locally

```bash
python -m jobradar.main --once      # single poll cycle
python -m jobradar.main             # continuous loop (per-source intervals)
python -m jobradar.main --digest    # send digest now
python -m jobradar.main --test      # Discord test message
python -m jobradar.main --stats     # DB statistics
python -m jobradar.main --source ats  # poll one source only
```

Data persists in `jobs.db` (SQLite, gitignored).

## Deployment — GitHub Actions

`.github/workflows/jobradar.yml` runs the pipeline in the cloud:

- `*/15 * * * *` — poll all sources, instant-alert high scorers
- `0 5 * * *` — 09:00 UAE time (UTC+4): poll + send daily digest
- `workflow_dispatch` — manual trigger from the Actions tab

`jobs.db` is persisted between runs via `actions/cache` so dedup and notification state survive ephemeral runners.

**Required secret**: `DISCORD_WEBHOOK_URL` (repo → Settings → Secrets → Actions). Optional: `LINKEDIN_COOKIE`.

All other configuration (boards, keywords, watchlist) lives directly in the workflow env block.

## Project structure

```
jobradar/
├── config.py          # queries, keyword filters, scoring weights
├── models.py          # Job dataclass, dedup key, "x days ago" parsing
├── db.py              # SQLite schema, dedup, notification state
├── scoring.py         # hard filters (geo/exclusions) + 0–100 scoring
├── notify.py          # Discord embeds, instant alerts, chunked digest
├── main.py            # scheduler loop + CLI
└── sources/
    ├── base.py        # shared HTTP session, UA rotation, polite delays
    ├── linkedin.py    # guest search API + jobPosting detail endpoint
    ├── ats.py         # Greenhouse / Lever / Ashby / Workable / SmartRecruiters
    ├── remoteapi.py   # RemoteOK + Arbeitnow
    ├── bayt.py        # (disabled) needs Playwright
    └── naukri.py      # (disabled) needs Playwright/session
```

## Roadmap

- **Phase 2** — Playwright connectors for Bayt/Naukri Gulf (Cloudflare-protected), application tracking statuses, score tuning from feedback
- **Phase 3** — tailored resume/cover-letter generation per job, application pipeline dashboard
- **Phase 4** — semi-automated Easy Apply via browser automation

## Notes

- LinkedIn guest endpoints are unofficial — request volume is deliberately low with randomized delays and query rotation. If rate-limited (429/999), the ATS sources keep working independently.
- The UAE geo filter is a hard reject: jobs must mention a UAE location.
