"""해외 유수 언론 주말판 자동 수집·선별·한국어 번역 요약 모듈 (LIFE &).

유료 장벽(페이월)이 없고 공식 RSS가 안정적인 4개 매체에서 매주 가장
LIFE & 주말 매거진 톤에 어울리는 기사 1편을 자동 선별하고,
Gemini API(GEMINI_API_KEY)로 자연스러운 한국어 제목과 2줄 요약을 생성한다.

포함 매체 (무료 열람 가능):
  - The Guardian (Life & Style, Travel)
  - BBC (Travel, Culture, Future, Health)
  - NPR (Life Kit)
  - Aeon (Essays)
"""

from __future__ import annotations

import email.utils
import html
import json
import os
import re
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone

KST = timezone(timedelta(hours=9))
USER_AGENT = "LIFE-Weekend-Digest/1.0 (+https://iam10chung-cloud.github.io/life-weekend-digest/)"

# (outlet_key, outlet_label, domain, feed_urls)
WORLD_OUTLETS: tuple[tuple[str, str, str, tuple[str, ...]], ...] = (
    (
        "guardian",
        "The Guardian",
        "theguardian.com",
        (
            "https://www.theguardian.com/lifeandstyle/rss",
            "https://www.theguardian.com/travel/rss",
        ),
    ),
    (
        "bbc",
        "BBC",
        "bbc.com",
        (
            "https://www.bbc.com/travel/feed.rss",
            "https://www.bbc.com/culture/feed.rss",
            "https://www.bbc.com/future/feed.rss",
            "https://feeds.bbci.co.uk/news/health/rss.xml",
        ),
    ),
    (
        "npr",
        "NPR Life Kit",
        "npr.org",
        (
            "https://feeds.npr.org/676529561/rss.xml",
            "https://feeds.npr.org/510338/podcast.xml",
        ),
    ),
    (
        "aeon",
        "Aeon",
        "aeon.co",
        (
            "https://aeon.co/essays/feed.rss",
            "https://aeon.co/feed.rss",
        ),
    ),
)

# 속보·정치·분쟁·스포츠 결과·퀴즈 등 주말 라이프스타일 매거진에 맞지 않는 항목 제외
_HARD_NEWS_RE = re.compile(
    r"\b(?:"
    r"crossword|quiz|sudoku|wordwheel|live\s*blog|breaking|obituary|"
    r"trump|biden|starmer|parliament|senate|congress|election|tariff|sanction|"
    r"war\b|airstrike|missile|ceasefire|hostage|murder|shooting|arrested|"
    r"premier\s*league|champions\s*league|nfl|nba|mlb|scoreline|transfer\s*window|"
    r"podcast\s*episode|listen\s*now|subscribe\s*to"
    r")\b",
    re.I,
)

_GEMINI_FALLBACK_MODELS: tuple[str, ...] = (
    "gemini-2.5-flash",
    "gemini-2.5-flash-lite",
    "gemini-3.0-flash",
)


def _strip_html(raw: str) -> str:
    txt = html.unescape(raw or "")
    txt = re.sub(r"<[^>]+>", " ", txt)
    txt = re.sub(r"\s+", " ", txt).strip()
    return txt


def _parse_pubdate(raw: str) -> datetime | None:
    if not raw:
        return None
    raw = raw.strip()
    try:
        dt = email.utils.parsedate_to_datetime(raw)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.astimezone(KST)
    except Exception:
        pass
    try:
        iso = raw.replace("Z", "+00:00")
        dt = datetime.fromisoformat(iso)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.astimezone(KST)
    except Exception:
        return None


def _local_tag(tag: str) -> str:
    return tag.rsplit("}", 1)[-1].lower() if "}" in tag else tag.lower()


