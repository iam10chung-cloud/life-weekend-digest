#!/usr/bin/env python3
"""draft_flow — 발행 전 편집 패스 (2단계 발행).

자동 발행을 '뽑기'와 '내보내기'로 나눈다.

    python draft_flow.py --save        # 1단계: 수집·선별만 — draft/issue.json + draft/titles.txt
                                       #        (스케줄이 자동으로 돌린다. 발송 없음)
    python draft_flow.py --publish     # 2단계: 초안을 읽고 → titles.txt·cover.txt 반영 → 발송
                                       #        (Actions 에서 수동 실행)

편집 흐름:
    1. 스케줄이 초안을 만들어 저장소에 커밋한다.
    2. GitHub 에서 draft/titles.txt 를 연다:
       - `NN| 제목` 의 제목을 고치면 그 제목으로 발행된다.
       - 싣지 않을 기사는 그 줄을 통째로 지우거나 맨 앞에 `#` 을 붙인다.
       - (안전장치: 모든 줄을 실수로 지우면 원래 초안을 전부 유지한다.)
    3. cover.txt 에서 표지 문구(`|` 로 줄바꿈), 사진(`photo:`),
       커버스토리 번호(`lead: NN`, 삭제 전 원래 번호 기준)를 고칠 수 있다.
    4. Actions → Run workflow → stage: publish → 발송 및 웹 매거진 갱신.
"""

from __future__ import annotations

import argparse
import copy
import json
import os
import re
import sys
from datetime import datetime, timedelta, timezone

KST = timezone(timedelta(hours=9))

# 공개 GitHub Pages 주소 (이메일의 '웹 매거진으로 보기' 링크에 사용)
SITE_BASE_URL = "https://iam10chung-cloud.github.io/life-weekend-digest/"

# Article → JSON → Article. dataclass 의 모든 문자열/숫자 필드를 오갈 수 있게.
_ART_SIMPLE = (
    "title", "link", "source_name", "source_key", "source_kind",
    "base_score", "summary_raw", "body", "source_domain",
    "topic", "tone_score", "tone_verdict", "korean_title", "digest_note",
)


def _say(quiet, *a):
    if not quiet:
        print(*a, flush=True)


def _clean_line(text: str) -> str:
    cleaned = re.sub(r"\s*\|\s*", " ", text or "")
    return re.sub(r"\s{2,}", " ", cleaned).strip()


