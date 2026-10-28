"""Feed sources for LIFE & Weekend Papers.

Every URL in this file was probed live before being included. Feeds that
returned 404 / SSL errors / zero items are listed in DEAD_FEEDS with the reason,
so nobody re-adds them by accident.

Design notes
------------
Google News topic queries are the backbone: they are stable, they cover
hundreds of publications at once, and — critically — they support the
`when:Nd` operator, which is what makes a weekly cadence possible. Without a
time window a query returns ~100 items many months old; with `when:7d` the same
query returns ~30 items, all genuinely from the last week.

Direct publication feeds are the character of the magazine. They are sampled
less often (smaller volume, higher hit rate) and they carry a higher base score
in the tone filter, because a travel magazine's feature is more likely to read
like a magazine feature than a wire story is.
"""

from __future__ import annotations

import urllib.parse
from dataclasses import dataclass

GNEWS_BASE = "https://news.google.com/rss/search?q={q}&hl=ko&gl=KR&ceid=KR:ko"


@dataclass(frozen=True)
class Source:
    key: str
    name: str
    url: str
    # "query" = Google News search, "feed" = direct publication RSS
    kind: str
    # higher = more likely to produce magazine-tone copy
    base_score: float = 0.0
    # weekly cap so one chatty feed cannot dominate the issue
    cap: int = 4


def _gn(q: str) -> str:
    return GNEWS_BASE.format(q=urllib.parse.quote(q))


# --------------------------------------------------------------------------
# Google News topic queries — grouped by the two editorial beats.
# `when:` windows are tuned per beat: travel news decays fast (7d), slower
# lifestyle/wellness features need a wider net (14-30d) to find essays.
# --------------------------------------------------------------------------
TOPIC_QUERIES: list[Source] = [
    # ── LIFESTYLE / WELLNESS ────────────────────────────────────────────
    Source("gn_sleep",      "수면 습관",        _gn("수면 습관 when:7d"),        "query", 0.0, 4),
    Source("gn_burnout",    "번아웃",           _gn("번아웃 when:14d"),          "query", 0.4, 4),
    Source("gn_walk",       "산책 코스",        _gn("산책 코스 when:7d"),        "query", 0.5, 4),
    Source("gn_running",    "러닝",             _gn("러닝 when:7d"),             "query", 0.0, 3),
    Source("gn_diet",       "식단 관리",        _gn("식단 관리 when:7d"),        "query", 0.0, 4),
    Source("gn_meditate",   "명상",             _gn("명상 마음챙김 when:14d"),   "query", 0.6, 3),
    Source("gn_wellness",   "웰니스",           _gn("웰니스 when:14d"),          "query", 0.0, 4),
    Source("gn_slow",       "슬로우 라이프",    _gn('"슬로우 라이프" when:30d'), "query", -0.3, 3),

    # ── LEISURE / TRAVEL ────────────────────────────────────────────────
    Source("gn_weekend",    "주말여행",         _gn("주말여행 when:7d"),         "query", 0.6, 5),
    Source("gn_daytrip",    "당일치기",         _gn("당일치기 여행 when:7d"),    "query", 0.6, 5),
    Source("gn_hocance",    "호캉스",           _gn("호캉스 when:7d"),           "query", -0.2, 3),
    Source("gn_camping",    "캠핑",             _gn("캠핑 when:7d"),             "query", 0.2, 4),
    Source("gn_train",      "기차여행",         _gn("기차 여행 when:14d"),       "query", 0.7, 4),
    Source("gn_island",     "섬여행",           _gn("섬 여행 when:14d"),         "query", 0.7, 4),
    Source("gn_food_trip",  "미식여행",         _gn("미식 여행 when:7d"),        "query", 0.6, 5),
    Source("gn_travel_essay","여행 에세이",     _gn("여행 에세이 when:30d"),     "query", 0.9, 4),
]

