from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from zoneinfo import ZoneInfo


# --- Subreddit groups (see PROJECT_BRIEF.md "Target subreddits") ---

HOT_LEAD_SUBREDDITS = ["AskNYC", "nyc", "Austin"]

GENERAL_SUBREDDITS = ["dogs", "DogTraining", "puppy101", "newdogowner", "AustinFood"]

SENSITIVE_SUBREDDITS = ["LonelinessSupport", "socialskills", "lonely"]

LOW_SIGNAL_SUBREDDITS = ["dogpictures", "aww"]

ALL_SUBREDDITS = (
    HOT_LEAD_SUBREDDITS + GENERAL_SUBREDDITS + SENSITIVE_SUBREDDITS + LOW_SIGNAL_SUBREDDITS
)

# Weighted toward the two priority cities named in PROJECT_BRIEF.md.
SUBREDDIT_BONUS = {
    "asknyc": 8.0,
    "nyc": 7.0,
    "austin": 8.0,
    "dogs": 4.0,
    "dogtraining": 2.0,
    "puppy101": 3.0,
    "newdogowner": 4.0,
    "austinfood": 1.0,
}


# --- Keywords (see PROJECT_BRIEF.md "Scoring / keyword logic") ---

# Relocation / community-seeking intent. Applied within city (hot-lead) subreddits.
HOT_LEAD_PHRASES = [
    "just moved to",
    "new to the city",
    "relocating to",
    "moved here",
    "looking for people to walk with",
    "dog walking buddy",
    "walking buddy",
    "anyone want to meet up",
    "meet other dog owners",
    "make dog friends",
    "lonely",
    "don't know anyone here",
    "hard to make friends",
]

# "new dog owner" + a question mark is its own hot-lead signal (handled in
# scoring/scorer.py, not as a plain phrase match here).
NEW_DOG_OWNER_PHRASE = "new dog owner"

# Base dog-ownership relevance terms. Required explicitly for city subreddits
# (AskNYC/nyc/Austin) where dog content is a minority of traffic; implicit for
# subreddits whose whole purpose is dogs (dogs, DogTraining, puppy101, ...).
BASE_DOG_TERMS = [
    "dog",
    "dogs",
    "puppy",
    "puppies",
    "doggo",
    "pup",
    "canine",
]


@dataclass(slots=True)
class Settings:
    base_dir: Path
    db_path: Path
    reports_dir: Path
    request_timeout_seconds: int = 20
    timezone: str = "America/New_York"
    recency_window_hours: int = 72
    general_list_threshold: float = 30.0
    hot_lead_subreddits: list[str] = field(default_factory=lambda: list(HOT_LEAD_SUBREDDITS))
    general_subreddits: list[str] = field(default_factory=lambda: list(GENERAL_SUBREDDITS))
    sensitive_subreddits: list[str] = field(default_factory=lambda: list(SENSITIVE_SUBREDDITS))
    low_signal_subreddits: list[str] = field(default_factory=lambda: list(LOW_SIGNAL_SUBREDDITS))

    def zoneinfo(self) -> ZoneInfo:
        return ZoneInfo(self.timezone)

    def all_subreddits(self) -> list[str]:
        return (
            self.hot_lead_subreddits
            + self.general_subreddits
            + self.sensitive_subreddits
            + self.low_signal_subreddits
        )


def load_settings(base_dir: Path | None = None) -> Settings:
    root = base_dir or Path(__file__).resolve().parent.parent
    return Settings(
        base_dir=root,
        db_path=root / "reddit_monitor.db",
        reports_dir=root / "reports",
    )
