"""Original Markdown story hosting & manual external article helpers for LIFE &.

Usage in `cover.txt`:
    story: stories/2026-12-19-teahouse.md
    add: https://example.com/article | 기사 제목 | 한 줄 소개 | 출처명

When `story:` points to a Markdown file with frontmatter (`--- ... ---`),
this module:
1. Parses the metadata (`title`, `subtitle`, `author`, `category`, `photo`,
   `date`, `position`) and Markdown body.
2. Renders a standalone responsive HTML article page matching LIFE &'s visual
   identity (`#F7F4EE` paper, `#EAE4D8` desk, `#9E4A34` terracotta brick) into
   `news_output/stories/<slug>.html`, copying any local hero/inline images into
   `news_output/stories/img/`.
3. Builds an `Article` object labeled `LIFE & ORIGINAL` so the story slots
   cleanly into the email and reader magazine without altering downstream code.
"""

from __future__ import annotations

import hashlib
import html
import os
import re
import shutil
from dataclasses import dataclass
from datetime import date, datetime
from urllib.parse import urlparse

from .collect import Article
from .override import ManualAdd

_WEEKDAYS_KR = ("월", "화", "수", "목", "금", "토", "일")
_IMAGE_EXTS = (".jpg", ".jpeg", ".png", ".webp", ".gif")

_CATEGORY_TO_TOPIC: dict[str, str] = {
    # LIFESTYLE bucket
    "생활": "life",
    "살림": "life",
    "생활·살림": "life",
    "생활상식": "life",
    "라이프": "life",
    "라이프스타일": "life",
    "집": "life",
    "life": "life",
    "lifestyle": "life",
    "음식": "food",
    "식문화": "food",
    "미식": "food",
    "요리": "food",
    "집밥": "food",
    "차": "food",
    "커피": "food",
    "food": "food",
    "수면": "sleep",
    "휴식": "sleep",
    "sleep": "sleep",
    "운동": "move",
    "걷기": "move",
    "몸의 움직임": "move",
    "러닝": "move",
    "move": "move",
    "마음": "mind",
    "명상": "mind",
    "생각": "mind",
    "에세이": "mind",
    "인터뷰": "mind",
    "사람": "mind",
    "mind": "mind",
    "건강": "health",
    "health": "health",
    "피부": "skin",
    "skin": "skin",
    # LEISURE & TRAVEL bucket
    "문화": "culture",
    "영화": "culture",
    "문화·영화": "culture",
    "전시": "culture",
    "공연": "culture",
    "책": "culture",
    "독서": "culture",
    "음악": "culture",
    "드라마": "culture",
    "culture": "culture",
    "여행": "travel",
    "국내 여행": "travel",
    "국내여행": "travel",
    "산책": "travel",
    "공간": "travel",
    "동네": "travel",
    "travel": "travel",
    "leisure": "travel",
    # SHORT READS bucket
    "기타": "other",
    "단신": "other",
    "메모": "other",
    "other": "other",
}

_TITLE_TOPIC_RULES: tuple[tuple[str, str], ...] = (
    ("food", r"집밥|홈파티|요리|레시피|식단|식문화|맛집|반찬|제철|김장|커피|찻집|뱅쇼|디저트|빵집"),
    ("culture", r"영화|드라마|전시|공연|뮤지컬|오페라|소설|책방|서점|독서|음반|감독|개봉|듄"),
    ("move", r"걷기|만보|천보|러닝|달리기|등산|트레킹|운동|스트레칭|근력|낙상|자전거"),
    ("sleep", r"수면|불면|꿀잠|낮잠|휴식"),
    ("mind", r"명상|마음챙김|번아웃|우울|불안|치유|심리"),
    ("health", r"기침|기관지|동상|혈압|혈당|면역|비타민|병원|질환|건강"),
    ("life", r"보일러|난방|난방비|청소|정리|세탁|가습|환기|반려식물|살림|절약|전기세|생활비|꿀팁|보관"),
    ("travel", r"여행|섬|기차|호텔|펜션|캠핑|나들이|마실|산책로|출사"),
)


