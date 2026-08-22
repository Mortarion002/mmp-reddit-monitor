from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from zoneinfo import ZoneInfo

from scraper.reddit_search import SearchTarget


# --- Subreddit groups (see PROJECT_BRIEF.md "Target subreddits") ---

HOT_LEAD_SUBREDDITS = ["AskNYC", "nyc", "Austin"]

GENERAL_SUBREDDITS = ["dogs", "DogTraining", "puppy101", "AustinFood"]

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


# --- Search mode: active resource-discovery queries (see scraper/reddit_search.py) ---
#
# Separate from the monitor's keyword/scoring config above — this powers a
# different job (actively searching for local resources to manually review),
# not the new-post monitor's hot_lead/general/sensitive classification.
#
# Each neighbourhood gets its own subreddit list here; SEARCH_QUERIES is built
# from ACTIVE_NEIGHBORHOOD. To move to the next neighbourhood (West Village,
# SoHo, ...), add an entry to NEIGHBORHOOD_SUBREDDITS and NEIGHBORHOOD_DISPLAY_NAMES,
# then point ACTIVE_NEIGHBORHOOD at it — no other restructuring needed.

NEIGHBORHOOD_SUBREDDITS: dict[str, list[str]] = {
    "UpperWestSide": ["UpperWestSide", "manhattan"],
}

NEIGHBORHOOD_DISPLAY_NAMES: dict[str, str] = {
    "UpperWestSide": "Upper West Side",
}

# NYC-wide subreddits used for categories that aren't neighbourhood-specific.
NYC_WIDE_SUBREDDITS = ["AskNYC", "nyc"]

ACTIVE_NEIGHBORHOOD = "UpperWestSide"


def _build_search_queries(neighborhood: str) -> list[SearchTarget]:
    hood_subs = NEIGHBORHOOD_SUBREDDITS.get(neighborhood, [])
    hood_name = NEIGHBORHOOD_DISPLAY_NAMES.get(neighborhood, neighborhood)
    targets: list[SearchTarget] = []

    def add(subcategory: str, query: str, subreddits: list[str], *, sitewide: bool = False) -> None:
        for sub in subreddits:
            targets.append(SearchTarget(subcategory=subcategory, query=query, subreddit=sub))
        if sitewide:
            targets.append(SearchTarget(subcategory=subcategory, query=query, subreddit=None))

    add("cafe", "dog-friendly cafes restaurants hotels shops", hood_subs, sitewide=True)
    add("business", "dog trainers groomers walkers pet business", hood_subs)
    add("charity", "dog charity shelter rescue rehoming", hood_subs + NYC_WIDE_SUBREDDITS)
    add("community_group", "community expat new resident group", NYC_WIDE_SUBREDDITS)
    add("event", "dog show fair charity walk seasonal event", NYC_WIDE_SUBREDDITS)
    add("creator", "local dog photographer influencer creator", NYC_WIDE_SUBREDDITS)
    add("dog_run", "dog run walking area", hood_subs)
    add("community_group", f"{hood_name} dog owners", hood_subs)

    return targets


SEARCH_QUERIES: list[SearchTarget] = _build_search_queries(ACTIVE_NEIGHBORHOOD)

DEFAULT_SEARCH_RESULTS_PER_QUERY = 10


@dataclass(slots=True)
class Settings:
    base_dir: Path
    db_path: Path
    reports_dir: Path
    request_timeout_seconds: int = 20
    timezone: str = "America/New_York"
    recency_window_hours: int = 72
    general_list_threshold: float = 30.0
    general_list_max_items: int = 15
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
