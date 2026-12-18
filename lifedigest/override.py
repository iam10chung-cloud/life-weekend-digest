"""Manual overrides for cover copy, artwork, lead story, original stories, and manual URLs.

    cover.txt
    ─────────
    크리스마스 일주일 전, | 가장 어두운 밤에 도시가 켜집니다
    이번 주 여덟 편은 어둠을 온기로 밝히는 겨울밤 라이프스타일입니다.
    photo: assets/winter-cover-02.png
    lead: 3
    story: stories/2026-12-19-teahouse.md
    add: https://example.com/post | 수동으로 넣을 기사 제목 | 한 줄 소개 | 출처명
    season: 대림

- Line 1 is the cover line. Insert `|` wherever you want a forced line break on
  the cover photograph and web hero headline; email subjects and `<title>` tags
  automatically flatten `|` into a single space.
- Line 2 is the standfirst.
- `photo:` picks an explicit image file, URL, or 1-based draft article number.
- `lead:` pins a 1-based original draft article number (from `draft/titles.txt`,
  before line deletions) to position 01 (cover story).
- `story:` (or `발굴:`, `원고:`) inserts 1 original Markdown article from `stories/`
  as a hosted web article page inside the magazine.
- `add:` (or `추가:`) appends a manually curated external article:
  `add: URL | 제목 | 한 줄 소개(선택) | 출처명(선택)` (multiple lines supported).
- `season:` (optional, used by Soli Deo) picks a liturgical accent palette.

Lines beginning with `#` are ignored as comments (with the legacy exception of
commented `photo:` paths when no active `photo:` line is present). In particular,
`# story:` and `# add:` are ALWAYS ignored, so you can toggle them off with `#`.
This module never raises: a missing or unreadable file simply means "no override".
"""

from __future__ import annotations

import os
import re
from dataclasses import dataclass, field

# .life-cover is checked BEFORE cover.txt so hand-edited overrides stored there
# survive replacing the folder with a fresh archive.
DEFAULT_NAMES = (".life-cover", "cover.txt")


def clean_cover_line(text: str) -> str:
    """Flatten manual `|` line-break markers into clean single spaces."""
    if not text:
        return ""
    cleaned = re.sub(r"\s*\|\s*", " ", text)
    return re.sub(r"\s{2,}", " ", cleaned).strip()


def split_cover_lines(text: str, max_lines: int = 3) -> list[str]:
    """Split a cover line on explicit `|` markers without dropping prose."""
    raw = (text or "").strip()
    if not raw:
        return []
    if "|" not in raw:
        return [raw]
    parts = [re.sub(r"\s{2,}", " ", seg).strip() for seg in raw.split("|")]
    parts = [p for p in parts if p]
    if not parts:
        return []
    if len(parts) > max_lines:
        head = parts[: max_lines - 1]
        tail = " ".join(parts[max_lines - 1 :])
        return head + [tail]
    return parts


@dataclass
class ManualAdd:
    url: str
    title: str
    note: str = ""
    source: str = ""
    category: str = ""


@dataclass
class Override:
    cover_line: str = ""
    standfirst: str = ""
    photo: str = ""
    lead: int | str | None = None
    season: str = ""
    story: str = ""
    adds: list[ManualAdd] = field(default_factory=list)
    source_path: str = ""
    sources: list = field(default_factory=list)

    @property
    def used(self) -> bool:
        return bool(
            self.cover_line
            or self.standfirst
            or self.photo
            or self.lead is not None
            or self.season
            or self.story
            or self.adds
        )

    @property
    def wants_photo(self) -> bool:
        return bool(self.photo)


def _candidate_paths(explicit: str | None) -> list[str]:
    """Where to look, most specific first."""
    paths: list[str] = []
    if explicit:
        paths.append(explicit)

    here = os.path.dirname(os.path.abspath(__file__))
    repo = os.path.dirname(here)
    for base in (os.getcwd(), repo):
        for name in DEFAULT_NAMES:
            paths.append(os.path.join(base, name))
    return paths