def infer_topic_from_text(text: str, default: str = "life") -> str:
    """Infer a sensible LIFE & sub-category topic from Korean title/summary text."""
    s = (text or "").strip()
    if not s:
        return default
    for topic, pat in _TITLE_TOPIC_RULES:
        if re.search(pat, s, re.I):
            return topic
    return default


def resolve_topic_tag(tag: str) -> str | None:
    """Map an explicit bracket tag like `[문화]` or `[식문화]` to a topic code."""
    raw = (tag or "").strip().lower()
    if not raw:
        return None
    if raw in _CATEGORY_TO_TOPIC:
        return _CATEGORY_TO_TOPIC[raw]
    for k, v in _CATEGORY_TO_TOPIC.items():
        if k in raw:
            return v
    return None


@dataclass
class Story:
    slug: str
    title: str
    subtitle: str = ""
    author: str = "LIFE & 편집실"
    category: str = "라이프"
    topic: str = "mind"
    photo: str = ""
    photo_caption: str = ""
    date_str: str = ""
    position: str = "lead"   # "lead" (default, 01) or "list" / "end"
    body_md: str = ""
    source_path: str = ""


def _esc(s: str) -> str:
    return html.escape(s or "", quote=True)


def _repo_root() -> str:
    here = os.path.dirname(os.path.abspath(__file__))
    return os.path.dirname(here)


def _map_category_to_topic(category: str, default: str = "mind") -> str:
    raw = (category or "").strip().lower()
    if not raw:
        return default
    if raw in _CATEGORY_TO_TOPIC:
        return _CATEGORY_TO_TOPIC[raw]
    for k, v in _CATEGORY_TO_TOPIC.items():
        if k in raw:
            return v
    return default


def _make_slug(path: str) -> str:
    stem = os.path.splitext(os.path.basename(path))[0].strip().lower()
    slug = re.sub(r"[^a-z0-9_-]+", "-", stem).strip("-_")
    if len(slug) >= 3:
        return slug[:80]
    digest = hashlib.sha1(os.path.basename(path).encode("utf-8")).hexdigest()[:10]
    return f"story-{digest}"


def _resolve_story_file(spec: str) -> str | None:
    clean = (spec or "").strip().replace("\\", "/")
    if not clean:
        return None
    roots = [os.getcwd(), _repo_root()]
    candidates: list[str] = []
    for root in roots:
        candidates.append(os.path.join(root, clean))
        if "/" not in clean:
            candidates.append(os.path.join(root, "stories", clean))
            if not clean.lower().endswith(".md"):
                candidates.append(os.path.join(root, "stories", clean + ".md"))
        elif not clean.lower().endswith(".md"):
            candidates.append(os.path.join(root, clean + ".md"))

    for cand in candidates:
        if os.path.isfile(cand):
            return cand
    return None


def _resolve_image_file(spec: str, story_dir: str = "") -> str | None:
    """Locate a local image referenced by frontmatter or Markdown body."""
    clean = (spec or "").strip().replace("\\", "/")
    if not clean or re.match(r"^https?://", clean, re.I):
        return None

    roots = [d for d in (os.getcwd(), _repo_root(), story_dir) if d]
    candidates: list[str] = []
    for root in roots:
        candidates.append(os.path.join(root, clean))
        candidates.append(os.path.join(root, "assets", os.path.basename(clean)))
        candidates.append(os.path.join(root, "stories", clean))

    for cand in candidates:
        if os.path.isfile(cand):
            return cand

    # Extension-agnostic fallback (.jpg <-> .png <-> .webp)
    for cand in candidates:
        stem, _ = os.path.splitext(cand)
        for ext in _IMAGE_EXTS:
            alt = stem + ext
            if os.path.isfile(alt):
                return alt
    return None


