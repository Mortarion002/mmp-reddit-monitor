from __future__ import annotations

import xml.etree.ElementTree as ET
from dataclasses import dataclass
from typing import Any
from urllib.parse import quote_plus

from scraper.reddit_http import RedditHttpClient, RedditPost, _parse_atom_entry

REDDIT_BASE_URL = "https://www.reddit.com"
DEFAULT_POSTS_PER_SUBREDDIT = 50
DEFAULT_SEARCH_RESULTS_PER_KEYWORD = 10

__all__ = [
    "RedditPost",
    "RedditScanResult",
    "RedditScraper",
    "DEFAULT_POSTS_PER_SUBREDDIT",
    "DEFAULT_SEARCH_RESULTS_PER_KEYWORD",
]


@dataclass(slots=True)
class RedditScanResult:
    posts: list[RedditPost]
    scanned_count: int
    per_subreddit_counts: dict[str, int]
    errors: list[str]


class RedditScraper:
    def __init__(self, settings: Any, logger: Any):
        self.settings = settings
        self.logger = logger
        self._client = RedditHttpClient(settings, logger)

    def _fetch_rss(self, url: str) -> list[ET.Element]:
        return self._client.fetch_atom(url, timeout=self.settings.request_timeout_seconds)

    def scan_subreddits(
        self,
        subreddits: list[str],
        *,
        posts_per_subreddit: int = DEFAULT_POSTS_PER_SUBREDDIT,
    ) -> RedditScanResult:
        posts: list[RedditPost] = []
        scanned_count = 0
        per_subreddit_counts: dict[str, int] = {}
        errors: list[str] = []

        for subreddit in subreddits:
            try:
                subreddit_posts = self.fetch_subreddit_posts(
                    subreddit,
                    limit=posts_per_subreddit,
                )
            except Exception as exc:
                message = f"r/{subreddit}: {exc}"
                self.logger.warning("Reddit fetch failed for %s", message)
                errors.append(message)
                continue

            posts.extend(subreddit_posts)
            scanned_count += len(subreddit_posts)
            per_subreddit_counts[subreddit] = len(subreddit_posts)

        return RedditScanResult(
            posts=posts,
            scanned_count=scanned_count,
            per_subreddit_counts=per_subreddit_counts,
            errors=errors,
        )

    def fetch_subreddit_posts(
        self,
        subreddit: str,
        *,
        limit: int = DEFAULT_POSTS_PER_SUBREDDIT,
    ) -> list[RedditPost]:
        capped = max(1, min(limit, 100))
        url = f"{REDDIT_BASE_URL}/r/{subreddit}/new/.rss?limit={capped}"
        entries = self._fetch_rss(url)
        posts = [
            p
            for entry in entries
            if (p := _parse_atom_entry(entry, subreddit)) is not None
        ]
        self.logger.info("Fetched %s posts from r/%s.", len(posts), subreddit)
        return posts

    def search_keywords(
        self,
        subreddits: list[str],
        keywords: list[str],
        *,
        results_per_keyword: int = DEFAULT_SEARCH_RESULTS_PER_KEYWORD,
    ) -> RedditScanResult:
        posts: list[RedditPost] = []
        scanned_count = 0
        per_subreddit_counts: dict[str, int] = {}
        errors: list[str] = []

        for subreddit in subreddits:
            for keyword in keywords:
                try:
                    keyword_posts = self.search_subreddit_posts(
                        subreddit,
                        keyword,
                        limit=results_per_keyword,
                    )
                except Exception as exc:
                    message = f"r/{subreddit} [{keyword}]: {exc}"
                    self.logger.warning("Reddit keyword search failed for %s", message)
                    errors.append(message)
                    continue

                posts.extend(keyword_posts)
                scanned_count += len(keyword_posts)
                per_subreddit_counts[subreddit] = (
                    per_subreddit_counts.get(subreddit, 0) + len(keyword_posts)
                )

        return RedditScanResult(
            posts=posts,
            scanned_count=scanned_count,
            per_subreddit_counts=per_subreddit_counts,
            errors=errors,
        )

    def search_subreddit_posts(
        self,
        subreddit: str,
        keyword: str,
        *,
        limit: int = DEFAULT_SEARCH_RESULTS_PER_KEYWORD,
    ) -> list[RedditPost]:
        capped = max(1, min(limit, 100))
        url = (
            f"{REDDIT_BASE_URL}/r/{subreddit}/search.rss"
            f"?q={quote_plus(keyword)}&restrict_sr=on&sort=new&t=week&limit={capped}"
        )
        entries = self._fetch_rss(url)
        posts = [
            p
            for entry in entries
            if (p := _parse_atom_entry(entry, subreddit)) is not None
        ]
        self.logger.info(
            "Keyword search fetched %s posts from r/%s for '%s'.",
            len(posts),
            subreddit,
            keyword,
        )
        return posts