def _fetch_rss_items(url: str, timeout: int = 12) -> list[dict]:
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        data = resp.read()
    root = ET.fromstring(data)
    items: list[dict] = []

    # RSS 2.0 <item> or Atom <entry>
    for elem in root.iter():
        ltag = _local_tag(elem.tag)
        if ltag not in ("item", "entry"):
            continue
        title = ""
        link = ""
        summary = ""
        pub = None
        for child in elem:
            ctag = _local_tag(child.tag)
            text = (child.text or "").strip()
            if ctag == "title" and not title:
                title = _strip_html(text)
            elif ctag == "link" and not link:
                href = (child.attrib.get("href") or "").strip()
                link = href or text
            elif ctag in ("description", "summary", "encoded") and not summary:
                summary = _strip_html(text)
            elif ctag in ("pubdate", "published", "updated", "date") and pub is None:
                pub = _parse_pubdate(text)
        if title and link and link.startswith("http"):
            items.append({
                "title": title,
                "link": link,
                "summary": summary[:450],
                "published": pub,
            })
    return items


def _is_seen(hist, link: str, title: str) -> bool:
    if hist is None:
        return False
    for method in ("is_seen", "seen", "has_url", "contains"):
        fn = getattr(hist, method, None)
        if callable(fn):
            try:
                if fn(link):
                    return True
            except TypeError:
                try:
                    if fn(link, title):
                        return True
                except Exception:
                    pass
    urls = getattr(hist, "urls", None) or getattr(hist, "seen_urls", None)
    if isinstance(urls, (set, list, tuple, dict)) and link in urls:
        return True
    return False


def collect_world_candidates(
    hist=None,
    max_age_days: int = 21,
    per_outlet: int = 3,
    quiet: bool = False,
) -> list[dict]:
    """4개 외신에서 최근 주말판 후보(최대 12건)를 수집한다."""
    now = datetime.now(KST)
    cutoff = now - timedelta(days=max_age_days)

    # 주차별로 매체 순서를 순환해 4곳이 고르게 노출되도록 한다.
    week_idx = now.isocalendar().week % len(WORLD_OUTLETS)
    ordered = WORLD_OUTLETS[week_idx:] + WORLD_OUTLETS[:week_idx]

    candidates: list[dict] = []
    seen_links: set[str] = set()

    for outlet_key, outlet_label, domain, feeds in ordered:
        picked_here: list[dict] = []
        for feed_url in feeds:
            if len(picked_here) >= per_outlet:
                break
            try:
                raw_items = _fetch_rss_items(feed_url)
            except Exception as exc:
                if not quiet:
                    print(f"  [해외주말판] 피드 생략 ({outlet_label}): {exc}", flush=True)
                continue
            for it in raw_items:
                if len(picked_here) >= per_outlet:
                    break
                link = it["link"]
                title = it["title"]
                if link in seen_links or _is_seen(hist, link, title):
                    continue
                if it["published"] and it["published"] < cutoff:
                    continue
                if len(title) < 18 or _HARD_NEWS_RE.search(title):
                    continue
                if "/live/" in link or "/video/" in link or "/audio/" in link:
                    continue
                seen_links.add(link)
                picked_here.append({
                    "outlet_key": outlet_key,
                    "outlet_label": outlet_label,
                    "domain": domain,
                    "title": title,
                    "link": link,
                    "summary": it["summary"],
                    "published": it["published"],
                })
        candidates.extend(picked_here)

    return candidates


def _extract_json_obj(text: str) -> dict | None:
    cleaned = re.sub(r"^```(?:json)?\s*|\s*```$", "", (text or "").strip(), flags=re.S).strip()
    if not cleaned:
        return None
    try:
        obj = json.loads(cleaned)
        if isinstance(obj, dict):
            return obj
    except Exception:
        pass
    decoder = json.JSONDecoder()
    for m in re.finditer(r"\{", cleaned):
        try:
            obj, _ = decoder.raw_decode(cleaned[m.start():])
            if isinstance(obj, dict) and ("korean_title" in obj or "index" in obj):
                return obj
        except Exception:
            continue
    return None


