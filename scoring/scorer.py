from __future__ import annotations

import math
import re
from dataclasses import dataclass
from datetime import datetime, timezone

from config.settings import (
    BASE_DOG_TERMS,
    HOT_LEAD_PHRASES,
    NEW_DOG_OWNER_PHRASE,
    SUBREDDIT_BONUS,
    Settings,
)
from scraper.reddit_scraper import RedditPost

# Subreddits whose whole purpose is dogs — dog relevance is implicit, no
# keyword gate required (see PROJECT_BRIEF.md "Scoring / keyword logic").
DOG_RELEVANCE_IMPLICIT_SUBREDDITS = {"dogs", "dogtraining", "puppy101"}

HOT_LEAD_BASE_SCORE = 28.0
DOG_RELEVANCE_BASE_SCORE = 14.0
SENSITIVE_BASE_SCORE = 20.0
NEW_DOG_OWNER_QUESTION_BONUS = 10.0


@dataclass(frozen=True, slots=True)
class KeywordMatch:
    keyword: str
    location: str  # "title" or "body"
    strength: int  # 3 = title, 2 = body


@dataclass(slots=True)
class RedditLead:
    post: RedditPost
    classification: str  # "hot_lead" | "general" | "sensitive"
    matched_keywords: tuple[str, ...]
    primary_keyword: str
    score: float
    age_hours: float


def rank_posts(
    posts: list[RedditPost],
    settings: Settings,
    *,
    now: datetime | None = None,
) -> list[RedditLead]:
    current = now or datetime.now(timezone.utc)
    leads: list[RedditLead] = []

    for post in posts:
        lead = score_post(post, settings, now=current)
        if lead is not None:
            leads.append(lead)

    return sorted(leads, key=lambda item: item.score, reverse=True)


def has_sensitive_intent_language(
    post: RedditPost,
    *,
    hot_lead_matches: list["KeywordMatch"] | None = None,
    has_new_dog_owner_question: bool | None = None,
) -> bool:
    """Loneliness/isolation + connection-seeking phrase check — the same
    gating score_post() uses to classify a post as 'sensitive'. Exposed so
    other modes (e.g. scraper/reddit_broad_search.py) can flag the same
    language without duplicating or weakening the check. Pass the precomputed
    values when you already have them (as score_post does); omit them for a
    fresh standalone check."""
    if hot_lead_matches is None:
        hot_lead_matches = _find_matches(post, HOT_LEAD_PHRASES)
    if has_new_dog_owner_question is None:
        has_new_dog_owner_question = _has_new_dog_owner_question(post)
    return bool(hot_lead_matches) or has_new_dog_owner_question


