from __future__ import annotations

import re
from datetime import datetime
from pathlib import Path

from config.settings import BROAD_SEARCH_MAX_AGE_DAYS, Settings
from scoring.scorer import RedditLead
from scraper.reddit_broad_search import ConnectionIntentResult
from scraper.reddit_search import LocalResourceResult

SENSITIVE_WARNING = (
    "SENSITIVE COMMUNITY — read carefully, reply only if you have something "
    "genuinely, personally helpful to say, never a pitch."
)

SEARCH_REPORT_DISCLAIMER = (
    "Informational surfacing only — nothing here has been contacted, posted to, "
    "or messaged. Cross-check the handbook's outreach permission rules before any "
    "mention of a business, charity, or event (some require permission first)."
)

BROAD_SEARCH_REPORT_DISCLAIMER = (
    "Post-level research only — no individual users identified, listed, or "
    "targeted. For qualitative review and handbook-compliant engagement "
    "planning only."
)

MAX_BODY_PREVIEW_CHARS = 1000

# Reddit's RSS feed fills the body of link/image-only posts (no self-text)
# with this boilerplate instead of leaving it empty. Treat it the same as
# an empty body ("link only") rather than showing it as if it were content.
_LINK_POST_BOILERPLATE = re.compile(r"^submitted by /u/\S+ \[link\] \[comments\]$")

# subcategory -> report section heading, in display order.
SEARCH_SECTION_ORDER: list[tuple[str, str]] = [
    ("cafe", "Cafés & Pet Businesses"),
    ("business", "Cafés & Pet Businesses"),
    ("charity", "Charities & Rescues"),
    ("community_group", "Community Groups"),
    ("event", "Events"),
    ("creator", "Creators"),
    ("dog_run", "Dog Runs"),
]


def write_report(
    leads: list[RedditLead],
    *,
    settings: Settings,
    generated_at: datetime,
    subreddits_scanned: int,
    new_posts_found: int,
    already_seen: int,
    error_count: int,
) -> Path:
    hot_leads = [lead for lead in leads if lead.classification == "hot_lead"]
    general_all = [lead for lead in leads if lead.classification == "general"]
    general = general_all[: settings.general_list_max_items]
    general_truncated_count = len(general_all) - len(general)
    sensitive = [lead for lead in leads if lead.classification == "sensitive"]

    lines: list[str] = [
        f"Meet My Paws Reddit Digest — {generated_at.strftime('%B %d, %Y %H:%M')}",
        "",
        "## 🔥 Hot Leads (New York / Austin)",
        "",
    ]
    lines.extend(_format_section(hot_leads))

    lines.extend(
        [
            "",
            "## 📋 General List",
            "",
        ]
    )
    lines.extend(_format_section(general))
    if general_truncated_count > 0:
        lines.append("")
        lines.append(
            f"_+ {general_truncated_count} more General List match(es) not shown "
            f"(capped at top {settings.general_list_max_items} by score)._"
        )

    lines.extend(
        [
            "",
            "## ⚠️ Sensitive Communities — Observation Only",
            "",
            f"> {SENSITIVE_WARNING}",
            "",
        ]
    )
    lines.extend(_format_section(sensitive))

    lines.extend(
        [
            "",
            "## Run stats",
            "",
            f"- Subreddits scanned: {subreddits_scanned}",
            f"- New posts found: {new_posts_found}",
            f"- Already-seen (deduped): {already_seen}",
            f"- Errors/rate-limit events: {error_count}",
        ]
    )

    settings.reports_dir.mkdir(parents=True, exist_ok=True)
    filename = generated_at.strftime("%Y-%m-%d_%H%M") + ".md"
    report_path = settings.reports_dir / filename
    report_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return report_path


def _format_section(leads: list[RedditLead]) -> list[str]:
    if not leads:
        return ["_No matches in this section for this run._"]

    lines: list[str] = []
    for lead in leads:
        lines.extend(_format_lead(lead))
        lines.append("")
    if lines and lines[-1] == "":
        lines.pop()
    return lines


def _extract_snippet(body: str) -> str | None:
    """Real fetched text, truncated for the report — or None if there isn't
    any (never fabricate content the scraper didn't actually retrieve)."""
    cleaned = body.strip()
    if _LINK_POST_BOILERPLATE.match(cleaned):
        cleaned = ""
    if not cleaned:
        return None
    preview = cleaned[:MAX_BODY_PREVIEW_CHARS]
    if len(cleaned) > MAX_BODY_PREVIEW_CHARS:
        preview += "..."
    return preview


def _format_lead(lead: RedditLead) -> list[str]:
    post = lead.post
    snippet = _extract_snippet(post.body)
    original_text_line = f"Original post text: {snippet}" if snippet else "Original post text: link only"

    return [
        f"**[{lead.score}] r/{post.subreddit} — {post.title}**",
        f"Author: u/{post.author}",
        f"Link: {post.post_url}",
        f"Posted: {post.created_at.isoformat()}",
        original_text_line,
    ]


