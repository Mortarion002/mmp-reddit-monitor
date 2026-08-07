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

## Step 0 — Dependencies

- [ ] `requirements.txt`: `requests` only. No selenium, no AI SDKs, no psycopg,
  no python-telegram-bot — none of those apply to a read-only, file-output tool.
- [ ] Confirm `python -m venv .venv` + `pip install -r requirements.txt` works
  clean on this machine.

## Step 1 — Config

`config/settings.py`

- [ ] 1a. Subreddit lists as plain data (not logic):
  - `HOT_LEAD_SUBREDDITS = ["AskNYC", "nyc", "Austin"]`
  - `GENERAL_SUBREDDITS = ["dogs", "DogTraining", "puppy101", "newdogowner", "AustinFood"]`
  - `SENSITIVE_SUBREDDITS = ["LonelinessSupport", "socialskills", "lonely"]`
  - `LOW_SIGNAL_SUBREDDITS = ["dogpictures", "aww"]` (deprioritize only, never dropped)
- [ ] 1b. Keyword lists from PROJECT_BRIEF.md's "Scoring / keyword logic" section:
  hot-lead phrases (relocation/community-seeking) and base dog-relevance terms.
- [ ] 1c. `Settings` dataclass: `db_path`, `reports_dir`, `request_timeout_seconds`,
  `timezone`, recency window, score thresholds. Env-var overrides optional —
  this is a single-operator local tool, defaults matter more than configurability.
- [ ] 1d. Run: `python -c "from config.settings import load_settings; print(load_settings())"`
  and confirm it prints sane values with no errors.

## Step 2 — Scraper

`scraper/reddit_scraper.py`

- [ ] 2a. Port `RedditPost` dataclass and `RedditScraper` class from
  `../X_Post/reddit_scraper.py` near-verbatim — same `/r/{sub}/new/.rss` and
  `/r/{sub}/search.rss` endpoints, same `X-Ratelimit-Reset` /
  `X-Ratelimit-Remaining` pacing, same 429 retry-with-backoff loop.
- [ ] 2b. Change only `REDDIT_USER_AGENT` to a distinct string for this tool
  (Reddit expects a unique UA per application, not a shared/reused one).
- [ ] 2c. Run against one real subreddit (`dogs`) standalone and confirm it
  returns parsed `RedditPost` objects with real titles/URLs — show the actual
  output, not just "no exception raised."

## Step 3 — Scoring

`scoring/scorer.py`

- [ ] 3a. Port the stacking-score shape from `../X_Post/reddit_scorer.py`: base
  score by intent, match-strength bonus (title vs. body), multi-keyword bonus,
  recency curve, engagement bonus, subreddit bonus — all additive.
- [ ] 3b. Swap in this project's keyword groups and a subreddit-bonus map
  weighted toward `AskNYC` / `nyc` / `Austin`. Drop the Delighted-specific
  brand bonus entirely — nothing replaces it, it just doesn't apply here.
- [ ] 3c. Add classification logic on top of score: `sensitive` (subreddit in
  `SENSITIVE_SUBREDDITS`, tagged regardless of score, routed to its own bucket
  and never merged into hot-lead/general), `hot_lead` (city subreddit + intent
  match), `general` (everything else above threshold).
- [ ] 3d. Unit-check by hand: feed it 3-4 constructed `RedditPost` examples
  (a clear hot lead, a clear general match, a sensitive-subreddit post, a
  clear non-match) and confirm each lands in the right bucket with a sane score.

## Step 4 — Dedup DB

`db/db.py`

- [ ] 4a. Port the SQLite schema/pattern from `../X_Post/reddit_db.py`:
  `seen_posts` table keyed by `post_id`, plus a `run_log` table for run history.
  Drop `hot_lead_alerted` (no auto-alerting in this tool); optionally repurpose
  a similar flag as "already included in a report" so a post isn't duplicated
  across two digests.
- [ ] 4b. Run: insert a fake post_id, confirm `has_seen()` returns True on the
  second check and False for an unseen id.

## Step 5 — Report writer

`reports/report_writer.py`

- [ ] 5a. New module (no direct X_Post equivalent — that project pushes to
  Telegram/Neon, this one writes files). Format matches PROJECT_BRIEF.md's
  "Output format" section exactly: Hot Leads section, General List section,
  Sensitive Communities section (with the warning label), run stats footer.
- [ ] 5b. Include full post text (and top comment if retrievable) or an honest
  "link only" — never fabricate content that wasn't actually fetched.
- [ ] 5c. Writes to `reports/YYYY-MM-DD_HHMM.md`.
- [ ] 5d. Run with 2-3 constructed leads across all three categories and open
  the actual generated `.md` file to confirm it reads correctly.

## Step 6 — Entry point

`main.py`

- [ ] 6a. Wire the pipeline: scrape all subreddit groups → score → classify →
  filter against dedup DB → write report → mark newly-surfaced posts seen.
- [ ] 6b. `--dry-run` flag: run scrape+score+report, skip DB writes (per
  CLAUDE.md's Commands section) — for iterating on scoring without burning
  through "already seen" state.
- [ ] 6c. Minimal logger (adapted from `../X_Post/logger.py`, renamed away
  from `elvan_x_agent`) — stdout + a log file per run.
- [ ] 6d. Run `python main.py --dry-run` for real, inspect stdout/log and
  confirm no crash and a report gets written.

## Step 7 — Scheduling

- [ ] 7a. New `.ps1` modeled on `../X_Post/register_elvan_tasks.ps1`'s
  structure (python path, `New-ScheduledTaskAction/Trigger/Settings` +
  `Register-ScheduledTask`), but only two tasks: `MeetMyPaws_RedditDigest_AM`
  (09:00) and `MeetMyPaws_RedditDigest_PM` (18:00), pointing at this repo's
  `main.py`. No legacy-task cleanup block needed (nothing to clean up here).
- [ ] 7b. Do not auto-register the scheduled tasks — that's a system-level
  change outside this tool's own scope; hand the script to Aman to run once
  he's reviewed it.

## Step 8 — First real run (also the subreddit-name verification step)

- [ ] 8a. Run `python main.py` for real (not dry-run).
- [ ] 8b. Inspect the generated report's run-stats/errors section for any
  subreddit that scanned 0 posts with an error — this is where a bad name like
  a mistyped `newdogowner` would surface. Fix `config/settings.py` if so, re-run.
- [ ] 8c. Run `main.py` a second time immediately after; confirm the second
  report shows ~0 "new" posts for anything already captured (dedup working).
- [ ] 8d. Confirm no unhandled 429s in the logs — if Reddit does rate-limit
  during the run, confirm the backoff/retry path recovers rather than crashing.