def score_post(
    post: RedditPost,
    settings: Settings,
    *,
    now: datetime | None = None,
) -> RedditLead | None:
    current = now or datetime.now(timezone.utc)
    age_hours = (current - post.created_at.astimezone(timezone.utc)).total_seconds() / 3600
    if age_hours > settings.recency_window_hours:
        return None

    subreddit_key = post.subreddit.lower()
    is_sensitive = subreddit_key in {s.lower() for s in settings.sensitive_subreddits}
    is_hot_lead_subreddit = subreddit_key in {s.lower() for s in settings.hot_lead_subreddits}
    dog_relevance_implicit = subreddit_key in DOG_RELEVANCE_IMPLICIT_SUBREDDITS

    hot_lead_matches = _find_matches(post, HOT_LEAD_PHRASES)
    has_new_dog_owner_question = _has_new_dog_owner_question(post)
    dog_matches = _find_matches(post, BASE_DOG_TERMS)

    if is_sensitive:
        # Sensitive subreddits are their own topic (loneliness/connection) —
        # gated on connection-intent phrases, not dog terms.
        if not has_sensitive_intent_language(
            post, hot_lead_matches=hot_lead_matches, has_new_dog_owner_question=has_new_dog_owner_question
        ):
            return None
        matches = hot_lead_matches
        primary = _pick_primary(matches, has_new_dog_owner_question=has_new_dog_owner_question)
        classification = "sensitive"
        base_score = SENSITIVE_BASE_SCORE
    elif is_hot_lead_subreddit:
        if not dog_relevance_implicit and not dog_matches:
            return None
        if hot_lead_matches or has_new_dog_owner_question:
            matches = hot_lead_matches
            primary = _pick_primary(matches, has_new_dog_owner_question=has_new_dog_owner_question)
            classification = "hot_lead"
            base_score = HOT_LEAD_BASE_SCORE
        else:
            matches = dog_matches
            primary = _pick_primary(matches, has_new_dog_owner_question=False)
            classification = "general"
            base_score = DOG_RELEVANCE_BASE_SCORE
    else:
        # General or low-signal subreddit.
        if not dog_relevance_implicit and not dog_matches:
            return None
        matches = dog_matches if dog_matches else hot_lead_matches
        primary = _pick_primary(matches, has_new_dog_owner_question=False)
        classification = "general"
        base_score = DOG_RELEVANCE_BASE_SCORE

    if primary is None and not has_new_dog_owner_question:
        return None

    matched_keywords = tuple(sorted({m.keyword for m in matches}, key=str.lower))
    if has_new_dog_owner_question:
        matched_keywords = tuple(sorted({*matched_keywords, NEW_DOG_OWNER_PHRASE}, key=str.lower))

    score = base_score
    if primary is not None:
        score += _match_strength_score(primary)
    score += min(12.0, 4.0 * max(0, len(matched_keywords) - 1))
    score += _recency_score(age_hours)
    score += _engagement_score(post.upvotes, post.comment_count)
    score += SUBREDDIT_BONUS.get(subreddit_key, 0.0)
    if has_new_dog_owner_question:
        score += NEW_DOG_OWNER_QUESTION_BONUS

    if classification == "general" and score < settings.general_list_threshold:
        return None

    primary_keyword = primary.keyword if primary is not None else NEW_DOG_OWNER_PHRASE

    return RedditLead(
        post=post,
        classification=classification,
        matched_keywords=matched_keywords,
        primary_keyword=primary_keyword,
        score=round(score, 2),
        age_hours=round(age_hours, 2),
    )


def _find_matches(post: RedditPost, phrases: list[str]) -> list[KeywordMatch]:
    title = _normalize_text(post.title)
    body = _normalize_text(post.body)
    matches: list[KeywordMatch] = []

    for phrase in phrases:
        normalized_phrase = _normalize_text(phrase)
        if _contains_phrase(title, normalized_phrase):
            matches.append(KeywordMatch(keyword=phrase, location="title", strength=3))
        elif _contains_phrase(body, normalized_phrase):
            matches.append(KeywordMatch(keyword=phrase, location="body", strength=2))

    return matches


def _has_new_dog_owner_question(post: RedditPost) -> bool:
    normalized = _normalize_text(post.text)
    return "?" in post.text and _contains_phrase(normalized, _normalize_text(NEW_DOG_OWNER_PHRASE))


def _pick_primary(
    matches: list[KeywordMatch],
    *,
    has_new_dog_owner_question: bool,
) -> KeywordMatch | None:
    if not matches:
        return None
    title_matches = [m for m in matches if m.location == "title"]
    pool = title_matches or matches
    return max(pool, key=lambda m: (m.strength, len(m.keyword)))


def _match_strength_score(match: KeywordMatch) -> float:
    return 24.0 if match.location == "title" else 16.0


def _recency_score(age_hours: float) -> float:
    if age_hours <= 12:
        return 20.0
    if age_hours <= 24:
        return 14.0
    if age_hours <= 48:
        return 8.0
    return 4.0


def _engagement_score(upvotes: int, comment_count: int) -> float:
    raw = min(8.0, math.log10(max(upvotes, 1)) * 4.0)
    raw += min(10.0, comment_count * 1.25)
    return raw


def _normalize_text(value: str) -> str:
    lowered = value.lower()
    lowered = re.sub(r"[^a-z0-9]+", " ", lowered)
    return re.sub(r"\s+", " ", lowered).strip()


def _contains_phrase(text: str, phrase: str) -> bool:
    if not text or not phrase:
        return False
    tokens = phrase.split()
    if not tokens:
        return False
    if len(tokens) == 1:
        return bool(re.search(rf"\b{re.escape(phrase)}\b", text))
    pattern = r"\s+".join(re.escape(token) for token in tokens)
    return bool(re.search(rf"\b{pattern}\b", text))