def _discover_flash_models(api_key: str, timeout: int = 12) -> list[str]:
    """API 키에서 실제로 호출 가능한 최신 Gemini Flash 모델 목록을 동적으로 조회한다."""
    url = f"https://generativelanguage.googleapis.com/v1beta/models?key={urllib.parse.quote(api_key)}"
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            data = json.loads(resp.read().decode("utf-8", errors="replace"))
    except Exception:
        return list(_GEMINI_FALLBACK_MODELS)

    bad_tokens = ("tts", "image", "audio", "embedding", "live", "veo", "imagen", "robotics", "computer-use")
    stable: list[tuple[tuple[int, int], int, str]] = []
    preview: list[tuple[tuple[int, int], int, str]] = []

    for m in data.get("models") or []:
        methods = m.get("supportedGenerationMethods") or []
        if "generateContent" not in methods:
            continue
        raw_name = str(m.get("name") or "")
        name = raw_name.split("/", 1)[-1] if "/" in raw_name else raw_name
        low = name.lower()
        if "gemini" not in low or "flash" not in low:
            continue
        if any(bt in low for bt in bad_tokens):
            continue
        ver_m = re.search(r"gemini-(\d+)(?:\.(\d+))?", low)
        ver = (int(ver_m.group(1)), int(ver_m.group(2) or 0)) if ver_m else (0, 0)
        is_lite = 1 if "lite" in low else 0
        # stable(non-preview/non-exp) 우선, 최신 버전 우선, 일반 flash 우선
        if "preview" in low or "exp" in low or "thinking" in low:
            preview.append((ver, -is_lite, name))
        else:
            stable.append((ver, -is_lite, name))

    stable.sort(key=lambda x: (x[0], x[1]), reverse=True)
    preview.sort(key=lambda x: (x[0], x[1]), reverse=True)
    ordered = [x[2] for x in stable] + [x[2] for x in preview]
    for fb in _GEMINI_FALLBACK_MODELS:
        if fb not in ordered:
            ordered.append(fb)
    return ordered[:6]