# ─────────────────────────────────────────────────────────────
# 1단계 — 초안 저장
# ─────────────────────────────────────────────────────────────
def draft_save(args) -> int:
    from lifedigest import collect as collect_mod
    from lifedigest import history as history_mod
    from lifedigest import tone as tone_mod
    from lifedigest.sources import load_concept, sources_for

    quiet = getattr(args, "quiet", False)
    started = datetime.now(KST)
    cinfo = load_concept()
    if cinfo["concept"]:
        _say(quiet, f"컨셉  \"{cinfo['concept']}\"  (검색어 {len(cinfo['queries'])}개)")

    sources = sources_for(args.sources.split(",") if args.sources else None)
    raw = collect_mod.collect(sources)
    _say(quiet, f"수집  {len(raw)}건  [{datetime.now(KST):%H:%M:%S}]")

    # 커뮤니티·UGC 출처는 매거진 후보에서 제외한다 — 게시물이 사라지면
    # READ 링크가 차단 페이지로 이어지고 톤도 맞지 않는다.
    _UGC_HOSTS = (
        # 국내 커뮤니티·Q&A
        "pann.nate.com", "cafe.naver.com", "m.cafe.naver.com",
        "kin.naver.com", "dcinside.com", "theqoo.net", "instiz.net",
        "m.cafe.daum.net", "samjohn.com", "coolenjoy.com", "clien.net",
        "ppomppu.co.kr", "fmkorea.com", "ruliweb.com",
        # 개인 블로그·포털 익명 집계·해외 블로그/기계번역
        "tistory.com", "blog.naver.com", "m.blog.naver.com",
        "post.naver.com", "brunch.co.kr", "velog.io", "blog.daum.net",
        "content.v.daum.net", "note.com", "medium.com", "reddit.com",
        "substack.com", "namu.wiki", "vietnam.vn",
        # SNS·동영상
        "instagram.com", "threads.net", "threads.com", "facebook.com",
        "tiktok.com", "youtube.com", "youtu.be", "x.com", "twitter.com",
    )
    _UGC_TITLE_RE = re.compile(
        r"(?:\s*[-–—|]\s*(?:"
        r"instagram|threads|facebook|tiktok|youtube|인스타그램|페이스북|틱톡|"
        r"티스토리|tistory|블로그|네이버\s*블로그|naver\s*blog|blog|"
        r"note|브런치|brunch|velog|medium|reddit|나무위키|"
        r"daum|다음|nate|네이트|naver|네이버"
        r")\s*$)",
        re.I,
    )
    _JP_KANA_RE = re.compile(r"[\u3040-\u30ff]")
    _EXTRA_POLITICS_RE = re.compile(
        r"(?:현충원\s*참배|국립현충원|봉하마을|양산\s*사저|"
        r"당대표|원내대표|비대위|탄핵|여야|국정감사|공천|국회의원|"
        r"민주당|국민의힘|개혁신당|조국혁신당|"
        r"이재명|윤석열|한동훈|김민석|장동혁|"
        r"[李尹文盧朴]\s*[,·])",
    )

    def _is_ugc(a):
        hay = ((getattr(a, "source_domain", "") or "") + " " +
               (getattr(a, "link", "") or "")).lower()
        if any(h in hay for h in _UGC_HOSTS):
            return True
        title = (getattr(a, "title", "") or "").strip()
        if _UGC_TITLE_RE.search(title) or _JP_KANA_RE.search(title) or _EXTRA_POLITICS_RE.search(title):
            return True
        return False

    _ugc = [a for a in raw if _is_ugc(a)]
    raw = [a for a in raw if not _is_ugc(a)]
    if _ugc:
        _say(quiet, f"커뮤니티 출처 제외  {len(_ugc)}건  "
                    f"({', '.join((getattr(a, 'source_domain', '') or '?') for a in _ugc[:3])})")

    kept, dropped = tone_mod.apply_tone_filter(raw)
    _say(quiet, f"톤필터  통과 {len(kept)} / 탈락 {len(dropped)}")

    # 전국 일간지·지방 일간지·건강/라이프 매거진에 균형 가산점(+0.4)을 부여해
    # 블로그·SNS는 차단하되 지방 언론과 전문 매체까지 폭넓게 선별되게 한다.
    _TRUSTED_HOSTS = (
        # 전국 종합·경제·방송
        "chosun.com", "joongang.co.kr", "donga.com", "hani.co.kr",
        "khan.co.kr", "hankookilbo.com", "seoul.co.kr", "kmib.co.kr",
        "munhwa.com", "mk.co.kr", "hankyung.com", "sedaily.com",
        "yna.co.kr", "kbs.co.kr", "imbc.com", "sbs.co.kr",
        "ytn.co.kr", "jtbc.co.kr",
        # 건강·라이프·여행 전문
        "kormedi.com", "k-health.com", "health.chosun.com", "hidoc.co.kr",
        "sisain.co.kr", "vogue.co.kr", "elle.co.kr", "gq.co.kr",
        "esquirekorea.co.kr", "noblesse.com", "travie.com",
        # 전국 주요 지방 일간지
        "busan.com", "kookje.co.kr", "imaeil.com", "yeongnam.com", "idaegu.com",
        "kwangju.co.kr", "jnilbo.com", "jjan.kr", "kwnews.co.kr", "kado.net",
        "daejonilbo.com", "joongdo.co.kr", "cctoday.co.kr", "jbnews.com",
        "knnews.co.kr", "idomin.com", "ksilbo.co.kr", "jejunews.com",
        "jemin.com", "ihalla.com", "kyeonggi.com", "kyeongin.com",
        "incheonilbo.com", "inews365.com",
    )
    _TRUSTED_TITLE_RE = re.compile(
        r"(?:\s*[-–—]\s*(?:"
        r"조선일보|중앙일보|동아일보|한겨레|경향신문|한국일보|서울신문|국민일보|문화일보|"
        r"매일경제|한국경제|서울경제|연합뉴스|KBS|MBC|SBS|YTN|JTBC|EBS|"
        r"코메디닷컴|헬스경향|헬스조선|하이닥|"
        r"레이디경향|주간동아|주간조선|시사IN|월간산|트래비|보그|엘르|노블레스|에스콰이어|"
        r"부산일보|국제신문|매일신문|영남일보|대구일보|광주일보|전남일보|전북일보|"
        r"강원일보|강원도민일보|대전일보|중도일보|충청투데이|중부매일|"
        r"경남신문|경남도민일보|경상일보|제주일보|제민일보|한라일보|"
        r"경기일보|경인일보|인천일보|충북일보"
        r")(?:\s*뉴스)?\s*$)",
        re.I,
    )
    _boosted = 0
    for a in kept:
        hay = ((getattr(a, "source_domain", "") or "") + " " +
               (getattr(a, "link", "") or "")).lower()
        title = (getattr(a, "title", "") or "").strip()
        if (getattr(a, "source_kind", "") == "feed"
                or any(h in hay for h in _TRUSTED_HOSTS)
                or _TRUSTED_TITLE_RE.search(title)):
            a.tone_score = float(getattr(a, "tone_score", 0.0) or 0.0) + 0.4
            _boosted += 1
    if _boosted:
        _say(quiet, f"신뢰매체 가산점  {_boosted}건 (+0.4)")
    if args.explain:
        print("\n--- 탈락 사유 ---")
        print(tone_mod.explain(dropped))
        print("--- 끝 ---\n")

    hist = history_mod.History(args.state_dir)
    unique, removed = history_mod.dedupe(kept, hist, check_history=not args.no_history)
    _say(quiet, f"중복제거  {len(kept)} → {len(unique)}")
    if not unique:
        _say(quiet, "새 기사가 없습니다 — 초안을 만들지 않고 종료합니다.")
        return 3

    world_art = None
    try:
        from lifedigest import world_weekend as world_mod
        world_art = world_mod.pick_world_weekend(
            hist=hist, concept=cinfo["concept"], quiet=quiet,
        )
    except Exception as exc:
        _say(quiet, f"  [해외주말판] 생략 ({exc})")

    kr_limit = max(1, args.limit - 1) if world_art is not None else args.limit
    picked = history_mod.pick_issue(unique, limit=kr_limit)
    if world_art is not None:
        picked.append(world_art)

    os.makedirs("draft", exist_ok=True)
    payload = []
    for a in picked:
        d = {k: getattr(a, k) for k in _ART_SIMPLE}
        d["published"] = a.published.isoformat() if a.published else ""
        d["title_variants"] = a.title_variants or {}
        payload.append(d)
    with open("draft/issue.json", "w", encoding="utf-8") as fh:
        json.dump(
            {"saved_at": started.isoformat(), "concept": cinfo["concept"], "articles": payload},
            fh, ensure_ascii=False, indent=1,
        )

    # 편집자가 고치는 파일 — `NN| 제목`
    with open("draft/titles.txt", "w", encoding="utf-8") as fh:
        fh.write("# 이번 호 초안 편집 가이드\n")
        fh.write("#   1. 제목 수정: `|` 뒤의 문구를 고치면 그대로 발행됩니다. 앞 번호(NN)는 바꾸지 마세요.\n")
        fh.write("#   2. 기사 제외: 싣지 않을 기사는 그 줄을 지우거나 맨 앞에 `#` 을 붙이세요.\n")
        fh.write("#      (실수로 모든 줄을 지우면 안전장치로 원래 초안 전체가 유지됩니다.)\n")
        fh.write("#   3. 커버스토리 지정: cover.txt 에 `lead: NN` (아래 원래 번호 기준)을 추가하세요.\n")
        for i, a in enumerate(picked, 1):
            fh.write(f"{i:02d}| {a.title}\n")

    _say(quiet, f"\n초안  {len(picked)}편  → draft/issue.json · draft/titles.txt")
    for i, a in enumerate(picked, 1):
        _say(quiet, f"  {i:02d}  {a.title}   ({a.source_name})")
    return 0


