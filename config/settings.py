from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from zoneinfo import ZoneInfo

from scraper.reddit_search import SearchTarget


# --- Subreddit groups (see PROJECT_BRIEF.md "Target subreddits") ---
#
# Hot-lead subreddits are city/region subs where relocation/community-seeking
# intent (HOT_LEAD_PHRASES) makes a post a hot lead. Beyond the original
# NYC/Austin scope, this covers other major US and Canada city subreddits —
# each name below was confirmed live (200 OK on /new/.rss) before being added.

HOT_LEAD_SUBREDDITS = [
    "AskNYC", "nyc", "Austin",
    "Chicago", "LosAngeles", "sanfrancisco", "Seattle", "Denver", "Boston",
    "toronto", "vancouver", "askTO", "Ottawa", "Montreal",
]

# National-scope, dog-implicit communities — unchanged from the original scope.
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
    "just moved here",
    "still getting settled",
    "recently relocated",
    "new to the area",
    "new in town",
    "not from around here",
    "new transplant",
    "don't really know anyone",
    "don't know anyone yet",
    "haven't made any friends",
    "feel isolated",
    "feeling isolated",
    "hard to meet people",
    "struggling to make friends",
    "anyone else new to",
    "anyone else just moved",
    "meet fellow dog owners",
    "dog park buddy",
    "dog park friends",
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


# --- Broad search mode: sitewide connection-intent post discovery ---
# (see scraper/reddit_broad_search.py)
#
# Different job again from both the monitor and reddit_search.py's UWS-scoped
# resource search: this searches ALL of Reddit (no subreddit allowlist) for
# posts signaling connection-seeking + dog-owner intent, gated only by post
# age (<=90 days) and US/Canada relevance — no keyword/score gate beyond the
# query text itself, no result cap.

BROAD_SEARCH_QUERIES = [
    "looking for a dog walking buddy",
    "new to the city with my dog",
    "moved here dog friends",
    "feel lonely dog owner",
    "dog owner looking to meet people",
    "new dog parent looking for community",
]

BROAD_SEARCH_MAX_AGE_DAYS = 90

# --- US/Canada relevance approximation (see scraper/reddit_broad_search.py) ---
# Reddit's search has no country filter, so this is approximated two ways,
# tried in order; if neither matches, the post is excluded rather than guessed:
#   1. "subreddit" — the post's own subreddit is a known US/Canada place-named
#      community (curated list below; necessarily incomplete for a sitewide
#      search with no subreddit allowlist).
#   2. "keyword" — the post's title/body names a US/Canada state, province,
#      or major city, or an unambiguous country token.
# Two-letter state/province abbreviations are deliberately NOT included as a
# case-insensitive check (e.g. "OR", "IN", "ME", "HI" collide with common
# English words) — only a small set of unambiguous, case-sensitive tokens are
# used for that signal, to keep false positives out of a filter with no cap.

KNOWN_US_CANADA_SUBREDDITS = {
    "asknyc", "nyc", "austin", "manhattan", "losangeles", "chicago", "seattle",
    "boston", "sanfrancisco", "washingtondc", "philadelphia", "houston",
    "dallas", "atlanta", "miami", "minneapolis", "detroit", "phoenix",
    "denver", "portland", "sandiego", "sanantonio", "sacramento", "nashville",
    "charlotte", "pittsburgh", "cleveland", "baltimore", "neworleans",
    "saltlakecity", "raleigh", "kansascity", "stlouis", "vegas", "lasvegas",
    "toronto", "vancouver", "calgary", "ottawa", "montreal", "edmonton",
    "winnipeg", "halifax", "quebec", "askanamerican", "canada",
    "unitedstatesofamerica",
}

US_STATE_NAMES = [
    "Alabama", "Alaska", "Arizona", "Arkansas", "California", "Colorado",
    "Connecticut", "Delaware", "Florida", "Georgia", "Hawaii", "Idaho",
    "Illinois", "Indiana", "Iowa", "Kansas", "Kentucky", "Louisiana", "Maine",
    "Maryland", "Massachusetts", "Michigan", "Minnesota", "Mississippi",
    "Missouri", "Montana", "Nebraska", "Nevada", "New Hampshire",
    "New Jersey", "New Mexico", "New York", "North Carolina", "North Dakota",
    "Ohio", "Oklahoma", "Oregon", "Pennsylvania", "Rhode Island",
    "South Carolina", "South Dakota", "Tennessee", "Texas", "Utah",
    "Vermont", "Virginia", "Washington", "West Virginia", "Wisconsin",
    "Wyoming",
]

CANADA_PROVINCE_NAMES = [
    "Alberta", "British Columbia", "Manitoba", "New Brunswick",
    "Newfoundland and Labrador", "Nova Scotia", "Ontario",
    "Prince Edward Island", "Quebec", "Saskatchewan",
    "Northwest Territories", "Nunavut", "Yukon",
]

US_MAJOR_CITIES = [
    "New York City", "Los Angeles", "Chicago", "Houston", "Phoenix",
    "Philadelphia", "San Antonio", "San Diego", "Dallas", "San Jose",
    "Austin", "Jacksonville", "Fort Worth", "Columbus", "Charlotte",
    "San Francisco", "Indianapolis", "Seattle", "Denver", "Washington DC",
    "Boston", "Nashville", "Detroit", "Portland", "Memphis", "Louisville",
    "Baltimore", "Milwaukee", "Albuquerque", "Tucson", "Fresno",
    "Sacramento", "Atlanta", "Miami", "Oakland", "Minneapolis", "Tampa",
    "New Orleans", "Cleveland", "Pittsburgh", "Cincinnati", "Orlando",
    "Las Vegas", "Kansas City", "Salt Lake City", "Raleigh",
]

CANADA_MAJOR_CITIES = [
    "Toronto", "Montreal", "Vancouver", "Calgary", "Edmonton", "Ottawa",
    "Winnipeg", "Quebec City", "Hamilton", "Kitchener", "Victoria BC",
    "Halifax", "Saskatoon", "Regina",
]

# Case-insensitive, unambiguous as proper nouns/phrases — safe to match loosely.
US_CANADA_PLACE_KEYWORDS = (
    US_STATE_NAMES + CANADA_PROVINCE_NAMES + US_MAJOR_CITIES + CANADA_MAJOR_CITIES
    + ["United States", "America", "American", "Canada", "Canadian"]
)

# Case-sensitive only — short/ambiguous tokens that collide with common words
# when lowercased (e.g. "us", "la", "on"). Matched as exact-case whole words.
US_CANADA_CASE_SENSITIVE_TOKENS = ["US", "USA", "U.S.", "U.S", "NYC", "LA", "SF", "DC", "ATX", "BC"]


@dataclass(slots=True)
class Settings:
    base_dir: Path
    db_path: Path
    reports_dir: Path
    request_timeout_seconds: int = 20
    timezone: str = "America/New_York"
    recency_window_hours: int = 2160  # 90 days ("not older than 3 months")
    general_list_threshold: float = 30.0
    # No artificial cap, matching Hot Leads/Sensitive (never sliced in
    # report_writer.py) — this sentinel is large enough that General is
    # never truncated in practice, without touching report_writer.py's logic.
    general_list_max_items: int = 999_999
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
