from __future__ import annotations

import sqlite3
from pathlib import Path
from typing import Any

from scoring.scorer import RedditLead
from scraper.reddit_broad_search import ConnectionIntentResult
from scraper.reddit_search import LocalResourceResult


class RedditDatabase:
    def __init__(self, db_path: Path, logger: Any):
        self.db_path = db_path
        self.logger = logger
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self.conn = sqlite3.connect(self.db_path)
        self.conn.row_factory = sqlite3.Row
        self._initialize()

    def close(self) -> None:
        self.conn.close()

    def _initialize(self) -> None:
        self.conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS seen_posts (
              post_id TEXT PRIMARY KEY,
              post_url TEXT NOT NULL,
              subreddit TEXT NOT NULL,
              author TEXT,
              title TEXT NOT NULL,
              matched_keywords TEXT,
              primary_keyword TEXT,
              classification TEXT,
              score REAL,
              created_at TEXT,
              first_seen TEXT NOT NULL,
              source TEXT NOT NULL DEFAULT 'monitor',
              subcategory TEXT
            );

            CREATE TABLE IF NOT EXISTS run_log (
              id INTEGER PRIMARY KEY AUTOINCREMENT,
              started_at TEXT NOT NULL,
              finished_at TEXT,
              posts_scanned INTEGER DEFAULT 0,
              matches_found INTEGER DEFAULT 0,
              new_matches INTEGER DEFAULT 0,
              hot_lead_count INTEGER DEFAULT 0,
              report_written INTEGER DEFAULT 0,
              errors TEXT
            );

            CREATE INDEX IF NOT EXISTS idx_seen_posts_first_seen
            ON seen_posts(first_seen);

            CREATE INDEX IF NOT EXISTS idx_run_log_started_at
            ON run_log(started_at);
            """
        )
        self._migrate_seen_posts_columns()
        self.conn.commit()

    def _migrate_seen_posts_columns(self) -> None:
        """Add source/subcategory to seen_posts DBs created before search mode existed."""
        existing_columns = {
            row["name"] for row in self.conn.execute("PRAGMA table_info(seen_posts)")
        }
        if "source" not in existing_columns:
            self.conn.execute(
                "ALTER TABLE seen_posts ADD COLUMN source TEXT NOT NULL DEFAULT 'monitor'"
            )
        if "subcategory" not in existing_columns:
            self.conn.execute("ALTER TABLE seen_posts ADD COLUMN subcategory TEXT")

    def start_run(self, started_at: str) -> int:
        cursor = self.conn.execute(
            """
            INSERT INTO run_log(
              started_at, finished_at, posts_scanned, matches_found,
              new_matches, hot_lead_count, report_written, errors
            ) VALUES (?, NULL, 0, 0, 0, 0, 0, NULL)
            """,
            (started_at,),
        )
        self.conn.commit()
        return int(cursor.lastrowid)

    def finish_run(
        self,
        run_id: int,
        *,
        finished_at: str,
        posts_scanned: int,
        matches_found: int,
        new_matches: int,
        hot_lead_count: int,
        report_written: bool,
        errors: str | None = None,
    ) -> None:
        self.conn.execute(
            """
            UPDATE run_log
            SET finished_at = ?,
                posts_scanned = ?,
                matches_found = ?,
                new_matches = ?,
                hot_lead_count = ?,
                report_written = ?,
                errors = ?
            WHERE id = ?
            """,
            (
                finished_at,
                posts_scanned,
                matches_found,
                new_matches,
                hot_lead_count,
                int(report_written),
                errors,
                run_id,
            ),
        )
        self.conn.commit()

    def has_seen(self, post_id: str) -> bool:
        row = self.conn.execute(
            "SELECT 1 FROM seen_posts WHERE post_id = ? LIMIT 1",
            (post_id,),
        ).fetchone()
        return row is not None

    def mark_many_seen(self, leads: list[RedditLead], seen_at: str) -> None:
        for lead in leads:
            self.conn.execute(
                """
                INSERT INTO seen_posts (
                  post_id, post_url, subreddit, author, title, matched_keywords,
                  primary_keyword, classification, score, created_at, first_seen,
                  source
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'monitor')
                ON CONFLICT(post_id) DO UPDATE SET
                  post_url = excluded.post_url,
                  subreddit = excluded.subreddit,
                  author = excluded.author,
                  title = excluded.title,
                  matched_keywords = excluded.matched_keywords,
                  primary_keyword = excluded.primary_keyword,
                  classification = excluded.classification,
                  score = excluded.score,
                  created_at = excluded.created_at
                """,
                (
                    lead.post.post_id,
                    lead.post.post_url,
                    lead.post.subreddit,
                    lead.post.author,
                    lead.post.title,
                    ", ".join(lead.matched_keywords),
                    lead.primary_keyword,
                    lead.classification,
                    lead.score,
                    lead.post.created_at.isoformat(),
                    seen_at,
                ),
            )
        self.conn.commit()

    def mark_many_seen_search(self, results: list[LocalResourceResult], seen_at: str) -> None:
        """Same seen_posts dedup table as the monitor, tagged source='search'
        so local-resource search hits and monitor leads can be told apart."""
        for result in results:
            self.conn.execute(
                """
                INSERT INTO seen_posts (
                  post_id, post_url, subreddit, author, title, matched_keywords,
                  primary_keyword, classification, score, created_at, first_seen,
                  source, subcategory
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, NULL, ?, ?, 'search', ?)
                ON CONFLICT(post_id) DO UPDATE SET
                  post_url = excluded.post_url,
                  subreddit = excluded.subreddit,
                  author = excluded.author,
                  title = excluded.title,
                  matched_keywords = excluded.matched_keywords,
                  primary_keyword = excluded.primary_keyword,
                  classification = excluded.classification,
                  created_at = excluded.created_at,
                  subcategory = excluded.subcategory
                """,
                (
                    result.post.post_id,
                    result.post.post_url,
                    result.post.subreddit,
                    result.post.author,
                    result.post.title,
                    result.query,
                    result.query,
                    result.classification,
                    result.post.created_at.isoformat(),
                    seen_at,
                    result.subcategory,
                ),
            )
        self.conn.commit()

    def mark_many_seen_broad_search(self, results: list[ConnectionIntentResult], seen_at: str) -> None:
        """Same seen_posts dedup table, tagged source='broad_search'. No author
        is written — ConnectionIntentResult carries no author field, by design
        (post-level research only, never per-user)."""
        for result in results:
            self.conn.execute(
                """
                INSERT INTO seen_posts (
                  post_id, post_url, subreddit, author, title, matched_keywords,
                  primary_keyword, classification, score, created_at, first_seen,
                  source, subcategory
                ) VALUES (?, ?, ?, NULL, ?, ?, ?, ?, NULL, ?, ?, 'broad_search', ?)
                ON CONFLICT(post_id) DO UPDATE SET
                  post_url = excluded.post_url,
                  subreddit = excluded.subreddit,
                  title = excluded.title,
                  matched_keywords = excluded.matched_keywords,
                  primary_keyword = excluded.primary_keyword,
                  classification = excluded.classification,
                  created_at = excluded.created_at,
                  subcategory = excluded.subcategory
                """,
                (
                    result.post_id,
                    result.post_url,
                    result.subreddit,
                    result.title,
                    result.matched_query,
                    result.matched_query,
                    result.classification,
                    result.created_at.isoformat(),
                    seen_at,
                    result.country_match_method,
                ),
            )
        self.conn.commit()
