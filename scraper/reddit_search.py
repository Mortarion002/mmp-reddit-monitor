from __future__ import annotations

from dataclasses import dataclass
from typing import Any
from urllib.parse import quote_plus

from scraper.reddit_http import RedditHttpClient, RedditPost, _parse_atom_entry

REDDIT_BASE_URL = "https://www.reddit.com"
DEFAULT_RESULTS_PER_QUERY = 10


@dataclass(frozen=True, slots=True)
class SearchTarget:
    """One search to run: a query string, its subcategory bucket for the
    report, and where to search — a specific subreddit, or None for a
    sitewide search (see config/settings.py SEARCH_QUERIES)."""

    subcategory: str  # cafe | business | charity | community_group | event | creator | dog_run
    query: str
    subreddit: str | None


@dataclass(slots=True)
class LocalResourceResult:
    post: RedditPost
    subcategory: str
    query: str
    classification: str = "local_resource"


@dataclass(slots=True)
class SearchScanResult:
    results: list[LocalResourceResult]
    queries_run: int
    errors: list[str]


class RedditSearcher:
    """Actively searches Reddit for local resources (cafes, rescues, events,
    community groups, ...) via public search.rss endpoints — same no-auth,
    read-only approach as RedditScraper, just a different job: searching
    instead of watching new posts scroll by."""

    def __init__(self, settings: Any, logger: Any):
        self.settings = settings
        self.logger = logger
        self._client = RedditHttpClient(settings, logger)

    def run_queries(
        self,
        targets: list[SearchTarget],
        *,
        results_per_query: int = DEFAULT_RESULTS_PER_QUERY,
    ) -> SearchScanResult:
        results: list[LocalResourceResult] = []
        errors: list[str] = []
        queries_run = 0

        for target in targets:
            scope = f"r/{target.subreddit}" if target.subreddit else "sitewide"
            try:
                posts = self._search(target.query, target.subreddit, limit=results_per_query)
            except Exception as exc:
                message = f"{scope} [{target.query}]: {exc}"
                self.logger.warning("Reddit search failed for %s", message)
                errors.append(message)
                continue

            queries_run += 1
            for post in posts:
                results.append(
                    LocalResourceResult(post=post, subcategory=target.subcategory, query=target.query)
                )

        return SearchScanResult(results=results, queries_run=queries_run, errors=errors)

    def _search(self, query: str, subreddit: str | None, *, limit: int) -> list[RedditPost]:
        capped = max(1, min(limit, 100))
        if subreddit:
            url = (
                f"{REDDIT_BASE_URL}/r/{subreddit}/search.rss"
                f"?q={quote_plus(query)}&restrict_sr=on&sort=relevance&t=year&limit={capped}"
            )
        else:
            url = (
                f"{REDDIT_BASE_URL}/search.rss"
                f"?q={quote_plus(query)}&sort=relevance&t=year&limit={capped}"
            )

        entries = self._client.fetch_atom(url, timeout=self.settings.request_timeout_seconds)
        # Pass subreddit=None through for sitewide search so each entry's real
        # subreddit is read from its own <category> element, never guessed.
        posts = [
            p
            for entry in entries
            if (p := _parse_atom_entry(entry, subreddit)) is not None
        ]
        self.logger.info(
            "Search fetched %s result(s) for '%s' (%s).",
            len(posts),
            query,
            subreddit or "sitewide",
        )
        return posts