def _split_frontmatter(raw: str) -> tuple[dict[str, str], str]:
    text = (raw or "").lstrip("\ufeff")
    m = re.match(r"^---\s*\r?\n(.*?)\r?\n---\s*(?:\r?\n|$)", text, re.S)
    if not m:
        return {}, text.strip()
    meta_block = m.group(1)
    body = text[m.end() :].strip()
    meta: dict[str, str] = {}
    for ln in meta_block.splitlines():
        s = ln.strip()
        if not s or s.startswith("#") or ":" not in s:
            continue
        k, v = s.split(":", 1)
        k = k.strip().lower()
        v = v.strip()
        if len(v) >= 2 and v[0] == v[-1] and v[0] in "\"'":
            v = v[1:-1].strip()
        meta[k] = v
    return meta, body


def load_story(spec: str) -> Story | None:
    """Load and parse a Markdown story file. Returns None if not found."""
    fp = _resolve_story_file(spec)
    if not fp:
        return None
    try:
        raw = open(fp, "r", encoding="utf-8").read()
    except Exception:
        return None

    meta, body = _split_frontmatter(raw)

    def pick(*keys: str, default: str = "") -> str:
        for k in keys:
            val = (meta.get(k) or "").strip()
            if val:
                return val
        return default

    title = pick("title", "제목")
    if not title:
        m_h1 = re.match(r"^#\s+(.+?)\s*(?:\r?\n|$)", body)
        if m_h1:
            title = m_h1.group(1).strip()
            body = body[m_h1.end() :].lstrip()
        else:
            title = os.path.splitext(os.path.basename(fp))[0]

    subtitle = pick("subtitle", "standfirst", "summary", "부제", "요약")
    author = pick("author", "byline", "글쓴이", "필자", default="LIFE & 편집실")
    category = pick("category", "section", "카테고리", "분류", default="라이프")
    photo = pick("photo", "cover", "image", "사진")
    photo_caption = pick("photo_caption", "caption", "사진설명", "캡션")
    date_str = pick("date", "날짜")
    pos_raw = pick("position", "위치", default="lead").lower()
    if pos_raw in ("end", "bottom", "마지막", "하단"):
        position = "end"
    elif pos_raw in ("list", "normal", "일반"):
        position = "list"
    else:
        position = "lead"

    return Story(
        slug=_make_slug(fp),
        title=title,
        subtitle=subtitle,
        author=author,
        category=category,
        topic=_map_category_to_topic(category, default="mind"),
        photo=photo,
        photo_caption=photo_caption,
        date_str=date_str,
        position=position,
        body_md=body,
        source_path=fp,
    )


def _safe_href(url: str) -> str:
    u = (url or "").strip()
    if re.match(r"^(https?://|mailto:|/|#|\.\./)", u, re.I):
        return u
    return ""


def _render_inline(text: str) -> str:
    """Render inline Markdown (links, code, bold, italic) safely."""
    tokens: list[str] = []

    def stash(html_frag: str) -> str:
        idx = len(tokens)
        tokens.append(html_frag)
        return f"\x00TOK{idx}\x00"

    # Inline code first so characters inside backticks aren't parsed.
    def repl_code(m: re.Match) -> str:
        return stash(f"<code>{_esc(m.group(1))}</code>")

    s = re.sub(r"`([^`]+)`", repl_code, text)

    # Links: [label](url)
    def repl_link(m: re.Match) -> str:
        label = _esc(m.group(1).strip())
        href = _safe_href(m.group(2))
        if not href:
            return stash(label)
        return stash(
            f'<a href="{_esc(href)}" target="_blank" rel="noopener noreferrer">{label}</a>'
        )

    s = re.sub(r"\[([^\]]+)\]\(([^)]+)\)", repl_link, s)

    # Escape remaining text before bold/italic transforms.
    s = _esc(s)
    s = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", s)
    s = re.sub(r"(?<!\*)\*([^*]+?)\*(?!\*)", r"<em>\1</em>", s)

    for idx, frag in enumerate(tokens):
        s = s.replace(f"\x00TOK{idx}\x00", frag)
    return s


