from __future__ import annotations

import argparse
import sys
from datetime import datetime
from pathlib import Path

from config.settings import DEFAULT_SEARCH_RESULTS_PER_QUERY, SEARCH_QUERIES, Settings, load_settings
from db.db import RedditDatabase
from logger import setup_logger
from reports.report_writer import write_search_report
from scraper.reddit_search import LocalResourceResult, RedditSearcher


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Meet My Paws local-resource Reddit search (separate from the new-post monitor)."
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Search and write a report but don't write to the dedup DB (mark_many_seen_search).",
    )
    return parser


def _dedupe_results(results: list[LocalResourceResult]) -> list[LocalResourceResult]:
    unique_results: dict[str, LocalResourceResult] = {}
    for result in results:
        unique_results.setdefault(result.post.post_id, result)
    return list(unique_results.values())


def run(settings: Settings, logger, *, dry_run: bool) -> int:
    now = datetime.now(settings.zoneinfo())

    db = RedditDatabase(settings.db_path, logger)

    queries_run = 0
    new_count = 0
    already_seen_count = 0
    errors: list[str] = []

    try:
        searcher = RedditSearcher(settings, logger)
        scan_result = searcher.run_queries(
            SEARCH_QUERIES,
            results_per_query=DEFAULT_SEARCH_RESULTS_PER_QUERY,
        )
        errors.extend(scan_result.errors)
        queries_run = scan_result.queries_run

        all_results = _dedupe_results(scan_result.results)
        new_results = [r for r in all_results if not db.has_seen(r.post.post_id)]
        already_seen_count = len(all_results) - len(new_results)
        new_count = len(new_results)

        report_path = write_search_report(
            new_results,
            settings=settings,
            generated_at=now,
            queries_run=queries_run,
            new_results_found=new_count,
            already_seen=already_seen_count,
            error_count=len(errors),
        )
        logger.info("Search report written to %s", report_path)

        if not dry_run and new_results:
            db.mark_many_seen_search(new_results, now.isoformat())

        logger.info(
            "Search run complete: queries=%d new=%d already_seen=%d errors=%d",
            queries_run,
            new_count,
            already_seen_count,
            len(errors),
        )
        return 0
    except Exception:
        logger.exception("MMP Reddit search run failed.")
        return 1
    finally:
        db.close()


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    settings = load_settings(Path(__file__).resolve().parent)
    logger = setup_logger(settings, logger_name="mmp_reddit_search")
    return run(settings, logger, dry_run=args.dry_run)


if __name__ == "__main__":
    sys.exit(main())