def _looks_like_path(v: str) -> bool:
    """True if a value plausibly names an image rather than being prose."""
    if not v:
        return False
    if v.isdigit():
        return True
    if v.startswith("http"):
        return True
    if " " in v or "\t" in v:
        return False
    return bool(re.search(r"\.[A-Za-z0-9]{2,5}$", v))


def _clean_photo(value: str) -> str:
    """Tidy a photo spec typed by hand."""
    v = (value or "").strip()
    v = re.split(r"\s+#", v)[0].strip()
    if len(v) >= 2 and v[0] == v[-1] and v[0] in "\"'":
        v = v[1:-1]
    v = v.replace("\\", "/").strip()
    v = re.split(r"\s{2,}|\s+(?=[^\x00-\x7F])", v)[0]
    return v.strip()


def _clean_story_path(value: str) -> str:
    """Tidy a `story:` Markdown path such as `stories/2026-12-19-tea.md`."""
    v = (value or "").strip()
    v = re.split(r"\s+#", v)[0].strip()
    if len(v) >= 2 and v[0] == v[-1] and v[0] in "\"'":
        v = v[1:-1]
    v = v.replace("\\", "/").strip()
    return v[:240]


def _parse_lead(value: str) -> int | str | None:
    """Parse `lead: 3`, `lead: 09` (add article), `lead: add`, or `lead: story`."""
    v = re.split(r"\s+#", (value or "").strip())[0].strip()
    low = v.lower()
    if low in ("add", "추가", "수동", "add1") or re.match(r"^(?:add|추가)\s*[:#]?\s*1$", low):
        return "add"
    m_add = re.match(r"^(?:add|추가)\s*[:#]?\s*(\d{1,2})$", low)
    if m_add:
        n = int(m_add.group(1))
        return f"add:{n}" if n >= 1 else "add"
    if low in ("story", "발굴", "원고", "자체"):
        return "story"
    m = re.match(r"^(\d{1,2})(?:\s*번)?\b", v)
    if not m:
        return None
    n = int(m.group(1))
    return n if n >= 1 else None


def _clean_season(value: str) -> str:
    """Tidy a `season:` tag such as `대림`, `연중`, `성탄`, `부활`, `사순`."""
    v = re.split(r"\s+#", (value or "").strip())[0].strip()
    if len(v) >= 2 and v[0] == v[-1] and v[0] in "\"'":
        v = v[1:-1].strip()
    v = re.split(r"\s{2,}", v)[0].strip()
    return v[:32]


def _parse_add(value: str) -> ManualAdd | None:
    """Parse `add: URL | 제목 | 한 줄 소개(선택) | 출처명(선택) | 카테고리(선택)`."""
    raw = (value or "").strip()
    if not raw:
        return None
    parts = [p.strip() for p in raw.split("|")]
    url = parts[0].strip() if len(parts) >= 1 else ""
    if not re.match(r"^https?://\S+$", url, re.I):
        return None
    title = parts[1].strip() if len(parts) >= 2 else ""
    if not title:
        return None
    note = parts[2].strip() if len(parts) >= 3 else ""
    source = parts[3].strip() if len(parts) >= 4 else ""
    category = parts[4].strip() if len(parts) >= 5 else ""
    return ManualAdd(
        url=url[:500],
        title=title[:140],
        note=note[:240],
        source=source[:60],
        category=category[:40],
    )