def markdown_to_html(md: str, image_resolver=None) -> str:
    """Convert editor-friendly Markdown into clean semantic article HTML."""
    lines = (md or "").replace("\r\n", "\n").split("\n")
    out: list[str] = []
    i = 0
    n = len(lines)

    while i < n:
        line = lines[i]
        stripped = line.strip()

        if not stripped:
            i += 1
            continue

        # Horizontal rule
        if re.match(r"^(?:[-*_]\s*){3,}$", stripped):
            out.append('<hr class="story-divider">')
            i += 1
            continue

        # Headings (h2 / h3)
        m_h = re.match(r"^(#{1,3})\s+(.+)$", stripped)
        if m_h:
            lvl = min(3, max(2, len(m_h.group(1))))
            out.append(f"<h{lvl}>{_render_inline(m_h.group(2).strip())}</h{lvl}>")
            i += 1
            continue

        # Standalone image line: ![caption](path)
        m_img = re.match(r"^!\[([^\]]*)\]\(([^)]+)\)\s*$", stripped)
        if m_img:
            alt = m_img.group(1).strip()
            raw_src = m_img.group(2).strip()
            src = image_resolver(raw_src) if image_resolver else raw_src
            if src:
                cap = f"<figcaption>{_esc(alt)}</figcaption>" if alt else ""
                out.append(
                    f'<figure class="story-figure">'
                    f'<img src="{_esc(src)}" alt="{_esc(alt)}" loading="lazy">'
                    f"{cap}</figure>"
                )
            i += 1
            continue

        # Blockquote (group consecutive > lines)
        if stripped.startswith(">"):
            q_lines: list[str] = []
            while i < n and lines[i].strip().startswith(">"):
                q_lines.append(lines[i].strip().lstrip(">").strip())
                i += 1
            q_html = "<br>".join(_render_inline(x) for x in q_lines if x)
            if q_html:
                out.append(f"<blockquote><p>{q_html}</p></blockquote>")
            continue

        # Unordered list
        if re.match(r"^[-*]\s+\S", stripped):
            items: list[str] = []
            while i < n and re.match(r"^[-*]\s+\S", lines[i].strip()):
                items.append(re.sub(r"^[-*]\s+", "", lines[i].strip()))
                i += 1
            li = "".join(f"<li>{_render_inline(x)}</li>" for x in items)
            out.append(f"<ul>{li}</ul>")
            continue

        # Ordered list
        if re.match(r"^\d+[.)]\s+\S", stripped):
            items = []
            while i < n and re.match(r"^\d+[.)]\s+\S", lines[i].strip()):
                items.append(re.sub(r"^\d+[.)]\s+", "", lines[i].strip()))
                i += 1
            li = "".join(f"<li>{_render_inline(x)}</li>" for x in items)
            out.append(f"<ol>{li}</ol>")
            continue

        # Paragraph (collect consecutive plain lines)
        p_lines: list[str] = []
        while i < n:
            cur = lines[i].strip()
            if (
                not cur
                or re.match(r"^(#{1,3})\s+", cur)
                or re.match(r"^!\[[^\]]*\]\([^)]+\)\s*$", cur)
                or cur.startswith(">")
                or re.match(r"^[-*]\s+\S", cur)
                or re.match(r"^\d+[.)]\s+\S", cur)
                or re.match(r"^(?:[-*_]\s*){3,}$", cur)
            ):
                break
            p_lines.append(cur)
            i += 1
        if p_lines:
            p_html = "<br>".join(_render_inline(x) for x in p_lines)
            out.append(f"<p>{p_html}</p>")

    return "\n        ".join(out)


def _plain_excerpt(md: str, limit: int = 360) -> str:
    txt = re.sub(r"!\[[^\]]*\]\([^)]+\)", " ", md or "")
    txt = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", txt)
    txt = re.sub(r"[#>*_`~-]+", " ", txt)
    txt = re.sub(r"\s+", " ", txt).strip()
    return txt[:limit]