# ─────────────────────────────────────────────────────────────
# 초안 읽기 + 제목 다듬기 + 줄 삭제 제외 + 커버스토리 승격
# ─────────────────────────────────────────────────────────────
def load_draft(path: str = "draft/issue.json"):
    from lifedigest.collect import Article
    with open(path, encoding="utf-8") as fh:
        data = json.load(fh)
    arts = []
    for d in data["articles"]:
        pub = d.get("published") or ""
        arts.append(Article(
            title=d["title"], link=d["link"], source_name=d["source_name"],
            source_key=d["source_key"], source_kind=d["source_kind"],
            base_score=d["base_score"],
            published=datetime.fromisoformat(pub) if pub else None,
            summary_raw=d.get("summary_raw", ""), body=d.get("body", ""),
            source_domain=d.get("source_domain", ""),
            topic=d.get("topic", ""), tone_score=d.get("tone_score", 0.0),
            tone_verdict=d.get("tone_verdict", "keep"),
            tone_reasons=d.get("tone_reasons", []),
            korean_title=d.get("korean_title", ""),
            title_variants=d.get("title_variants", {}) or {},
            digest_note=d.get("digest_note", ""),
        ))
    return arts, data.get("concept", "")


def apply_editorial_plan(
    articles: list,
    titles_path: str | None = "draft/titles.txt",
    lead_orig_idx: int | str | None = None,
) -> tuple[list, dict[int, str], list[int], bool, dict[int, int], str | None]:
    """Apply `draft/titles.txt` edits & deletions and `cover.txt` `lead: NN`.

    Returns:
        (final_articles, edited_by_new_pos, excluded_orig_indices,
         lead_locked, orig_to_new_pos, warning_msg)
    All indices in dicts/lists are 1-based.
    `lead_orig_idx` refers to the *original* draft number before deletions.
    """
    total = len(articles)
    indexed: list[tuple[int, object]] = [(i, a) for i, a in enumerate(articles, 1)]
    edited_orig: dict[int, str] = {}
    excluded_orig: list[int] = []
    warning: str | None = None

    if titles_path and os.path.exists(titles_path):
        pat = re.compile(r"^\s*(\d{1,2})\s*\|\s*(\S.*?)\s*$")
        seen_orig: list[int] = []
        seen_set: set[int] = set()
        new_titles: dict[int, str] = {}
        with open(titles_path, encoding="utf-8") as fh:
            for ln in fh:
                stripped = ln.strip()
                if not stripped or stripped.startswith("#") or "|" not in stripped:
                    continue
                m = pat.match(ln.rstrip("\r\n"))
                if not m:
                    continue
                idx, new_title = int(m.group(1)), m.group(2).strip()
                if 1 <= idx <= total and idx not in seen_set:
                    seen_set.add(idx)
                    seen_orig.append(idx)
                    new_titles[idx] = new_title

        if not seen_orig:
            warning = (
                f"{titles_path} 에 유효한 기사 줄이 없어 안전장치로 원래 초안 {total}편을 모두 유지합니다."
            )
        else:
            # Keep original draft order among retained lines; deletions or `#` exclude articles.
            excluded_orig = [i for i in range(1, total + 1) if i not in seen_set]
            kept: list[tuple[int, object]] = []
            for orig_idx, a in indexed:
                if orig_idx not in seen_set:
                    continue
                nt = new_titles.get(orig_idx, "")
                if nt:
                    m_tag = re.match(r"^\[([^\]]{1,16})\]\s*(.+)$", nt)
                    if m_tag:
                        from lifedigest.stories import resolve_topic_tag
                        resolved_t = resolve_topic_tag(m_tag.group(1))
                        if resolved_t:
                            a.topic = resolved_t
                            nt = m_tag.group(2).strip()
                if nt and nt != a.title:
                    a.title = nt
                    a.korean_title = ""      # compose 가 새 제목으로 다시 짓게
                    a.title_variants = {}
                    if getattr(a, "source_key", "") != "world_weekend":
                        a.digest_note = ""
                    edited_orig[orig_idx] = nt
                kept.append((orig_idx, a))
            indexed = kept

    lead_locked = False
    if isinstance(lead_orig_idx, int) and 1 <= lead_orig_idx <= total:
        match_pos = next((pos for pos, (oi, _) in enumerate(indexed) if oi == lead_orig_idx), None)
        if match_pos is not None:
            pair = indexed.pop(match_pos)
            indexed.insert(0, pair)
            lead_locked = True
        else:
            extra = (
                f"lead: {lead_orig_idx:02d} 기사가 제외되어 기본 순서로 발행합니다."
            )
            warning = f"{warning} / {extra}" if warning else extra

    final_articles = [a for _, a in indexed]
    orig_to_new = {orig_idx: new_pos for new_pos, (orig_idx, _) in enumerate(indexed, 1)}
    edited_new = {orig_to_new[oi]: t for oi, t in edited_orig.items() if oi in orig_to_new}
    return final_articles, edited_new, excluded_orig, lead_locked, orig_to_new, warning


