from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any
from urllib.parse import quote_plus

from config.settings import (
    BROAD_SEARCH_MAX_AGE_DAYS,
    KNOWN_US_CANADA_SUBREDDITS,
    US_CANADA_CASE_SENSITIVE_TOKENS,
    US_CANADA_PLACE_KEYWORDS,
)
from scoring.scorer import has_sensitive_intent_language
from scraper.reddit_http import RedditHttpClient, RedditPost, _parse_atom_entry

REDDIT_BASE_URL = "https://www.reddit.com"
# Reddit's search.rss caps results at 100 per request regardless of pagination
# params available to an unauthenticated client — this searches the most
# recent 100 matches per query (sort=new) and filters to <=90 days locally
# against the post's own timestamp, per the "no fabricated recency" rule.
RESULTS_PER_QUERY = 100


@dataclass(frozen=True, slots=True)
class ConnectionIntentResult:
    """Post-level research record only — deliberately has no author/username
    field. The unit of output is the post, not the person; nothing here
    identifies, lists, or targets an individual Redditor."""

    post_id: str
    subreddit: str
    title: str
    post_url: str
    created_at: datetime
    matched_query: str
    country_match_method: str  # "subreddit" | "keyword"
    is_sensitive: bool
    classification: str = "connection_intent"


@dataclass(slots=True)
class BroadSearchScanResult:
    results: list[ConnectionIntentResult]
    queries_run: int
    errors: list[str]
    excluded_age_count: int
    excluded_country_count: int


def _match_country(post: RedditPost) -> str | None:
    """Approximate US/Canada relevance since Reddit's search has no country
    filter. Returns which method matched ("subreddit" or "keyword"), or None
    to exclude the post — never guesses."""
    subreddit_key = post.subreddit.lower()
    if subreddit_key in KNOWN_US_CANADA_SUBREDDITS:
        return "subreddit"

    haystack_raw = f"{post.title} {post.body}"
    haystack_lower = haystack_raw.lower()

    for place in US_CANADA_PLACE_KEYWORDS:
        if re.search(rf"\b{re.escape(place.lower())}\b", haystack_lower):
            return "keyword"

    for token in US_CANADA_CASE_SENSITIVE_TOKENS:
        if re.search(rf"\b{re.escape(token)}\b", haystack_raw):
            return "keyword"

    return None


class BroadSearcher:
    """Sitewide search for connection-seeking + dog-owner intent posts across
    all of Reddit — no subreddit allowlist, no result cap. Same no-auth,
    read-only approach as the other scrapers; a different job again (broad
    qualitative-research discovery, not local-resource lookup or new-post
    monitoring)."""

    def __init__(self, settings: Any, logger: Any):
        self.settings = settings
        self.logger = logger
        self._client = RedditHttpClient(settings, logger)

    def run_queries(
        self,
        queries: list[str],
        *,
        now: datetime | None = None,
    ) -> BroadSearchScanResult:
        current = now or datetime.now(timezone.utc)
        results: list[ConnectionIntentResult] = []
        errors: list[str] = []
        queries_run = 0
        excluded_age_count = 0
        excluded_country_count = 0

        for query in queries:
            try:
                posts = self._search(query)
            except Exception as exc:
                message = f"sitewide [{query}]: {exc}"
                self.logger.warning("Reddit broad search failed for %s", message)
                errors.append(message)
                continue

            queries_run += 1
            for post in posts:
                age_days = (current - post.created_at.astimezone(timezone.utc)).days
                if age_days > BROAD_SEARCH_MAX_AGE_DAYS:
                    excluded_age_count += 1
                    continue

                country_match_method = _match_country(post)
                if country_match_method is None:
                    excluded_country_count += 1
                    continue

                results.append(
                    ConnectionIntentResult(
                        post_id=post.post_id,
                        subreddit=post.subreddit,
                        title=post.title,
                        post_url=post.post_url,
                        created_at=post.created_at,
                        matched_query=query,
                        country_match_method=country_match_method,
                        is_sensitive=has_sensitive_intent_language(post),
                    )
                )

        self.logger.info(
            "Broad search excluded %d post(s) over %d days old, %d post(s) with no US/Canada match.",
            excluded_age_count,
            BROAD_SEARCH_MAX_AGE_DAYS,
            excluded_country_count,
        )

        return BroadSearchScanResult(
            results=results,
            queries_run=queries_run,
            errors=errors,
            excluded_age_count=excluded_age_count,
            excluded_country_count=excluded_country_count,
        )

    def _search(self, query: str) -> list[RedditPost]:
        url = (
            f"{REDDIT_BASE_URL}/search.rss"
            f"?q={quote_plus(query)}&sort=new&t=year&limit={RESULTS_PER_QUERY}"
        )
        entries = self._client.fetch_atom(url, timeout=self.settings.request_timeout_seconds)
        # subreddit=None: sitewide results span many subreddits, so the real
        # one is read from each entry's own <category> element.
        posts = [
            p
            for entry in entries
            if (p := _parse_atom_entry(entry, None)) is not None
        ]
        self.logger.info("Broad search fetched %s result(s) for '%s' (sitewide).", len(posts), query)
        return posts
