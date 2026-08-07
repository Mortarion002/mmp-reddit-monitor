from __future__ import annotations

from datetime import datetime
from pathlib import Path

from config.settings import Settings
from scoring.scorer import RedditLead

SENSITIVE_WARNING = (
    "SENSITIVE COMMUNITY — read carefully, reply only if you have something "
    "genuinely, personally helpful to say, never a pitch."
)

MAX_BODY_PREVIEW_CHARS = 1000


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
    general = [lead for lead in leads if lead.classification == "general"]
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


def _format_lead(lead: RedditLead) -> list[str]:
    post = lead.post
    body = post.body.strip()
    if body:
        preview = body[:MAX_BODY_PREVIEW_CHARS]
        if len(body) > MAX_BODY_PREVIEW_CHARS:
            preview += "..."
        original_text_line = f"Original post text: {preview}"
    else:
        original_text_line = "Original post text: link only"

    return [
        f"**[{lead.score}] r/{post.subreddit} — {post.title}**",
        f"Author: u/{post.author}",
        f"Link: {post.post_url}",
        f"Posted: {post.created_at.isoformat()}",
        original_text_line,
    ]
