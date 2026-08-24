from __future__ import annotations

import html as html_module
import re
import time
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any

try:
    import requests
except ImportError:  # pragma: no cover - dependency may be missing in tests
    requests = None  # type: ignore[assignment]


REDDIT_BASE_URL = "https://www.reddit.com"
REDDIT_USER_AGENT = "script:MeetMyPawsRedditMonitor:1.0 (by /u/AmanKumar)"
ATOM_NS = "http://www.w3.org/2005/Atom"
RATE_LIMIT_FALLBACK_SECONDS = 10  # wait time when no header is present


@dataclass(slots=True)
class RedditPost:
    post_id: str
    subreddit: str
    title: str
    body: str
    author: str
    post_url: str
    created_at: datetime
    upvotes: int
    comment_count: int

    @property
    def text(self) -> str:
        body = self.body.strip()
        if not body:
            return self.title.strip()
        return f"{self.title.strip()}\n\n{body}"


def _extract_body_from_atom_content(raw_html: str) -> str:
    """Pull plain text from the HTML blob inside an Atom <content> element."""
    match = re.search(r"<!-- SC_OFF -->(.*?)<!-- SC_ON -->", raw_html, re.DOTALL)
    if match:
        inner = match.group(1)
    else:
        inner = raw_html
    stripped = re.sub(r"<[^>]+>", " ", inner)
    decoded = html_module.unescape(stripped)
    return re.sub(r"\s+", " ", decoded).strip()


def _category_subreddit(entry: ET.Element) -> str | None:
    """Read the subreddit Reddit stamps on an entry's <category term=...>.

    Per-subreddit feeds already know their subreddit, but sitewide search
    results span many subreddits at once — this reads the real one back off
    the feed instead of guessing, so nothing gets mislabeled.
    """
    category_el = entry.find(f"{{{ATOM_NS}}}category")
    if category_el is None:
        return None
    term = (category_el.get("term") or "").strip()
    return term or None


def _parse_atom_entry(entry: ET.Element, subreddit: str | None) -> RedditPost | None:
    """Parse a single Atom <entry> into a RedditPost, or None if malformed.

    Pass the known subreddit for a per-subreddit feed; pass None for sitewide
    search results and the subreddit is read from the entry itself.
    """
    raw_id = (entry.findtext(f"{{{ATOM_NS}}}id") or "").strip()
    # Reddit's fullname prefixes: t3_ = link/post, t5_ = subreddit. Sitewide
    # search mixes subreddit-community matches into the same feed as posts —
    # reject anything that isn't an actual post rather than fabricate a
    # post-shaped record out of a community listing.
    if not raw_id.startswith("t3_"):
        return None
    post_id = raw_id.removeprefix("t3_")
    if not post_id:
        return None

    title = (entry.findtext(f"{{{ATOM_NS}}}title") or "").strip()
    if not title:
        return None

    link_el = entry.find(f"{{{ATOM_NS}}}link")
    post_url = (link_el.get("href", "") if link_el is not None else "").strip()
    if not post_url:
        return None

    author_el = entry.find(f"{{{ATOM_NS}}}author/{{{ATOM_NS}}}name")
    raw_author = (author_el.text or "").strip() if author_el is not None else ""
    author = raw_author.lstrip("/u").lstrip("/").strip() or "[deleted]"

    published_text = (entry.findtext(f"{{{ATOM_NS}}}published") or "").strip()
    try:
        created_at = datetime.fromisoformat(published_text)
    except (ValueError, TypeError):
        created_at = datetime.now(timezone.utc)

    content_el = entry.find(f"{{{ATOM_NS}}}content")
    body = _extract_body_from_atom_content(content_el.text or "") if content_el is not None else ""

    resolved_subreddit = subreddit or _category_subreddit(entry) or "unknown"

    # A post to a Redditor's own profile feed is category-tagged "u/username"
    # (or "u_username") instead of a real subreddit — sitewide search mixes
    # these in. That's not a community post, and treating it as one would
    # smuggle the poster's username into the "subreddit" field. Reject it.
    if resolved_subreddit.lower().startswith(("u/", "u_")):
        return None

    return RedditPost(
        post_id=post_id,
        subreddit=resolved_subreddit,
        title=title,
        body=body,
        author=author,
        post_url=post_url,
        created_at=created_at,
        upvotes=0,
        comment_count=0,
    )


class RedditHttpClient:
    """Shared rate-limited Atom-feed fetcher used by both the new-post monitor
    and the search scraper — same no-auth GET-only approach, one place for the
    rate-limit/backoff logic so it can't drift between the two."""

    def __init__(self, settings: Any, logger: Any):
        self.settings = settings
        self.logger = logger
        self.session = requests.Session() if requests is not None else None
        self._next_request_after: float = 0.0  # monotonic wall-clock time

    def _get_headers(self) -> dict[str, str]:
        return {"User-Agent": REDDIT_USER_AGENT}

    def _wait_for_rate_limit(self) -> None:
        """Block until Reddit's rate-limit window has elapsed."""
        wait = self._next_request_after - time.time()
        if wait > 0:
            self.logger.info("Reddit rate limit: waiting %.1f s before next request.", wait)
            time.sleep(wait)

    def _update_rate_limit(self, response: Any) -> None:
        """Read X-Ratelimit-Reset from a successful response and schedule the next slot."""
        reset_raw = response.headers.get("x-ratelimit-reset")
        try:
            reset_seconds = int(reset_raw) if reset_raw is not None else 0
        except (ValueError, TypeError):
            reset_seconds = 0
        remaining_raw = response.headers.get("x-ratelimit-remaining")
        try:
            remaining = float(remaining_raw) if remaining_raw is not None else 1.0
        except (ValueError, TypeError):
            remaining = 1.0
        # If no budget left, schedule the next request after the reset window.
        # Always enforce at least a 1-second gap as a safety floor.
        if remaining <= 0 and reset_seconds > 0:
            self._next_request_after = time.time() + reset_seconds + 1
        else:
            self._next_request_after = time.time() + 1

    def fetch_atom(self, url: str, *, timeout: int) -> list[ET.Element]:
        """Fetch a Reddit Atom feed URL, honouring rate-limit headers."""
        if self.session is None:
            raise RuntimeError("requests is required for Reddit scraping.")

        for attempt in range(2):
            self._wait_for_rate_limit()
            response = self.session.get(
                url,
                headers=self._get_headers(),
                timeout=timeout,
            )

            if response.status_code == 429:
                reset_raw = response.headers.get("x-ratelimit-reset")
                try:
                    wait = int(reset_raw) + 1 if reset_raw is not None else RATE_LIMIT_FALLBACK_SECONDS
                except (ValueError, TypeError):
                    wait = RATE_LIMIT_FALLBACK_SECONDS
                self.logger.warning(
                    "Reddit 429 on attempt %d — waiting %d s then retrying.", attempt + 1, wait
                )
                time.sleep(wait)
                continue

            response.raise_for_status()
            self._update_rate_limit(response)
            root = ET.fromstring(response.content)
            return root.findall(f"{{{ATOM_NS}}}entry")

        # Both attempts exhausted — raise on the last response
        response.raise_for_status()
        return []