def apply_title_overrides(articles: list, path: str = "draft/titles.txt") -> dict[int, str]:
    """Backwards-compatible wrapper that mutates `articles` in place."""
    final_arts, edited_new, _, _, _, _ = apply_editorial_plan(articles, titles_path=path)
    articles[:] = final_arts
    return edited_new


# ─────────────────────────────────────────────────────────────
# 2단계 — 발행 (초안 로드 → 편집 반영 → 이미지·카피·렌더 → 발송)
# ─────────────────────────────────────────────────────────────
def draft_publish(args) -> int:
    from lifedigest import compose as compose_mod
    from lifedigest import history as history_mod
    from lifedigest import images as images_mod
    from lifedigest import override as override_mod
    from lifedigest import render_email, render_text
    from lifedigest import stories as stories_mod

    quiet = args.quiet
    started = datetime.now(KST)
    issue_date = started.date()

    raw_picked, concept_text = load_draft()
    orig_count = len(raw_picked)
    _say(quiet, f"초안 로드  {orig_count}편  (기준일: {issue_date})")

    ov = override_mod.load(args.cover)
    titles_path = None
    for candidate in (args.titles, "draft/titles.txt"):
        if candidate and os.path.exists(candidate):
            titles_path = candidate
            break

    picked, edited, excluded, lead_locked, orig_to_new, warn = apply_editorial_plan(
        raw_picked, titles_path=titles_path, lead_orig_idx=ov.lead,
    )
    if warn:
        _say(quiet, f"  [주의] {warn}")
    if excluded:
        _say(quiet, f"  기사 제외  {', '.join(f'{i:02d}' for i in excluded)} ({len(excluded)}편 제외 → {len(picked)}편 발행)")
    if lead_locked and isinstance(ov.lead, int):
        _say(quiet, f"  커버스토리 고정  원본 {ov.lead:02d}번 → 01번 ({picked[0].title})")
    if ov.season:
        _say(quiet, f"  전례 시기 색  {ov.season}")
    for new_pos in sorted(edited):
        _say(quiet, f"  제목 수정  {new_pos:02d} → {edited[new_pos]}")

    from life_digest import next_issue_no  # life_digest.py 에 정의된 호 번호 산출 함수
    issue_no = args.issue_no or next_issue_no(history_mod.History(args.state_dir))

    # ── 자체 발굴 기사(story:) 및 수동 추가 외부 기사(add:) ──
    manual_locked: dict[int, tuple[str, str]] = {}  # id(article) -> (title, note)
    # 해외 주말판 자동 번역 기사는 번역된 한국어 제목·2줄 요약을 compose 단계에서 보존한다.
    for a in picked:
        if getattr(a, "source_key", "") == "world_weekend":
            manual_locked[id(a)] = (a.title, getattr(a, "digest_note", "") or "")
    if ov.story:
        st = stories_mod.load_story(ov.story)
        if st is None:
            _say(quiet, f"  [주의] 발굴 기사 파일을 찾지 못했습니다: {ov.story}")
        else:
            stories_dir = os.path.join(args.out, "stories")
            stories_mod.render_story_page(
                st, issue_no, issue_date, stories_dir, back_href="../index.html",
            )
            story_url = (
                f"{SITE_BASE_URL}stories/{st.slug}.html"
                if SITE_BASE_URL
                else f"stories/{st.slug}.html"
            )
            st_art = stories_mod.build_story_article(st, story_url)
            _explicit_add_lead = (ov.lead == "add") or (isinstance(ov.lead, str) and ov.lead.startswith("add:")) or (isinstance(ov.lead, int) and ov.lead > orig_count)
            if st.position == "lead" and not lead_locked and not _explicit_add_lead:
                picked.insert(0, st_art)
                edited = {pos + 1: t for pos, t in edited.items()}
                orig_to_new = {oi: pos + 1 for oi, pos in orig_to_new.items()}
                lead_locked = True
            elif st.position == "end":
                picked.append(st_art)
            else:
                ins_idx = 1 if picked else 0
                picked.insert(ins_idx, st_art)
                edited = {(pos + 1 if pos >= ins_idx + 1 else pos): t for pos, t in edited.items()}
                orig_to_new = {
                    oi: (pos + 1 if pos >= ins_idx + 1 else pos)
                    for oi, pos in orig_to_new.items()
                }
            manual_locked[id(st_art)] = (st.title, st.subtitle)
            _say(quiet, f"  발굴 기사  {st.title} → stories/{st.slug}.html")

    added_arts: list = []
    for add_item in (ov.adds or []):
        add_art = stories_mod.build_manual_add_article(add_item)
        picked.append(add_art)
        added_arts.append(add_art)
        manual_locked[id(add_art)] = (add_item.title, add_item.note)
        _say(quiet, f"  수동 추가  {add_item.title} ({add_art.source_name})")

    # `lead: add` / `lead: 추가` 또는 초안 개수(예: 8) 이후 번호(`lead: 09`)로 수동 추가 기사를 01번 커버스토리로 승격
    want_add_idx: int | None = None
    if ov.lead == "add":
        want_add_idx = 0
    elif isinstance(ov.lead, str) and ov.lead.startswith("add:"):
        want_add_idx = int(ov.lead.split(":", 1)[1]) - 1
    elif isinstance(ov.lead, int) and ov.lead > orig_count:
        want_add_idx = ov.lead - orig_count - 1

    if want_add_idx is not None:
        if 0 <= want_add_idx < len(added_arts):
            target_art = added_arts[want_add_idx]
            cur_idx = next(i for i, a in enumerate(picked) if a is target_art)
            if cur_idx != 0:
                picked.pop(cur_idx)
                picked.insert(0, target_art)
                edited = {(pos + 1 if pos <= cur_idx else pos): t for pos, t in edited.items()}
                orig_to_new = {
                    oi: (pos + 1 if pos <= cur_idx else pos)
                    for oi, pos in orig_to_new.items()
                }
            lead_locked = True
            _say(quiet, f"  커버스토리 고정  수동 추가 기사 → 01번 ({target_art.title})")
        else:
            max_n = orig_count + len(added_arts)
            _say(quiet, f"  [주의] lead: {ov.lead} 기사를 찾지 못해(범위 1-{max_n}) 기본 순서로 발행합니다.")

    # ── images ──
    images = None
    if not args.no_images:
        _placeholder = compose_mod.ComposedIssue(theme="", cover_line="", standfirst="", engine="")
        _forced = ov.photo if ov.wants_photo else (args.photo or "")
        # `photo: NN` 도 삭제/승격 전 원래 초안 번호 기준으로 해석해 어긋남을 막는다.
        if _forced and _forced.isdigit():
            mapped = orig_to_new.get(int(_forced))
            if mapped:
                _forced = str(mapped)
        images = images_mod.collect_images(
            picked,
            _placeholder,
            f"{args.strip_prefix} {issue_no:02d} · {issue_date:%Y.%m.%d}",
            want_cover=False,
            want_thumbnails=not args.no_thumbs,
            forced_photo=_forced,
        )
        _say(quiet, f"[IMG] cover={images.get('cover_source') or 'none'} "
                    f"clean={'yes' if images.get('cover_clean') else 'no'} "
                    f"thumbs={len(images.get('thumbs') or {})}/{len(picked)}")
        if images.get("forced_photo_failed"):
            _say(quiet, f"[IMG] 지정 사진 사용 실패: {images['forced_photo_failed']} → 자동 선택")

    # ── compose ──
    _anchor = ""
    _pidx = (images or {}).get("photo_article")
    if lead_locked and picked:
        _art = picked[0]
        _anchor = (getattr(_art, "korean_title", "")
                   or getattr(_art, "title_key", "") or getattr(_art, "title", ""))
    elif _pidx and 1 <= _pidx <= len(picked):
        _art = picked[_pidx - 1]
        _anchor = (getattr(_art, "korean_title", "")
                   or getattr(_art, "title_key", "") or getattr(_art, "title", ""))

    issue = compose_mod.compose(
        picked,
        prefer=args.provider,
        allow_llm=not args.no_llm,
        voice=args.voice,
        anchor_title=_anchor,
    )
    # 직접 지정한 표지 문구가 최우선 (life_digest 와 동일 규칙)
    if ov.used and ov.cover_line:
        issue.cover_line, issue.cover_source = ov.cover_line, "manual"
    if ov.used and ov.standfirst:
        issue.standfirst = ov.standfirst

    # 에디터가 다듬은 제목은 모든 표면(이메일·웹·md)에서 그대로 나간다.
    for i, t in edited.items():
        if 1 <= i <= len(picked):
            if i - 1 < len(issue.titles_web):
                issue.titles_web[i - 1] = t
            if i - 1 < len(issue.titles_email):
                issue.titles_email[i - 1] = t
            if i - 1 < len(issue.titles_md):
                issue.titles_md[i - 1] = t

    # 자체 발굴 기사(story:)와 수동 추가 기사(add:)는 에디터 원문 제목·소개를 그대로 고정한다.
    for idx, a in enumerate(picked):
        if id(a) in manual_locked:
            m_title, m_note = manual_locked[id(a)]
            if idx < len(issue.titles_web):
                issue.titles_web[idx] = m_title
            if idx < len(issue.titles_email):
                issue.titles_email[idx] = m_title
            if idx < len(issue.titles_md):
                issue.titles_md[idx] = m_title
            if m_note:
                a.digest_note = m_note

    # 제목 아래 작은 글씨(노트)가 원제나 원문 요약을 그대로 반복하면 지운다.
    def _norm(x: str) -> str:
        return re.sub(r"[^0-9A-Za-z가-힣]", "", x or "")

    for a in picked:
        if id(a) in manual_locked and manual_locked[id(a)][1]:
            continue
        nn = _norm(a.digest_note)
        if not nn:
            continue
        for other in (a.title, a.summary_raw):
            oo = _norm(other)
            if oo and (oo == nn or oo in nn or nn in oo):
                a.digest_note = ""
                break

    _say(quiet, f"카피  {issue.engine}  \"{_clean_line(issue.cover_line)}\"")

    if images is not None:
        images_mod.finish_cover(
            images,
            issue,
            f"{args.strip_prefix} {issue_no:02d} · {issue_date:%Y.%m.%d}",
        )

    # ── render ──
    stamp = started.strftime("%Y%m%d_%H%M%S")
    web_url = f"{SITE_BASE_URL}issues/{stamp}.html" if SITE_BASE_URL else ""
    next_week = _next_week_safe()

    stats = {
        "in issue": len(picked),
        "thumbs": f"{len(images.get('thumbs') or {})}/{len(picked)}" if images else "-",
        "cover": (images or {}).get("cover_source") or "none",
    }
    payload = render_text.build_payload(picked, issue, issue_no, issue_date, stats)

    img_dir = os.path.join(args.out, "img")
    disk_paths: dict[str, str] = {}
    if images:
        os.makedirs(img_dir, exist_ok=True)
        cov = images.get("cover")
        if cov:
            name = cov[0].split("@")[0] + ".jpg"
            with open(os.path.join(img_dir, name), "wb") as fh:
                fh.write(images.get("cover_preview") or cov[1])
            disk_paths[cov[0]] = "img/" + name
        cov_clean = images.get("cover_clean")
        if cov_clean:
            clean_name = cov_clean[0].split("@")[0] + ".jpg"
            with open(os.path.join(img_dir, clean_name), "wb") as fh:
                fh.write(cov_clean[1])
            disk_paths["__cover_clean__"] = "img/" + clean_name
            disk_paths[cov_clean[0]] = "img/" + clean_name

    render_kwargs = {
        "next_week": next_week,
        "web_url": web_url,
        "season": ov.season,
        "lead_locked": lead_locked,
    }
    email_disk = render_email.render_email(
        picked, issue, issue_no, issue_date,
        images=images, file_paths=disk_paths, **render_kwargs,
    )
    email_html = render_email.render_email(
        picked, issue, issue_no, issue_date,
        images=images, **render_kwargs,
    )
    reader_html = render_email.render_reader_web(
        picked, issue, issue_no, issue_date,
        images=images, file_paths=disk_paths, **render_kwargs,
    )

    os.makedirs(args.out, exist_ok=True)
    with open(os.path.join(args.out, f"issue_{stamp}.json"), "w", encoding="utf-8") as fh:
        fh.write(render_text.render_json(payload))
    with open(os.path.join(args.out, f"issue_{stamp}_email.html"), "w", encoding="utf-8") as fh:
        fh.write(email_disk)
    with open(os.path.join(args.out, f"issue_{stamp}_reader.html"), "w", encoding="utf-8") as fh:
        fh.write(reader_html)
    _say(quiet, f"렌더 완료 → {args.out}/issue_{stamp}_reader.html (+ _email.html)")

    if args.dry_run:
        _say(quiet, "(dry-run: 발송하지 않았습니다)")
        return 0

    # ── send ──
    if args.email:
        from lifedigest import mailer
        clean_title = _clean_line(issue.cover_line)
        subject = f"{args.subject_prefix} {issue_no:02d} · {clean_title}"
        mail_issue = copy.copy(issue)
        mail_issue.cover_line = clean_title
        # 본문에서 기사 썸네일을 생략하므로 미참조 CID가 Gmail 첨부파일 칩으로
        # 붙지 않도록 cover만 메일러에 전달한다.
        _mail_cov = (images.get("cover_clean") or images.get("cover")) if images else None
        mail_images = {"cover": _mail_cov} if _mail_cov else None
        try:
            mailer.send(email_html, subject, picked, mail_issue, images=mail_images)
        except mailer.MailError as exc:
            print(f"  메일 실패: {exc}", file=sys.stderr)
            return 4
        _say(quiet, f"발송  {os.environ.get('MAIL_TO', '(미설정)')}")

    if args.commit_history:
        hist = history_mod.History(args.state_dir)
        hist_items = [a for a in picked if getattr(a, "source_kind", "") not in ("original", "manual")]
        hist.remember(hist_items, f"{issue_no:02d}")
        hist.save()
        _say(quiet, f"이력  {hist.path}")
    return 0