def _parse(text: str) -> Override:
    lines: list[str] = []
    photo = ""
    lead: int | str | None = None
    season = ""
    story = ""
    adds: list[ManualAdd] = []

    plain_photo = None      # value of an uncommented photo: line (may be "")
    commented = []          # values from commented photo: examples

    for raw in (text or "").splitlines():
        line = raw.strip()
        if not line:
            continue

        is_comment = line.startswith("#")
        probe = line.lstrip("#").strip() if is_comment else line
        low = probe.lower()

        if low.startswith("photo:"):
            value = _clean_photo(probe.split(":", 1)[1].strip())
            if is_comment:
                if _looks_like_path(value):
                    commented.append(value)
            elif plain_photo is None:
                plain_photo = value
            continue

        # Commented explanatory text is always ignored for lead/season/story/add/copy
        # so `# story: ...`, `# add: ...`, `# lead: 3` never fire when commented out.
        if is_comment:
            continue

        if low.startswith("lead:") or probe.startswith(("커버:", "대표:")):
            if lead is None:
                lead = _parse_lead(probe.split(":", 1)[1])
            continue

        if low.startswith("season:") or probe.startswith(("시기:", "전례:")):
            if not season:
                season = _clean_season(probe.split(":", 1)[1])
            continue

        if low.startswith("story:") or probe.startswith(("발굴:", "원고:", "기사:")):
            if not story:
                story = _clean_story_path(probe.split(":", 1)[1])
            continue

        if low.startswith("add:") or probe.startswith(("추가:", "링크:")):
            item = _parse_add(probe.split(":", 1)[1])
            if item is not None:
                adds.append(item)
            continue

        if len(lines) < 2:
            lines.append(line)

    if plain_photo is not None:
        photo = plain_photo
    elif commented:
        photo = commented[0]

    cover = lines[0] if len(lines) > 0 else ""
    stand = lines[1] if len(lines) > 1 else ""
    return Override(
        cover_line=cover[:96],
        standfirst=stand[:180],
        photo=(photo or "")[:200],
        lead=lead,
        season=season,
        story=story,
        adds=adds,
    )


def load(explicit: str | None = None) -> Override:
    """Read the override file(s), merging by field (most-specific first)."""
    merged = Override()
    sources: list[str] = []

    seen = set()
    for path in _candidate_paths(explicit):
        real = os.path.realpath(path)
        if real in seen:
            continue
        seen.add(real)
        try:
            with open(path, "r", encoding="utf-8") as fh:
                parsed = _parse(fh.read())
        except (FileNotFoundError, IsADirectoryError, PermissionError):
            continue
        except Exception:
            continue

        if not parsed.used:
            continue

        if not merged.cover_line and parsed.cover_line:
            merged.cover_line = parsed.cover_line
        if not merged.standfirst and parsed.standfirst:
            merged.standfirst = parsed.standfirst
        if not merged.photo and parsed.photo:
            merged.photo = parsed.photo
        if merged.lead is None and parsed.lead is not None:
            merged.lead = parsed.lead
        if not merged.season and parsed.season:
            merged.season = parsed.season
        if not merged.story and parsed.story:
            merged.story = parsed.story
        if not merged.adds and parsed.adds:
            merged.adds = list(parsed.adds)
        sources.append(os.path.basename(path))

    if sources:
        merged.source_path = sources[0]
        merged.sources = sources

    return merged


def write_template(path: str, cover_line: str = "", standfirst: str = "") -> bool:
    """Write a ready-to-edit cover.txt template pre-filled with generated copy."""
    body = [
        cover_line or "가을, 서두르지 않는 걸음",
        standfirst or "이번 주 여덟 편은 걷는 일과 머무는 일에 대한 기록입니다.",
        "",
        "# ─────────────────────────────────────────────────────────────",
        "# 표지 문구·사진·커버스토리·발굴 기사를 지정하는 파일입니다.",
        "#",
        "#   1번째 줄   커버라인 — `|` 를 넣은 자리에서 줄바꿈됩니다",
        "#   2번째 줄   스탠드퍼스트 — 커버라인 아래 한 줄 설명",
        "#   photo:     표지 사진 경로 (예: photo: assets/cover.jpg)",
        "#   lead:      커버스토리(01번) 지정 — 초안 번호(예: lead: 4) 또는 수동 기사(lead: add)",
        "#   story:     자체 발굴 기사(.md) 경로 (예: story: stories/2026-12-19-teahouse.md)",
        "#   add:       수동 추가 외부 기사 — URL | 제목 | 한 줄 소개(선택) | 출처(선택)",
        "#",
        "# `#` 으로 시작하는 줄은 비활성화(무시)됩니다.",
        "# 발굴 기사나 수동 추가 기사가 없는 주에는 맨 앞에 `#` 을 붙여 두세요.",
        "# ─────────────────────────────────────────────────────────────",
    ]
    try:
        with open(path, "w", encoding="utf-8") as fh:
            fh.write("\n".join(body) + "\n")
        return True
    except Exception:
        return False