def _call_gemini_json(
    prompt: str,
    api_key: str,
    timeout: int = 30,
    quiet: bool = False,
) -> dict | None:
    models = _discover_flash_models(api_key)
    last_err = ""
    for model in models:
        payload = json.dumps({
            "contents": [{"parts": [{"text": prompt}]}],
            "generationConfig": {
                "temperature": 0.4,
                "maxOutputTokens": 2048,
            },
        }).encode("utf-8")

        url = (
            f"https://generativelanguage.googleapis.com/v1beta/models/"
            f"{model}:generateContent?key={urllib.parse.quote(api_key)}"
        )
        req = urllib.request.Request(
            url,
            data=payload,
            headers={"Content-Type": "application/json", "User-Agent": USER_AGENT},
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                body = json.loads(resp.read().decode("utf-8", errors="replace"))
        except urllib.error.HTTPError as exc:
            err_body = ""
            try:
                err_body = exc.read().decode("utf-8", errors="replace")[:200]
            except Exception:
                pass
            last_err = f"{model} HTTP {exc.code}: {err_body}"
            if exc.code in (400, 404, 429, 503):
                continue
            raise
        except Exception as exc:
            last_err = f"{model} {type(exc).__name__}: {exc}"
            continue

        cands = body.get("candidates") or []
        if not cands:
            last_err = f"{model} empty candidates: {str(body)[:160]}"
            continue
        parts = ((cands[0].get("content") or {}).get("parts")) or []
        # thinking 파트는 제외하고 실제 응답 텍스트만 추출한다.
        non_thought = [p.get("text", "") for p in parts if not p.get("thought") and p.get("text")]
        text = "".join(non_thought).strip() or "".join(p.get("text", "") for p in parts).strip()
        obj = _extract_json_obj(text)
        if obj is not None:
            return obj
        last_err = f"{model} non-JSON text: {text[:160]}"

    if last_err and not quiet:
        print(f"  [해외주말판] Gemini 상세 오류 (시도 모델: {', '.join(models[:4])}): {last_err}", flush=True)
    return None

def pick_world_weekend(
    hist=None,
    concept: str = "",
    quiet: bool = False,
):
    """해외 유수 언론 주말판 1편을 선별하고 한국어 제목·요약을 붙여 Article로 반환한다.

    GEMINI_API_KEY가 없거나 수집/번역에 실패하면 예외를 내지 않고 None을 반환한다.
    """
    from .collect import Article

    api_key = (os.environ.get("GEMINI_API_KEY") or "").strip()
    if not api_key:
        if not quiet:
            print("  [해외주말판] GEMINI_API_KEY 미설정 — 이번 호는 국내 기사만으로 구성합니다.", flush=True)
        return None

    candidates = collect_world_candidates(hist=hist, quiet=quiet)
    if not candidates:
        if not quiet:
            print("  [해외주말판] 수집된 후보가 없어 생략합니다.", flush=True)
        return None

    lines = []
    for idx, c in enumerate(candidates, 1):
        lines.append(
            f"[{idx}] 매체: {c['outlet_label']} | 제목: {c['title']}\n"
            f"    요약: {c['summary'] or '(요약 없음)'}"
        )
    concept_note = f"\n이번 주 매거진 컨셉: \"{concept}\"" if concept else ""
    prompt = (
        "당신은 한국어 프리미엄 주말 라이프스타일 매거진 'LIFE &'의 수석 에디터입니다.\n"
        "아래 해외 유수 언론(The Guardian, BBC, NPR Life Kit, Aeon) 최신 기사 후보 중 "
        "한국 독자가 주말 아침에 읽었을 때 가장 흥미롭고 품격 있는 라이프스타일·건강·여행·심리·문화 기사 "
        "딱 1편을 고르고, 자연스러운 한국어 매거진 제목과 2문장 요약을 작성하세요."
        f"{concept_note}\n\n"
        "규칙:\n"
        "1. 정치·분쟁·사건사고·연예 가십은 피하고, 삶·건강·여행·식문화·인문 통찰 기사를 고르세요.\n"
        "2. korean_title: 18~34자 한국어 매거진 제목. 직역체·물음표 남발·낚시성 표현 금지.\n"
        "3. digest_note: 독자가 원문을 눌러보고 싶어지는 핵심 요약 2문장(한국어 90~150자, 정중한 '~합니다/~입니다' 체).\n"
        "4. 반드시 아래 JSON 형식만 반환하세요:\n"
        '{"index": 1, "korean_title": "...", "digest_note": "..."}\n\n'
        "후보 목록:\n" + "\n".join(lines)
    )

    try:
        res = _call_gemini_json(prompt, api_key, quiet=quiet)
    except Exception as exc:
        if not quiet:
            print(f"  [해외주말판] Gemini 번역 호출 실패: {exc}", flush=True)
        return None

    if not isinstance(res, dict):
        if not quiet:
            print("  [해외주말판] Gemini 응답 파싱 실패 — 생략합니다.", flush=True)
        return None

    try:
        chosen_idx = int(res.get("index", 0))
    except Exception:
        chosen_idx = 0
    if not (1 <= chosen_idx <= len(candidates)):
        chosen_idx = 1

    ko_title = re.sub(r"\s+", " ", str(res.get("korean_title") or "")).strip()
    ko_note = re.sub(r"\s+", " ", str(res.get("digest_note") or "")).strip()
    if not ko_title or not re.search(r"[가-힣]", ko_title):
        if not quiet:
            print("  [해외주말판] 한국어 제목 생성 실패 — 생략합니다.", flush=True)
        return None

    chosen = candidates[chosen_idx - 1]
    if not quiet:
        print(
            f"  [해외주말판] 선별 완료  {ko_title}   ({chosen['outlet_label']})",
            flush=True,
        )

    return Article(
        title=ko_title,
        link=chosen["link"],
        source_name=chosen["outlet_label"],
        source_key="world_weekend",
        source_kind="world",
        base_score=2.0,
        published=chosen["published"],
        summary_raw=chosen["summary"],
        body="",
        source_domain=chosen["domain"],
        topic="world",
        tone_score=5.0,
        tone_verdict="keep",
        tone_reasons=["world_weekend"],
        korean_title=ko_title,
        title_variants={},
        digest_note=ko_note,
    )