def render_story_page(
    story: Story,
    issue_no: int,
    issue_date: date | datetime,
    out_stories_dir: str,
    back_href: str = "../index.html",
) -> str:
    """Render standalone LIFE & original article HTML and copy its local images."""
    os.makedirs(out_stories_dir, exist_ok=True)
    img_out_dir = os.path.join(out_stories_dir, "img")
    story_dir = os.path.dirname(story.source_path) if story.source_path else ""

    def copy_asset(spec: str) -> str:
        s = (spec or "").strip()
        if not s:
            return ""
        if re.match(r"^https?://", s, re.I):
            return s
        src_path = _resolve_image_file(s, story_dir=story_dir)
        if not src_path:
            return ""
        os.makedirs(img_out_dir, exist_ok=True)
        base_name = os.path.basename(src_path)
        safe_name = re.sub(r"[^A-Za-z0-9._-]+", "-", f"{story.slug}-{base_name}").strip("-")
        dst = os.path.join(img_out_dir, safe_name)
        shutil.copy2(src_path, dst)
        return f"img/{safe_name}"

    hero_src = copy_asset(story.photo)
    body_html = markdown_to_html(story.body_md, image_resolver=copy_asset)

    date_kr = story.date_str or f"{issue_date.year}. {issue_date.month:02d}. {issue_date.day:02d}"
    wd_kr = _WEEKDAYS_KR[issue_date.weekday()]
    date_line = f"{date_kr} ({wd_kr})" if not story.date_str else date_kr

    hero_block = ""
    if hero_src:
        cap_html = f"<figcaption>{_esc(story.photo_caption)}</figcaption>" if story.photo_caption else ""
        hero_block = f"""
      <figure class="story-hero">
        <img src="{_esc(hero_src)}" alt="{_esc(story.title)}" loading="eager">
        {cap_html}
      </figure>"""

    sub_block = f'<p class="story-subtitle">{_esc(story.subtitle)}</p>' if story.subtitle else ""

    page = f"""<!DOCTYPE html>
<html lang="ko">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="story-title" content="{_esc(story.title)}">
<meta name="story-no" content="No. {issue_no:02d}">
<meta name="story-date" content="{_esc(date_kr)}">
<title>{_esc(story.title)} — LIFE &amp; ORIGINAL</title>
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Cormorant+Garamond:ital,wght@0,500;0,600;1,500;1,600&family=IBM+Plex+Mono:wght@400;500&family=Noto+Sans+KR:wght@400;500;700&family=Noto+Serif+KR:wght@400;600;700&display=swap" rel="stylesheet">
<style>
  :root {{
    --desk: #EAE4D8;
    --paper: #F7F4EE;
    --surface: #EFEAE0;
    --ink: #171614;
    --body: #3A352F;
    --muted: #766F64;
    --rule: #D8D1C4;
    --accent: #9E4A34;
    --display: 'Cormorant Garamond', Georgia, serif;
    --serif: 'Noto Serif KR', 'NanumMyeongjo', 'AppleMyungjo', 'Apple SD Gothic Neo', 'Malgun Gothic', Georgia, serif;
    --sans: 'Noto Sans KR', 'Apple SD Gothic Neo', 'Malgun Gothic', sans-serif;
    --mono: 'IBM Plex Mono', 'SFMono-Regular', Consolas, 'Noto Sans KR', 'Apple SD Gothic Neo', 'Malgun Gothic', monospace;
  }}
  * {{ box-sizing: border-box; }}
  html {{ scroll-behavior: smooth; }}
  body {{
    margin: 0;
    background: var(--desk);
    color: var(--ink);
    font-family: var(--sans);
    -webkit-font-smoothing: antialiased;
    word-break: keep-all;
    overflow-wrap: break-word;
  }}
  a {{ color: var(--accent); text-decoration: none; }}
  a:hover {{ text-decoration: underline; }}

  .sheet {{
    max-width: 820px;
    margin: 28px auto 64px;
    background: var(--paper);
    box-shadow: 0 1px 0 rgba(23,22,20,.06), 0 18px 46px rgba(23,22,20,.08);
  }}
  .inner {{ padding: 28px 54px 56px; }}

  .folio {{
    display: flex;
    justify-content: space-between;
    align-items: center;
    gap: 12px;
    padding: 12px 0;
    border-top: 2px solid var(--ink);
    border-bottom: 1px solid var(--rule);
    font-family: var(--mono);
    font-size: 10.5px;
    letter-spacing: 0.14em;
    text-transform: uppercase;
    color: var(--muted);
  }}
  .folio a {{ color: var(--ink); font-weight: 500; }}
  .folio .mid {{ color: var(--accent); font-weight: 500; }}

  .story-head {{
    max-width: 640px;
    margin: 34px auto 26px;
    text-align: left;
  }}
  .story-eyebrow {{
    font-family: var(--mono);
    font-size: 11px;
    letter-spacing: 0.18em;
    text-transform: uppercase;
    color: var(--accent);
    margin-bottom: 14px;
  }}
  .story-title {{
    margin: 0;
    font-family: var(--serif);
    font-weight: 700;
    font-size: clamp(27px, 4.2vw, 38px);
    line-height: 1.32;
    letter-spacing: -0.025em;
    color: var(--ink);
  }}
  .story-subtitle {{
    margin: 16px 0 0;
    font-family: var(--serif);
    font-size: 17px;
    line-height: 1.72;
    color: var(--body);
  }}
  .story-byline {{
    margin-top: 22px;
    padding-top: 14px;
    border-top: 1px solid var(--rule);
    display: flex;
    justify-content: space-between;
    flex-wrap: wrap;
    gap: 8px 18px;
    font-family: var(--mono);
    font-size: 11px;
    letter-spacing: 0.08em;
    color: var(--muted);
  }}
  .story-byline strong {{ color: var(--ink); font-weight: 500; }}

  .story-hero {{
    margin: 26px 0 34px;
  }}
  .story-hero img {{
    display: block;
    width: 100%;
    max-height: 520px;
    object-fit: cover;
    background: #1C1917;
  }}
  .story-hero figcaption,
  .story-figure figcaption {{
    margin-top: 9px;
    font-size: 12.5px;
    line-height: 1.5;
    color: var(--muted);
  }}

  .story-body {{
    max-width: 640px;
    margin: 0 auto;
    font-size: 16.5px;
    line-height: 1.92;
    color: var(--body);
  }}
  .story-body p {{
    margin: 0 0 20px;
  }}
  .story-body h2 {{
    margin: 38px 0 14px;
    font-family: var(--serif);
    font-weight: 700;
    font-size: 22px;
    line-height: 1.4;
    letter-spacing: -0.02em;
    color: var(--ink);
  }}
  .story-body h3 {{
    margin: 28px 0 10px;
    font-family: var(--serif);
    font-weight: 600;
    font-size: 18.5px;
    line-height: 1.45;
    color: var(--ink);
  }}
  .story-body blockquote {{
    margin: 26px 0;
    padding: 14px 20px;
    border-left: 3px solid var(--accent);
    background: var(--surface);
    font-family: var(--serif);
    font-size: 16px;
    line-height: 1.82;
    color: var(--ink);
  }}
  .story-body blockquote p {{ margin: 0; }}
  .story-body ul, .story-body ol {{
    margin: 0 0 22px;
    padding-left: 22px;
  }}
  .story-body li {{ margin-bottom: 8px; }}
  .story-body code {{
    font-family: var(--mono);
    font-size: 0.88em;
    padding: 2px 6px;
    background: var(--surface);
    border-radius: 3px;
  }}
  .story-figure {{
    margin: 28px 0;
  }}
  .story-figure img {{
    display: block;
    width: 100%;
    height: auto;
    background: var(--surface);
  }}
  .story-divider {{
    border: 0;
    border-top: 1px solid var(--rule);
    margin: 32px auto;
    width: 64px;
  }}

  .story-foot {{
    max-width: 640px;
    margin: 44px auto 0;
    padding-top: 22px;
    border-top: 2px solid var(--ink);
    display: flex;
    justify-content: space-between;
    align-items: center;
    flex-wrap: wrap;
    gap: 14px;
    font-size: 13px;
    color: var(--muted);
  }}
  .story-foot .brand {{
    font-family: var(--display);
    font-size: 20px;
    color: var(--ink);
    letter-spacing: 0.04em;
  }}
  .story-foot .brand em {{
    font-style: italic;
    color: var(--accent);
  }}
  .back-btn {{
    display: inline-block;
    padding: 10px 18px;
    background: var(--ink);
    color: var(--paper) !important;
    font-size: 12.5px;
    font-weight: 500;
    letter-spacing: 0.06em;
    text-decoration: none !important;
  }}
  .back-btn:hover {{ background: var(--accent); }}

  @media (max-width: 680px) {{
    .sheet {{ margin: 0 auto 24px; }}
    .inner {{ padding: 18px 20px 38px; }}
    .story-head {{ margin: 24px auto 20px; }}
    .story-body {{ font-size: 15.8px; line-height: 1.88; }}
  }}
</style>
</head>
<body>
  <article class="sheet">
    <div class="inner">
      <nav class="folio" aria-label="기사 내비게이션">
        <a href="{_esc(back_href)}">&larr; 가판대</a>
        <span class="mid">LIFE &amp; ORIGINAL &middot; NO. {issue_no:02d}</span>
        <span>{_esc(date_kr)}</span>
      </nav>

      <header class="story-head">
        <div class="story-eyebrow">LIFE &amp; ORIGINAL &middot; {_esc(story.category)}</div>
        <h1 class="story-title">{_esc(story.title)}</h1>
        {sub_block}
        <div class="story-byline">
          <span>글 <strong>{_esc(story.author)}</strong></span>
          <span>{_esc(date_line)}</span>
        </div>
      </header>
{hero_block}
      <div class="story-body">
        {body_html}
      </div>

      <footer class="story-foot">
        <div>
          <div class="brand">LIFE <em>&amp;</em></div>
          <div>WEEKEND PAPERS &middot; ORIGINAL STORY</div>
        </div>
        <a class="back-btn" href="{_esc(back_href)}">&larr; 가판대로 돌아가기</a>
      </footer>
    </div>
  </article>
</body>
</html>
"""
    out_path = os.path.join(out_stories_dir, f"{story.slug}.html")
    with open(out_path, "w", encoding="utf-8") as fh:
        fh.write(page)
    return out_path


