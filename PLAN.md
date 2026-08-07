# PLAN.md — Meet My Paws Reddit Research Tool

Build plan for the tool described in `PROJECT_BRIEF.md`, governed by the hard
rules in `CLAUDE.md`. Reference patterns come from `../X_Post`
(`reddit_scraper.py`, `reddit_scorer.py`, `reddit_db.py`) — a working,
battle-tested Reddit RSS/Atom monitor for a different project. This plan reuses
its *architecture* (RSS fetching, rate-limit handling, dedup schema, additive
scoring) and drops everything specific to that project (Telegram, AI reply
generation, Delighted keywords).

Each step below = its own branch, a real run showing real output, one commit,
then merge/push, before moving to the next step. No step is checked off on
"looks right" alone.

**Status: all steps complete, verified with real runs against live Reddit.**

## Step 0 — Dependencies ✅

- [x] `requirements.txt`: `requests` only. No selenium, no AI SDKs, no psycopg,
  no python-telegram-bot — none of those apply to a read-only, file-output tool.
  (Also added `tzdata` — Windows Python's `zoneinfo` has no OS-level tz
  database and raised `ZoneInfoNotFoundError` without it.)
- [x] Confirmed `python -m venv .venv` + `pip install -r requirements.txt` works
  clean on this machine.

## Step 1 — Config ✅

`config/settings.py`

- [x] 1a. Subreddit lists as plain data (not logic):
  - `HOT_LEAD_SUBREDDITS = ["AskNYC", "nyc", "Austin"]`
  - `GENERAL_SUBREDDITS = ["dogs", "DogTraining", "puppy101", "AustinFood"]`
    (`newdogowner` removed — see Step 8b, confirmed nonexistent)
  - `SENSITIVE_SUBREDDITS = ["LonelinessSupport", "socialskills", "lonely"]`
  - `LOW_SIGNAL_SUBREDDITS = ["dogpictures", "aww"]` (deprioritize only, never dropped)
- [x] 1b. Keyword lists from PROJECT_BRIEF.md's "Scoring / keyword logic" section:
  hot-lead phrases (relocation/community-seeking) and base dog-relevance terms.
- [x] 1c. `Settings` dataclass: `db_path`, `reports_dir`, `request_timeout_seconds`,
  `timezone` (default `America/New_York`), recency window (72h), score
  thresholds, `general_list_max_items` (added after Step 8, see below).
- [x] 1d. Ran `load_settings()` — prints sane values, no errors.

## Step 2 — Scraper ✅

`scraper/reddit_scraper.py`

- [x] 2a. Ported `RedditPost` dataclass and `RedditScraper` class from
  `../X_Post/reddit_scraper.py` near-verbatim — same `/r/{sub}/new/.rss` and
  `/r/{sub}/search.rss` endpoints, same `X-Ratelimit-Reset` /
  `X-Ratelimit-Remaining` pacing, same 429 retry-with-backoff loop.
- [x] 2b. Changed `REDDIT_USER_AGENT` to
  `script:MeetMyPawsRedditMonitor:1.0 (by /u/AmanKumar)`.
- [x] 2c. Ran against r/dogs standalone — real titles, URLs, authors, timestamps
  came back correctly.

## Step 3 — Scoring ✅

`scoring/scorer.py`

- [x] 3a. Ported the stacking-score shape from `../X_Post/reddit_scorer.py`: base
  score by intent, match-strength bonus (title vs. body), multi-keyword bonus,
  recency curve, engagement bonus, subreddit bonus — all additive.
- [x] 3b. Swapped in this project's keyword groups and a subreddit-bonus map
  weighted toward `AskNYC` / `nyc` / `Austin`. Dropped the Delighted-specific
  brand bonus entirely.
- [x] 3c. Classification logic on top of score: `sensitive` (gated on
  connection-intent phrases, not dog terms, always its own bucket), `hot_lead`
  (city subreddit + intent match, or "new dog owner" + "?" combo), `general`
  (dog-implicit subreddits, or gated subreddits with a dog-term match but no
  hot-lead intent).
