# Meet My Paws — Reddit Research Monitor

A local, read-only Reddit research tool that scans a configured list of
subreddits, scores posts for relevance to Meet My Paws' US growth research,
and writes a Markdown digest to disk. It is a **discovery tool, not an
engagement bot** — it never posts, comments, replies, upvotes, or messages
anyone on Reddit, and it never generates AI-drafted reply text. All actual
Reddit participation is done manually, by hand, by the operator.

## What it does

1. **Scrapes** a configured list of subreddits via Reddit's public Atom/RSS
   feeds — no API credentials, no login, no PRAW.
2. **Scores** every post with an additive rule-based scorer (no AI/LLM calls
   anywhere in the pipeline) — keyword matches, subreddit weighting, recency,
   and engagement all stack into a single relevance score.
3. **Classifies** each scored post into one of three buckets:
   - **Hot Lead** — a city-target subreddit post matching relocation or
     community-seeking intent.
   - **General** — everything else above the relevance threshold.
   - **Sensitive** — posts from loneliness/connection-support subreddits,
     always kept in their own clearly labeled section, never merged into the
     other two.
4. **Dedups** against a local SQLite database so the same post doesn't show
   up in two consecutive digests.
5. **Writes** a Markdown report to `reports/YYYY-MM-DD_HHMM.md` with full post
   text (or an honest "link only" if the RSS feed didn't provide any), links,
   authors, timestamps, and run stats. Nothing is fabricated — if content
   wasn't actually fetched, the report says so instead of inventing it.

## Requirements

- Python 3.11+
- Dependencies: `requests`, `tzdata` (see [requirements.txt](requirements.txt))

No Reddit account, API key, or credentials of any kind are required.

## Setup

```powershell
python -m venv .venv
.venv\Scripts\pip install -r requirements.txt
```

## Usage

```powershell
# Full run: scrape, score, classify, write report, update dedup DB
.venv\Scripts\python main.py

# Dry run: scrape, score, and write a report, but skip all dedup DB writes
# (useful for testing scoring changes without burning through "already seen" state)
.venv\Scripts\python main.py --dry-run
```

Each run scans every configured subreddit at roughly one request per 60
seconds (Reddit's unauthenticated RSS rate limit), so a full run across all
configured subreddits takes several minutes. The scraper reads Reddit's
`X-Ratelimit-Reset`/`X-Ratelimit-Remaining` response headers to pace itself
dynamically, and automatically retries with backoff on a 429.

A log file is written per day to `logs/`.

## Configuration

All tunable values live in [`config/settings.py`](config/settings.py) as
plain data — no logic changes needed to adjust scope:

| What | Where |
|---|---|
| Subreddit groups (hot-lead / general / sensitive / low-signal) | `HOT_LEAD_SUBREDDITS`, `GENERAL_SUBREDDITS`, `SENSITIVE_SUBREDDITS`, `LOW_SIGNAL_SUBREDDITS` |
| Per-subreddit score weighting | `SUBREDDIT_BONUS` |
| Relocation/community-seeking phrases | `HOT_LEAD_PHRASES` |
| Base dog-ownership relevance terms | `BASE_DOG_TERMS` |
| Recency window, score thresholds, timezone, output paths | `Settings` dataclass / `load_settings()` |
| How many General List items appear per report | `general_list_max_items` (default 15 — Hot Leads and Sensitive sections are never capped) |

## Output format

Each report has four sections, in order:

1. **🔥 Hot Leads (New York / Austin)** — sorted by score, descending.
2. **📋 General List** — sorted by score, capped at `general_list_max_items`,
   with a "+N more" note if truncated.
3. **⚠️ Sensitive Communities — Observation Only** — carries a warning label;
   read carefully, reply only if genuinely helpful, never a pitch.
4. **Run stats** — subreddits scanned, new posts found, already-seen
   (deduped) count, error/rate-limit event count.

## Project structure

```
config/            Subreddit lists, keyword lists, Settings dataclass
scraper/            Reddit Atom/RSS fetching + rate-limit handling
scoring/            Relevance scoring + hot-lead/general/sensitive classification
db/                 SQLite dedup schema (seen_posts, run_log)
reports/            Report formatting code + generated .md digests
main.py             Entry point (scrape -> score -> classify -> dedup -> report)
logger.py           Logging setup (stdout + daily log file)
register_mmp_tasks.ps1   Windows Task Scheduler registration (not auto-run)
```

## Scheduling

[`register_mmp_tasks.ps1`](register_mmp_tasks.ps1) registers two Windows
Scheduled Tasks — `MeetMyPaws_RedditDigest_AM` (09:00) and
`MeetMyPaws_RedditDigest_PM` (18:00) — both running `main.py` from this
repo's own virtual environment. It is not run automatically; review it and
run it yourself when ready:

```powershell
.\register_mmp_tasks.ps1
```

## License

MIT — see [LICENSE](LICENSE).
