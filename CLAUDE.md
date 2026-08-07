# CLAUDE.md

## What this project is
A personal, local-only Reddit monitoring tool for Meet My Paws US growth research.
It finds relevant Reddit conversations, scores them, and outputs a daily Markdown
report with links, post/comment content, and city/hot-lead classification.

IT DOES NOT POST, COMMENT, REPLY, OR MESSAGE ANYONE. IT DOES NOT GENERATE AI TEXT
FOR REDDIT REPLIES. It is a read-only research and discovery tool. All actual Reddit
participation is done manually, by hand, by the operator.

## Reference project
A working, battle-tested Reddit scraper/scorer exists at ../X_Post (reddit_scraper.py,
reddit_scorer.py, reddit_db.py, notifier.py). Reuse its patterns — RSS/Atom fetching
approach, rate-limit handling via X-Ratelimit-Reset headers, SQLite dedup pattern,
scoring pipeline shape — wherever they fit. Do not import X_Post's AI comment
generation code, its X/HackerNews/Product Hunt modules, or its Telegram notifier
(this project has no Telegram output — see Output below). Treat X_Post as a pattern
library, not a dependency.

## Stack
- Python 3.11+
- SQLite for state/dedup (local file, no server)
- Reddit access via public JSON/Atom endpoints only — no PRAW, no API credentials,
  no login. Same no-auth approach as X_Post's reddit_scraper.py.
- No AI/LLM calls anywhere in this pipeline. No Gemini, no OpenAI, no Anthropic API.
- Output: Markdown file, not Telegram, not a database dashboard.

## Hard rules
- NEVER add code that posts, comments, replies, upvotes, or sends any message to
  Reddit. This tool reads and reports only.
- NEVER add an AI-drafted-reply feature, even if asked to "improve" the tool later
  without this file being updated first. If a future instruction conflicts with this,
  flag the conflict instead of silently complying.
- NEVER auto-commit to main. Always branch per feature.
- One commit per completed, working step. Run the script end-to-end before marking
  a step done — don't just claim it works.
- Never hardcode Reddit credentials — this tool needs none. If any code path seems
  to require login, stop and flag it; that's the wrong approach.
- Respect Reddit's rate limits exactly as X_Post's reddit_scraper.py does
  (dynamic backoff via response headers, not a fixed sleep).
- Keep all output and state on the local filesystem. No external services, no
  cloud database, no webhook calls out.

## Folder conventions
- /scraper — subreddit fetching (RSS/Atom + JSON endpoints)
- /scoring — keyword/relevance scoring logic, hot-lead classification
- /db — SQLite schema + dedup logic
- /reports — generated Markdown output lands here, filename pattern
  YYYY-MM-DD_HHMM.md
- /config — target subreddit list, keyword list, city definitions (see
  PROJECT_BRIEF.md for the actual lists — keep them in a config file, not
  hardcoded in logic, so they're easy to tune without touching code)
- main.py — single entry point, run twice daily via Windows Task Scheduler
  (same mechanism as X_Post's register_elvan_tasks.ps1 — adapt, don't reuse
  the Elvan-specific task names)

## Commands
- `python main.py` — full run (scrape, score, classify, write report)
- `python main.py --dry-run` — scrape and score but don't write to the dedup DB
  (for testing scoring changes without burning through "already seen" state)

## Source of truth for scope
See PROJECT_BRIEF.md for what to build — target subreddits, scoring rules, hot-lead
definition, output format. Don't duplicate that content here; reference it.