- [x] 3d. Hand-checked 5 constructed cases (hot lead, general, sensitive, true
  non-match, new-dog-owner+question combo) — all classified correctly. Caught
  and fixed a keyword-argument bug in `_pick_primary()` during this check.

## Step 4 — Dedup DB ✅

`db/db.py`

- [x] 4a. Ported the SQLite schema/pattern from `../X_Post/reddit_db.py`:
  `seen_posts` table keyed by `post_id`, plus a `run_log` table. Dropped
  `hot_lead_alerted` entirely — no auto-alerting in this tool.
- [x] 4b. Verified `has_seen()` is False before marking, True after, stays
  False for a different unseen `post_id`.

## Step 5 — Report writer ✅

`reports/report_writer.py`

- [x] 5a. Format matches PROJECT_BRIEF.md's "Output format" section exactly:
  Hot Leads section, General List section, Sensitive Communities section
  (with the warning label), run stats footer.
- [x] 5b. Full post text or an honest "link only" fallback — never fabricates.
  (Also handles Reddit's link/image-post body boilerplate — see Step 8 notes.)
- [x] 5c. Writes to `reports/YYYY-MM-DD_HHMM.md`.
- [x] 5d. Verified with constructed leads across all three categories — the
  actual generated `.md` file read correctly.

## Step 6 — Entry point ✅

`main.py`

- [x] 6a. Wired the pipeline: scrape all subreddit groups → score → classify →
  filter against dedup DB → write report → mark newly-surfaced posts seen.
- [x] 6b. `--dry-run` flag skips all DB writes (`start_run`/`finish_run`/
  `mark_many_seen`) but still reads `has_seen()` for accurate stats.
- [x] 6c. Minimal logger (`logger.py`, adapted from `../X_Post/logger.py`,
  renamed away from `elvan_x_agent`) — stdout + a log file per run.
- [x] 6d. Ran `python main.py --dry-run` for real: scanned 600 posts across all
  12 configured subreddits, zero errors, report written.

## Step 7 — Scheduling ✅

- [x] 7a. `register_mmp_tasks.ps1`, modeled on
  `../X_Post/register_elvan_tasks.ps1`'s structure, two tasks:
  `MeetMyPaws_RedditDigest_AM` (09:00) and `MeetMyPaws_RedditDigest_PM`
  (18:00), pointing at this repo's own venv python and `main.py`.
- [x] 7b. Not executed — registering scheduled tasks is a system-level change
  outside this tool's own scope. Aman should review `register_mmp_tasks.ps1`
  and run it himself when ready.

## Step 8 — First real run (also the subreddit-name verification step) ✅

- [x] 8a. Ran `python main.py` for real (not dry-run).
- [x] 8b. All 12 subreddits scanned with zero errors — confirms every name in
  config is valid **except** `newdogowner`, which was checked separately by
  direct request and confirmed nonexistent (302-redirects to Reddit's
  subreddit *search* page — its standard "no such subreddit" behavior).
  Removed from config before this run; no replacement needed, `r/puppy101`
  already covers new-owner content.
- [x] 8c. Ran `main.py` a second time ~11 minutes later: `new=1,
  already_seen=124` — dedup confirmed working correctly.
- [x] 8d. The second run hit a real 429 on its first request and recovered via
  the retry/backoff path, finishing with 0 errors.

### Fixes made during Step 8 verification (not in the original plan)

- **Link/image-post body boilerplate**: Reddit's RSS fills the body of posts
  with no self-text with `"submitted by /u/{author} [link] [comments]"`
  instead of leaving it empty (hit 13/126 leads in the first real run).
  `report_writer.py` now detects this and treats it as "link only".
- **General List volume**: the first real run surfaced 126 General List leads
  in one digest (dog-relevance is implicit for r/dogs/DogTraining/puppy101,
  so most posts there qualify) — too much for a twice-daily manual read.
  Added `general_list_max_items` (default 15, matches X_Post's digest-capping
  pattern) with a "+N more" note when truncated. Hot Leads and Sensitive stay
  uncapped.