def _next_week_safe(concept_path: str = "concept.txt") -> str:
    try:
        from lifedigest.sources import load_concept
        nw = (load_concept().get("next_week", "") or "").strip()
        if nw:
            return nw
    except Exception:
        pass
    try:
        if os.path.exists(concept_path):
            with open(concept_path, encoding="utf-8") as fh:
                for raw in fh:
                    ln = raw.strip()
                    if not ln or ln.startswith("#"):
                        continue
                    m = re.match(r"^다음\s*주\s*[:：]\s*(.+)$", ln)
                    if m:
                        return m.group(1).strip()
    except Exception:
        pass
    return ""


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="draft_flow", description="발행 전 편집 패스 — 초안 저장 / 초안 발행")
    p.add_argument("--save", action="store_true", help="1단계: 수집·선별 → draft/ 생성 (발송 없음)")
    p.add_argument("--publish", action="store_true", help="2단계: draft 로드 → 편집 반영 → 발송")
    p.add_argument("--titles", default="draft/titles.txt", help="제목 오버라이드 파일")
    p.add_argument("--limit", type=int, default=6)
    p.add_argument("--email", action="store_true")
    p.add_argument("--commit-history", action="store_true")
    p.add_argument("--state-dir", default=".state")
    p.add_argument("--out", default="news_output")
    p.add_argument("--sources")
    p.add_argument("--no-history", action="store_true")
    p.add_argument("--no-llm", action="store_true")
    p.add_argument("--provider", choices=["gemini", "openai"])
    p.add_argument("--voice", choices=["sensory", "quiet", "poetic"])
    p.add_argument("--no-images", action="store_true")
    p.add_argument("--no-thumbs", action="store_true")
    p.add_argument("--cover", metavar="FILE")
    p.add_argument("--photo", metavar="SPEC")
    p.add_argument("--issue-no", type=int)
    p.add_argument("--dry-run", action="store_true")
    p.add_argument("--explain", action="store_true")
    p.add_argument("--subject-prefix", default="LIFE & No.")
    p.add_argument("--strip-prefix", default="No.")
    p.add_argument("--quiet", action="store_true")
    return p


def main() -> int:
    args = build_parser().parse_args()
    if args.publish:
        return draft_publish(args)
    if args.save:
        return draft_save(args)
    print("--save 또는 --publish 를 지정하세요", file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main())
