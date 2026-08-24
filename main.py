from __future__ import annotations

import argparse
import sys
from datetime import datetime, timezone
from pathlib import Path

from config.settings import Settings, load_settings
from db.db import RedditDatabase
from logger import setup_logger
from reports.report_writer import write_report
from scoring.scorer import rank_posts
from scraper.reddit_scraper import DEFAULT_POSTS_PER_SUBREDDIT, RedditPost, RedditScraper


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Meet My Paws Reddit research monitor")
    parser.add_argument(
        "--mode",
        choices=["monitor", "search"],
        default="monitor",
        help=(
            "monitor (default): the new-post hot_lead/general/sensitive digest. "
            "search: reddit_search.py's UWS-scoped local-resource search. "
            "(reddit_broad_search.py's sitewide connection-intent search exists but "
            "isn't wired in here — its unscoped matching returned mostly off-topic "
            "noise; run broad_search_main.py directly if you want it anyway.)"
        ),
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Scrape/search and write a report but don't write to the dedup DB.",
    )
    return parser


def _dedupe_posts(posts: list[RedditPost]) -> list[RedditPost]:
    unique_posts: dict[str, RedditPost] = {}
    for post in posts:
        unique_posts.setdefault(post.post_id, post)
    return list(unique_posts.values())


def run(settings: Settings, logger, *, dry_run: bool) -> int:
    now = datetime.now(settings.zoneinfo())
    started_at = now.isoformat()

    db = RedditDatabase(settings.db_path, logger)
    run_id = db.start_run(started_at) if not dry_run else None

    scanned_count = 0
    new_count = 0
    already_seen_count = 0
    hot_lead_count = 0
    errors: list[str] = []
    report_written = False

    try:
        scraper = RedditScraper(settings, logger)
        scan_result = scraper.scan_subreddits(
            settings.all_subreddits(),
            posts_per_subreddit=DEFAULT_POSTS_PER_SUBREDDIT,
        )
        errors.extend(scan_result.errors)

        all_posts = _dedupe_posts(scan_result.posts)
        scanned_count = len(all_posts)

        leads = rank_posts(all_posts, settings, now=now.astimezone(timezone.utc))
        new_leads = [lead for lead in leads if not db.has_seen(lead.post.post_id)]
        already_seen_count = len(leads) - len(new_leads)
        new_count = len(new_leads)
        hot_lead_count = len([lead for lead in new_leads if lead.classification == "hot_lead"])

        report_path = write_report(
            new_leads,
            settings=settings,
            generated_at=now,
            subreddits_scanned=len(scan_result.per_subreddit_counts),
            new_posts_found=new_count,
            already_seen=already_seen_count,
            error_count=len(errors),
        )
        report_written = True
        logger.info("Report written to %s", report_path)

        if not dry_run and new_leads:
            db.mark_many_seen(new_leads, started_at)

        logger.info(
            "Run complete: scanned=%d new=%d already_seen=%d hot_leads=%d errors=%d",
            scanned_count,
            new_count,
            already_seen_count,
            hot_lead_count,
            len(errors),
        )
        return 0
    except Exception:
        errors.append("unhandled exception")
        logger.exception("MMP Reddit monitor run failed.")
        return 1
    finally:
        if not dry_run and run_id is not None:
            db.finish_run(
                run_id,
                finished_at=datetime.now(settings.zoneinfo()).isoformat(),
                posts_scanned=scanned_count,
                matches_found=new_count + already_seen_count,
                new_matches=new_count,
                hot_lead_count=hot_lead_count,
                report_written=report_written,
                errors=" | ".join(errors) if errors else None,
            )
        db.close()


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    settings = load_settings(Path(__file__).resolve().parent)

    if args.mode == "search":
        import search_main

        logger = setup_logger(settings, logger_name="mmp_reddit_search")
        return search_main.run(settings, logger, dry_run=args.dry_run)

    logger = setup_logger(settings)
    return run(settings, logger, dry_run=args.dry_run)


if __name__ == "__main__":
    sys.exit(main())