def build_story_article(story: Story, story_url: str) -> Article:
    """Wrap a Story as an Article object for email & reader magazine rendering."""
    excerpt = story.subtitle or _plain_excerpt(story.body_md, limit=180)
    return Article(
        title=story.title,
        link=story_url,
        source_name="LIFE & ORIGINAL",
        source_key="original",
        source_kind="original",
        base_score=100,
        summary_raw=excerpt,
        body=_plain_excerpt(story.body_md, limit=600),
        source_domain="",
        topic=story.topic,
        tone_score=100,
        tone_verdict="original",
        digest_note=story.subtitle,
        korean_title=story.title,
    )


def build_manual_add_article(add: ManualAdd) -> Article:
    """Wrap a `cover.txt` `add:` entry as an Article object."""
    parsed = urlparse(add.url)
    host = (parsed.netloc or "").lower()
    for prefix in ("www.", "m.", "mobile."):
        if host.startswith(prefix):
            host = host[len(prefix) :]
    # If the editor specified an explicit source label, leave source_domain empty
    # so render_email._format_source displays that label verbatim.
    source_domain = "" if add.source else host
    source_name = add.source or host or "외부 기사"
    if add.category:
        topic = _map_category_to_topic(add.category, default="life")
    else:
        topic = infer_topic_from_text(f"{add.title} {add.note}", default="life")
    return Article(
        title=add.title,
        link=add.url,
        source_name=source_name,
        source_key="manual_add",
        source_kind="manual",
        base_score=90,
        summary_raw=add.note,
        body=add.note,
        source_domain=source_domain,
        topic=topic,
        tone_score=90,
        tone_verdict="manual",
        digest_note=add.note,
        korean_title=add.title,
    )