def write_search_report(
    results: list[LocalResourceResult],
    *,
    settings: Settings,
    generated_at: datetime,
    queries_run: int,
    new_results_found: int,
    already_seen: int,
    error_count: int,
) -> Path:
    lines: list[str] = [
        f"Meet My Paws Local Resource Search — {generated_at.strftime('%B %d, %Y %H:%M')}",
        "",
        f"> {SEARCH_REPORT_DISCLAIMER}",
        "",
    ]

    seen_headings: set[str] = set()
    for subcategory, heading in SEARCH_SECTION_ORDER:
        if heading in seen_headings:
            continue
        seen_headings.add(heading)
        section_subcategories = {sc for sc, h in SEARCH_SECTION_ORDER if h == heading}
        section_results = [r for r in results if r.subcategory in section_subcategories]

        lines.extend(["", f"## {heading}", ""])
        lines.extend(_format_search_section(section_results))

    lines.extend(
        [
            "",
            "## Run stats",
            "",
            f"- Search queries run: {queries_run}",
            f"- New results found: {new_results_found}",
            f"- Already-seen (deduped): {already_seen}",
            f"- Errors/rate-limit events: {error_count}",
        ]
    )

    settings.reports_dir.mkdir(parents=True, exist_ok=True)
    filename = generated_at.strftime("%Y-%m-%d_%H%M") + "_search.md"
    report_path = settings.reports_dir / filename
    report_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return report_path


def _format_search_section(results: list[LocalResourceResult]) -> list[str]:
    if not results:
        return ["_No matches in this section for this run._"]

    lines: list[str] = []
    for result in results:
        lines.extend(_format_search_result(result))
        lines.append("")
    if lines and lines[-1] == "":
        lines.pop()
    return lines


def _format_search_result(result: LocalResourceResult) -> list[str]:
    post = result.post
    snippet = _extract_snippet(post.body)
    snippet_line = f"Snippet: {snippet}" if snippet else "Snippet: link only"

    return [
        f"**r/{post.subreddit} — {post.title}**",
        f"Matched query: {result.query}",
        f"Link: {post.post_url}",
        snippet_line,
    ]


def write_broad_search_report(
    results: list[ConnectionIntentResult],
    *,
    settings: Settings,
    generated_at: datetime,
    queries_run: int,
    new_results_found: int,
    already_seen: int,
    excluded_age_count: int,
    excluded_country_count: int,
    error_count: int,
) -> Path:
    non_sensitive = sorted(
        (r for r in results if not r.is_sensitive), key=lambda r: r.created_at, reverse=True
    )
    sensitive = sorted(
        (r for r in results if r.is_sensitive), key=lambda r: r.created_at, reverse=True
    )

    lines: list[str] = [
        f"Meet My Paws Connection-Intent Search — {generated_at.strftime('%B %d, %Y %H:%M')}",
        "",
        f"> {BROAD_SEARCH_REPORT_DISCLAIMER}",
        "",
        "## Connection-Seeking Posts",
        "",
    ]
    lines.extend(_format_broad_search_section(non_sensitive))

    lines.extend(
        [
            "",
            "## ⚠️ Sensitive Language Detected — Observation Only",
            "",
            f"> {SENSITIVE_WARNING}",
            "",
        ]
    )
    lines.extend(_format_broad_search_section(sensitive))

    lines.extend(
        [
            "",
            "## Run stats",
            "",
            f"- Search queries run: {queries_run}",
            f"- New results found: {new_results_found}",
            f"- Already-seen (deduped): {already_seen}",
            f"- Excluded (older than {BROAD_SEARCH_MAX_AGE_DAYS} days): {excluded_age_count}",
            f"- Excluded (no US/Canada match): {excluded_country_count}",
            f"- Errors/rate-limit events: {error_count}",
        ]
    )

    settings.reports_dir.mkdir(parents=True, exist_ok=True)
    filename = generated_at.strftime("%Y-%m-%d_%H%M") + "_broad_search.md"
    report_path = settings.reports_dir / filename
    report_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return report_path


def _format_broad_search_section(results: list[ConnectionIntentResult]) -> list[str]:
    if not results:
        return ["_No matches in this section for this run._"]

    lines: list[str] = []
    for result in results:
        lines.extend(_format_broad_search_result(result))
        lines.append("")
    if lines and lines[-1] == "":
        lines.pop()
    return lines


def _format_broad_search_result(result: ConnectionIntentResult) -> list[str]:
    return [
        f"**r/{result.subreddit} — {result.title}**",
        f"Link: {result.post_url}",
        f"Posted: {result.created_at.isoformat()}",
        f"Matched query: {result.matched_query}",
        f"US/Canada match method: {result.country_match_method}",
        f"Sensitive flag: {'yes' if result.is_sensitive else 'no'}",
    ]