# --------------------------------------------------------------------------
# Direct publication feeds — the tone carriers. Live-probed.
# --------------------------------------------------------------------------
PUBLICATION_FEEDS: list[Source] = [
    Source("traveltimes", "여행신문",     "https://www.traveltimes.co.kr/rss/allArticle.xml", "feed", 0.3, 4),
    Source("foodnews",    "식품음료신문", "https://www.foodnews.co.kr/rss/allArticle.xml",    "feed", 0.2, 3),
    Source("marieclaire", "마리끌레르",   "https://www.marieclairekorea.com/feed/",           "feed", 0.9, 3),
    Source("kormedi",     "코메디닷컴",   "https://kormedi.com/feed/",                        "feed", -0.2, 3),
    Source("seoul_life",  "서울신문",     "https://www.seoul.co.kr/xml/rss/rss_life.xml",     "feed", 0.0, 3),
    Source("hani_all",    "한겨레",       "https://www.hani.co.kr/rss/",                      "feed", 0.1, 2),

    # Photo-capable sources, added after probing: each serves og:image on 3/3
    # sampled articles, which is what makes a photographic cover possible at all.
    # Google News rows never expose the publisher's image, so the direct-feed
    # share of the candidate pool is the real constraint on cover quality.
    Source("traveldaily",  "트래블데일리", "https://www.traveldaily.co.kr/rss/allArticle.xml", "feed", 0.4, 4),
    Source("tourkorea",    "투어코리아",   "https://www.tournews21.com/rss/allArticle.xml",    "feed", 0.3, 3),
    Source("womansense",   "우먼센스",     "https://www.womansense.co.kr/rss/allArticle.xml",  "feed", 0.2, 3),
    Source("khealth",      "헬스경향",     "https://www.k-health.com/rss/allArticle.xml",      "feed", 0.1, 3),
]

ALL_SOURCES: list[Source] = TOPIC_QUERIES + PUBLICATION_FEEDS

# Probed and confirmed unusable — do not re-add without re-testing.
DEAD_FEEDS: dict[str, str] = {
    "https://health.chosun.com/rss/health.xml":         "0 items",
    "https://www.hidoc.co.kr/rss/news":                 "0 items",
    "https://www.foodtoday.or.kr/rss/allArticle.xml":   "0 items",
    "https://lady.khan.co.kr/rss/rssdata/lady_news.xml":"0 items",
    "https://www.travel-leisure.co.kr/rss/allArticle.xml": "ConnectionError",
    "https://www.montly.co.kr/rss/allArticle.xml":      "ConnectionError",
    "https://www.camppingmagazine.co.kr/rss/allArticle.xml": "ConnectionError",
    "https://www.outdoornews.co.kr/rss/allArticle.xml": "SSLError",
    "https://brunch.co.kr/rss/":                        "HTTP 404",
    "https://www.hidoc.co.kr/rss/":                     "HTTP 404",
    "https://health.chosun.com/rss/health.xml":         "HTTP 404",
    "https://www.khan.co.kr/rss/rssdata/kh_life.xml":   "HTTP 404",
    "https://www.hankookilbo.com/rss/news":             "HTTP 404",
    "https://www.hani.co.kr/rss/section/00700000/":     "HTTP 404 (use hani_all)",
    "https://www.wikitree.co.kr/rss/":                  "HTTP 404",
    "https://www.travie.co.kr/rss/allArticle.xml":      "SSL CERTIFICATE_VERIFY_FAILED",
    "https://www.outdoornews.co.kr/rss/allArticle.xml": "SSL CERTIFICATE_VERIFY_FAILED",
    "https://www.esquirekorea.co.kr/rss/allArticle.xml":"returns 0 items",
}


def sources_for(keys: list[str] | None = None) -> list[Source]:
    """Return the source list, optionally narrowed to specific keys."""
    if not keys:
        return ALL_SOURCES
    wanted = {k.strip() for k in keys if k.strip()}
    picked = [s for s in ALL_SOURCES if s.key in wanted]
    return picked or ALL_SOURCES
