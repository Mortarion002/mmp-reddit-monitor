# PROJECT_BRIEF.md — Meet My Paws Reddit Research Tool

## Purpose
Aman is the US Growth & Strategy Intern at Meet My Paws (free dog-owner community
app, US expansion focus). This tool finds Reddit conversations where a real person
is expressing a need Meet My Paws solves — loneliness, new to a city, wanting a
dog-walking buddy, wanting to meet other dog owners — so Aman can manually read
and, where genuine, personally reply from his own Reddit account.

This is a discovery tool, not an engagement bot. No text is ever posted back to
Reddit by this software.

## Background context
- Meet My Paws targets US growth starting with 1-2 cities: **New York** (primary,
  per founder Martine Davis) and **Austin** (secondary — strong transplant/Gen Z
  dog-owner density, matches the growth plan's existing Austin-specific content
  examples).
- Three target user segments (from the existing growth plan): young urban renters
  (Gen Z/Millennial), remote/hybrid workers, recent transplants/expats.
- The brand's core differentiator is loneliness-and-connection, not
  dog-walking-logistics — Aman should be pointed at emotionally resonant threads,
  not just any dog-ownership post.
- Reddit strategy phase: OBSERVE-AND-PARTICIPATE, not promote. This tool's job
  ends at "here's the thread." Aman decides whether/how to reply, using his personal
  account first, switching to a Meet My Paws-affiliated account only once that
  account has real history (weeks out, not yet).

## Target subreddits

### City-specific (primary targets — New York, Austin)
- r/AskNYC
- r/nyc
- r/Austin
- r/AustinFood — only if genuinely relevant to a dog/community thread, low priority

### General dog communities (secondary — cross-city, cross-topic)
- r/dogs (2.9M members — largest general hub)
- r/DogTraining (trust-building, long-game, not hot-lead source)
- r/puppy101 (covers new-owner content — see note below)

### Sensitive — include for observation, exclude from Aman's action list unless
he explicitly opts in per-post
- r/LonelinessSupport
- r/socialskills
- r/lonely
These subreddits should still be SCRAPED AND SCORED (they contain exactly the
loneliness-and-connection signal the founder's own story is built on), but
their output section in the report must carry a visible warning label:
"SENSITIVE COMMUNITY — read carefully, reply only if you have something
genuinely, personally helpful to say, never a pitch." Do not merge these into
the general hot-lead list — keep them in their own clearly labeled report
section so Aman can't mistake one for a routine city-lead.

### Explicitly excluded
None fully excluded by default — Aman will self-filter at reply time. Flag
r/dogpictures and r/aww as LOW SIGNAL (pure entertainment, unlikely to contain
genuine leads) — deprioritize but don't remove.

## Two-tier classification: Hot Leads vs. General List

**Hot Lead** — post is in r/AskNYC, r/nyc, r/Austin (city-specific target
subreddits) AND matches relocation/community-seeking intent (see keyword list
below). These are the two priority cities Martine named; hot leads get their
own top section in the report, sorted by score descending.

**General List** — everything else that scores above the relevance threshold:
matches from r/dogs, r/DogTraining, r/puppy101, r/newdogowner, or city-subreddit
posts that don't hit hot-lead keyword criteria but are still dog-community-relevant.
Second section of the report, no priority ordering required beyond score.

**Sensitive/Observation** — matches from the sensitive subreddit list, own
section, own warning label, as described above.

## Scoring / keyword logic

Base relevance: post/comment must mention dogs/dog ownership in some form
(subreddit context often makes this implicit for r/dogs etc. — required explicitly
for city subs like r/AskNYC where dog content is a minority of traffic).

Hot-lead bonus keywords/phrases (case-insensitive, apply within city subreddits):
- "just moved to" / "new to the city" / "relocating to" / "moved here"
- "looking for people to walk with" / "dog walking buddy" / "walking buddy"
- "anyone want to meet up" / "meet other dog owners" / "make dog friends"
- "lonely" / "don't know anyone here" / "hard to make friends"
- "new dog owner" combined with a question mark

Stack bonuses the way X_Post's reddit_scorer.py does (additive, not
mutually exclusive) — reuse that scoring architecture directly, just swap
the keyword set and drop the Delighted-specific bonus entirely.

No AI-based scoring, sentiment analysis via LLM, or comment generation.
Keyword + subreddit + simple heuristic scoring only, exactly matching
X_Post's existing rule-based approach (not its AI response-suggestion module).

## Output format

One Markdown file per run, saved to /reports/YYYY-MM-DD_HHMM.md. Structure:
Meet My Paws Reddit Digest — [date] [run time]
🔥 Hot Leads (New York / Austin)
[score] r/[subreddit] — [post title]
Author: u/[author]
Link: [full reddit URL]
Posted: [timestamp]
Original post text: [full text if available, else "link only"]
Top relevant comment (if applicable): [text + link to comment]
📋 General List

[same format, no emoji]

⚠️ Sensitive Communities — Observation Only

[same format, with the warning label repeated once at section top]

Run stats
Subreddits scanned: X
New posts found: X
Already-seen (deduped): X
Errors/rate-limit events: X

Include full post text and top comment text where the scraper can retrieve it
(Reddit's RSS/JSON endpoints typically include this); if not retrievable,
include the link only — never fabricate or summarize content that wasn't
actually fetched.

## Explicitly NOT in scope for this build
- No Telegram integration
- No AI comment drafting or suggestion text of any kind
- No auto-posting, auto-replying, or auto-messaging
- No Neon/Postgres or any cloud database — SQLite only, local file
- No X, HackerNews, or Product Hunt scanning — Reddit only
- No Quora scanning (no viable API/RSS access exists; scraping their HTML
  would violate their terms of service and wasn't judged worth building)

## Scheduling
Runs twice daily via Windows Task Scheduler, same general approach as
X_Post's register_elvan_tasks.ps1, but as a new .ps1 script under this repo
with its own task names (e.g., MeetMyPaws_RedditDigest_AM,
MeetMyPaws_RedditDigest_PM). Suggested default times: 09:00 and 18:00 — Aman
can adjust.

## Verification note (resolved)
r/newdogowner does not exist — confirmed by direct request during build:
`/r/newdogowner/new/.rss` 302-redirects to Reddit's subreddit *search* page
(`/subreddits/search.rss?q=newdogowner`), which is Reddit's standard behavior
for a name with no matching subreddit. A search for "new dog owner" surfaced
no closer match (top hits: r/dogs, r/BanPitBulls, r/ResponsibleDogOwner — none
a good fit). Removed from config; r/puppy101 already covers new-owner content
and remains in the General dog communities list above.
