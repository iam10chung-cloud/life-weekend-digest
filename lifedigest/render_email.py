"""HTML email & responsive web magazine rendering for LIFE &.

Matches the approved editorial art direction:
  paper   #F7F4EE    desk    #EAE4D8    surface #EFEAE0
  ink     #171614    body    #3A352F    muted   #766F64    rule #D8D1C4
  accent  #9E4A34    (Terracotta Brick — AA contrast >= 5.5:1 on #F7F4EE)
  amp     #E7CEAE    (Warm champagne italic ampersand on dark cover photo)

Exports:
  - render_email(...)       Fluid 600px table-based HTML email with inline styles.
  - render_reader_web(...)  Full responsive browser magazine edition for GitHub Pages.
"""

from __future__ import annotations

import html
import re
from datetime import date, datetime

from .collect import Article
from .compose import ComposedIssue
from .override import clean_cover_line, split_cover_lines
from .tone import topic_label

DESK = "#EAE4D8"
PAPER = "#F7F4EE"
SURFACE = "#EFEAE0"
INK = "#171614"
BODY = "#3A352F"
MUTED = "#766F64"
RULE = "#D8D1C4"
ACCENT = "#9E4A34"
ACCENT_SOFT = "#B8664E"

SITE_HOME = "https://iam10chung-cloud.github.io/life-weekend-digest/"
MASTHEAD = "LIFE &"
DESK_LABEL = "WEEKEND DESK"
ARRIVAL_LINE = "매주 금요일에 만나 볼 수 있습니다"

# Avoid legacy Windows bitmap 'Batang' so browser/mail rendering stays smooth.
DISPLAY_EMAIL = "'Cormorant Garamond', Georgia, 'Times New Roman', serif"
SERIF_EMAIL = "'Noto Serif KR', 'NanumMyeongjo', 'AppleMyungjo', 'Apple SD Gothic Neo', 'Malgun Gothic', Georgia, serif"
SANS_EMAIL = "'Noto Sans KR', 'Apple SD Gothic Neo', 'Malgun Gothic', Arial, sans-serif"
MONO_EMAIL = "'IBM Plex Mono', 'SFMono-Regular', Consolas, 'Noto Sans KR', 'Apple SD Gothic Neo', 'Malgun Gothic', monospace"

LIFESTYLE_TOPICS = {"sleep", "food", "move", "mind", "skin", "health", "life"}
CUSTOM_TOPIC_LABELS: dict[str, str] = {
    "life": "생활·살림",
    "culture": "문화·영화",
    "health": "건강",
    "world": "해외 주말판",
}

def _topic_label(topic: str) -> str:
    t = (topic or "").strip().lower()
    if t in CUSTOM_TOPIC_LABELS:
        return CUSTOM_TOPIC_LABELS[t]
    return topic_label(t)
BRIEF_TOPICS = {"other", "misc", "general", "etc", ""}
_WEEKDAYS_EN = ("MON", "TUE", "WED", "THU", "FRI", "SAT", "SUN")
_WEEKDAYS_KR = ("월", "화", "수", "목", "금", "토", "일")

SOURCE_KR: dict[str, str] = {
    "san.chosun.com": "월간산",
    "chosun.com": "조선일보",
    "traveldaily.co.kr": "트래블데일리",
    "idomin.com": "경남도민일보",
    "press.todayan.com": "투데이안",
    "todayan.com": "투데이안",
    "ntoday.co.kr": "뉴스투데이",
    "fnnews.com": "파이낸셜뉴스",
    "greened.kr": "녹색경제신문",
    "jbnews.com": "중부매일",
    "kr.acrofan.com": "아크로팬",
    "acrofan.com": "아크로팬",
    "news1.kr": "뉴스1",
    "newsis.com": "뉴시스",
    "yna.co.kr": "연합뉴스",
    "hani.co.kr": "한겨레",
    "khan.co.kr": "경향신문",
    "joongang.co.kr": "중앙일보",
    "donga.com": "동아일보",
    "hankookilbo.com": "한국일보",
    "mk.co.kr": "매일경제",
    "hankyung.com": "한국경제",
    "sedaily.com": "서울경제",
    "edaily.co.kr": "이데일리",
    "insidevina.com": "인사이드비나",
    "sortiraparis.com": "소르티르 아 파리",
    "catholictimes.org": "가톨릭신문",
    "catholicnews.co.kr": "가톨릭뉴스 지금여기",
    "beopbo.com": "법보신문",
    "news.cpbc.co.kr": "가톨릭평화신문",
    "vaticannews.va": "바티칸뉴스",
    "brunch.co.kr": "브런치",
    "visitkorea.or.kr": "대한민국 구석구석",
    "theguardian.com": "The Guardian",
    "bbc.com": "BBC",
    "bbc.co.uk": "BBC",
    "npr.org": "NPR Life Kit",
    "aeon.co": "Aeon",
}


def esc(s: str) -> str:
    return html.escape(s or "", quote=True)


def _format_source(a: Article) -> str:
    dom = (getattr(a, "source_domain", "") or "").strip().lower()
    dom = re.sub(r"^https?://", "", dom).split("/")[0]
    for prefix in ("www.", "m.", "mobile."):
        if dom.startswith(prefix):
            dom = dom[len(prefix):]
    if dom in SOURCE_KR:
        return SOURCE_KR[dom]
    for key, label in SOURCE_KR.items():
        if dom.endswith("." + key):
            return label
    if dom:
        return dom
    return (getattr(a, "source_name", "") or "").strip() or "외부 기사"


def _section_label(topic: str) -> str:
    return "LIFESTYLE" if topic in LIFESTYLE_TOPICS else "LEISURE &amp; TRAVEL"


def _is_brief(a: Article) -> bool:
    t = (getattr(a, "topic", "") or "").strip().lower()
    lbl = (_topic_label(t) or "").strip()
    return t in BRIEF_TOPICS or "그 밖" in lbl


def _group_rest(rest_items: list[tuple[int, Article, str]]):
    life, travel, briefs = [], [], []
    for item in rest_items:
        a = item[1]
        if a.topic in LIFESTYLE_TOPICS:
            life.append(item)
        elif _is_brief(a):
            briefs.append(item)
        else:
            travel.append(item)
    return life, travel, briefs


def _cover_lines_html(raw: str) -> str:
    lines = split_cover_lines(raw, max_lines=3)
    if not lines:
        return ""
    return "<br>".join(esc(ln) for ln in lines)


def _src(cid: str, file_paths: dict | None) -> str:
    if file_paths and cid in file_paths:
        return file_paths[cid]
    return "cid:" + cid


def _pick_web_cover(images: dict | None, file_paths: dict | None) -> tuple[str, bool]:
    """Return (relative_src, is_clean_text_free)."""
    if file_paths and file_paths.get("__cover_clean__"):
        return file_paths["__cover_clean__"], True
    cov_clean = (images or {}).get("cover_clean")
    if cov_clean:
        return _src(cov_clean[0], file_paths), True
    cov = (images or {}).get("cover")
    if cov:
        return _src(cov[0], file_paths), False
    return "", False


def _email_sec_head(en: str, kr: str) -> str:
    return f"""
      <tr>
        <td style="padding:34px 0 0 0;">
          <table role="presentation" cellpadding="0" cellspacing="0" border="0" width="100%"
                 style="border-top:2px solid {INK};border-bottom:1px solid {RULE};">
            <tr>
              <td style="padding:10px 0;font-family:{MONO_EMAIL};font-size:10.5px;
                  font-weight:bold;letter-spacing:0.18em;text-transform:uppercase;color:{INK};">
                {en}
              </td>
              <td align="right" style="padding:10px 0;font-family:{SANS_EMAIL};font-size:11.5px;
                  color:{MUTED};">
                {kr}
              </td>
            </tr>
          </table>
        </td>
      </tr>"""


def _email_lead_card(a: Article, title: str) -> str:
    note = (a.digest_note or "").strip()
    note_html = ""
    if note:
        note_html = (
            f'<div style="font-family:{SERIF_EMAIL};font-size:14.5px;line-height:1.74;'
            f'color:{BODY};padding-bottom:14px;word-break:keep-all;">{esc(note)}</div>'
        )
    source = esc(_format_source(a))
    tlabel = esc(_topic_label(a.topic))
    return f"""
      <tr>
        <td style="padding:26px 0 0 0;">
          <table role="presentation" cellpadding="0" cellspacing="0" border="0" width="100%"
                 style="background:{SURFACE};border-left:3px solid {ACCENT};">
            <tr>
              <td class="pad-card" style="padding:24px 26px;">
                <div style="font-family:{SANS_EMAIL};font-size:11px;line-height:16px;
                     letter-spacing:0.06em;color:{ACCENT};font-weight:700;padding-bottom:8px;">
                  01 &nbsp;&middot;&nbsp; {_section_label(a.topic)}
                  <span style="color:{MUTED};font-weight:400;">&nbsp;&middot;&nbsp; {tlabel}</span>
                </div>
                <a href="{esc(a.link)}" target="_blank" rel="noopener noreferrer"
                   style="text-decoration:none;color:{INK};">
                  <div class="h-lead" style="font-family:{SERIF_EMAIL};font-size:23px;line-height:1.34;
                       font-weight:700;letter-spacing:-0.02em;color:{INK};
                       padding-bottom:12px;word-break:keep-all;">
                    {esc(title)}
                  </div>
                </a>
                {note_html}
                <table role="presentation" cellpadding="0" cellspacing="0" border="0" width="100%">
                  <tr>
                    <td style="font-family:{SANS_EMAIL};font-size:11.5px;color:{MUTED};">{source}</td>
                    <td align="right" style="font-family:{SANS_EMAIL};font-size:11.5px;">
                      <a href="{esc(a.link)}" target="_blank" rel="noopener noreferrer"
                         style="color:{INK};font-weight:700;text-decoration:none;
                         border-bottom:1px solid {ACCENT};padding-bottom:1px;">원문 보기 &#8599;</a>
                    </td>
                  </tr>
                </table>
              </td>
            </tr>
          </table>
        </td>
      </tr>"""


def _email_article_row(a: Article, index: int, last: bool, title: str) -> str:
    bot_pad = "10px" if last else "22px"
    border = "" if last else f"border-bottom:1px solid {RULE};"
    note = (a.digest_note or "").strip()
    note_html = ""
    if note:
        note_html = (
            f'<div style="font-family:{SERIF_EMAIL};font-size:14px;line-height:1.72;'
            f'color:{BODY};padding-bottom:10px;word-break:keep-all;">{esc(note)}</div>'
        )
    source = esc(_format_source(a))
    tlabel = esc(_topic_label(a.topic))
    return f"""
      <tr>
        <td style="padding:22px 0 {bot_pad} 0;{border}">
          <table role="presentation" cellpadding="0" cellspacing="0" border="0" width="100%">
            <tr>
              <td width="36" valign="top" style="padding:3px 0 0 0;
                  font-family:{MONO_EMAIL};font-size:11px;line-height:18px;
                  letter-spacing:0.1em;color:{ACCENT};font-weight:bold;">
                {index:02d}
              </td>
              <td valign="top">
                <div style="font-family:{SANS_EMAIL};font-size:11px;line-height:16px;
                     color:{ACCENT};font-weight:600;padding-bottom:6px;">
                  {tlabel}
                </div>
                <a href="{esc(a.link)}" target="_blank" rel="noopener noreferrer"
                   style="text-decoration:none;color:{INK};">
                  <div class="h-item" style="font-family:{SERIF_EMAIL};font-size:18.5px;line-height:1.4;
                       font-weight:600;letter-spacing:-0.015em;color:{INK};
                       padding-bottom:9px;word-break:keep-all;">
                    {esc(title)}
                  </div>
                </a>
                {note_html}
                <table role="presentation" cellpadding="0" cellspacing="0" border="0" width="100%">
                  <tr>
                    <td style="font-family:{SANS_EMAIL};font-size:11.5px;color:{MUTED};">{source}</td>
                    <td align="right" style="font-family:{SANS_EMAIL};font-size:11.5px;">
                      <a href="{esc(a.link)}" target="_blank" rel="noopener noreferrer"
                         style="color:{INK};font-weight:600;text-decoration:none;
                         border-bottom:1px solid {RULE};padding-bottom:1px;">원문 보기 &#8599;</a>
                    </td>
                  </tr>
                </table>
              </td>
            </tr>
          </table>
        </td>
      </tr>"""


def render_email(
    articles: list[Article],
    issue: ComposedIssue,
    issue_no: int,
    issue_date: datetime | date,
    subtitle: str = "Weekend Papers",
    images: dict | None = None,
    file_paths: dict | None = None,
    next_week: str = "",
    web_url: str = "",
    season: str = "",
    lead_locked: bool = False,
) -> str:
    """Return a fluid 600px table-based HTML email document."""
    del season, lead_locked
    n = len(articles)
    date_kr = f"{issue_date.year}. {issue_date.month:02d}. {issue_date.day:02d}"
    wd_en = _WEEKDAYS_EN[issue_date.weekday()]
    email_titles = issue.titles_for("email") if hasattr(issue, "titles_for") else []
    titles = [
        (email_titles[i] if i < len(email_titles) and email_titles[i] else None)
        or a.korean_title
        or a.title
        for i, a in enumerate(articles)
    ]

    clean_title = clean_cover_line(issue.cover_line)
    standfirst = (issue.standfirst or "").strip()
    preheader = f"{clean_title} — {standfirst}"[:150] if standfirst else clean_title[:150]

    top_web_link = ""
    if web_url:
        top_web_link = (
            f'<a href="{esc(web_url)}" target="_blank" rel="noopener noreferrer" '
            f'style="font-family:{SANS_EMAIL};font-size:11px;color:{MUTED};'
            f'text-decoration:none;border-bottom:1px solid {RULE};padding-bottom:1px;">'
            f'웹 매거진으로 보기 &#8599;</a>'
        )

    # Option A: always prefer the clean, text-free photograph for email so
    # the cover image is never darkened or buried under baked text/scrim.
    cover = (images or {}).get("cover_clean") or (images or {}).get("cover")
    masthead_html = (
        f'<tr><td style="padding:20px 0 12px 0;border-bottom:1px solid {RULE};">'
        f'<table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0"><tr>'
        f'<td align="left" valign="bottom">'
        f'<div style="font-family:{DISPLAY_EMAIL};font-size:48px;'
        f'line-height:0.9;font-weight:700;letter-spacing:-0.02em;color:{INK};">'
        f'LIFE <span style="font-style:italic;font-weight:600;color:{ACCENT};">&amp;</span></div>'
        f'</td>'
        f'<td align="right" valign="bottom" style="padding-bottom:4px;">'
        f'<div style="font-family:{MONO_EMAIL};font-size:10px;letter-spacing:0.24em;'
        f'text-transform:uppercase;color:{MUTED};">{esc(subtitle)}</div>'
        f'</td>'
        f'</tr></table>'
        f'</td></tr>'
    )
    cover_html = ""
    if cover:
        cover_img = (
            f'<img src="{esc(_src(cover[0], file_paths))}" width="600" '
            f'alt="{esc(clean_title or MASTHEAD)}" '
            f'style="display:block;width:100%;max-width:600px;height:auto;border:0;'
            f'outline:none;text-decoration:none;">'
        )
        if web_url:
            cover_img = (
                f'<a href="{esc(web_url)}" target="_blank" rel="noopener noreferrer" '
                f'style="text-decoration:none;display:block;">{cover_img}</a>'
            )
        cover_html = f'<tr><td style="padding:18px 0 0 0;">{cover_img}</td></tr>'

    fallback_headline = ""
    if clean_title:
        fallback_headline = (
            f'<div style="font-family:{SERIF_EMAIL};font-size:27px;line-height:1.32;font-weight:700;'
            f'letter-spacing:-0.024em;color:{INK};padding:4px 0 12px 0;word-break:keep-all;">'
            f'{_cover_lines_html(issue.cover_line)}</div>'
        )

    deck_block = ""
    if standfirst or fallback_headline:
        sf_inner = ""
        if standfirst:
            sf_inner = (
                f'<div style="font-family:{SERIF_EMAIL};font-size:15.5px;line-height:1.78;'
                f'color:{INK};word-break:keep-all;">{esc(standfirst)}</div>'
            )
        deck_block = f"""
        <tr>
          <td style="padding:22px 0;border-bottom:1px solid {INK};">
            <div style="font-family:{MONO_EMAIL};font-size:10px;line-height:15px;
                 letter-spacing:0.2em;text-transform:uppercase;color:{ACCENT};
                 font-weight:bold;padding-bottom:8px;">
              THIS ISSUE &nbsp;&middot;&nbsp; 총 {n}편
            </div>
            {fallback_headline}
            {sf_inner}
          </td>
        </tr>"""

    lead_html = _email_lead_card(articles[0], titles[0]) if n >= 1 else ""
    rest_items = [(i, articles[i - 1], titles[i - 1]) for i in range(2, n + 1)]
    life_grp, travel_grp, brief_grp = _group_rest(rest_items)
    sec_html = ""
    for en, kr, grp in (
        ("LIFESTYLE", "몸과 일상의 리듬", life_grp),
        ("LEISURE &amp; TRAVEL", "길 위의 발견과 문화", travel_grp),
        ("SHORT READS", "그 밖에 담아둔 이야기", brief_grp),
    ):
        if not grp:
            continue
        sec_html += _email_sec_head(en, kr)
        rows = "".join(
            _email_article_row(a, idx, pos == len(grp) - 1, t)
            for pos, (idx, a, t) in enumerate(grp)
        )
        sec_html += (
            '<tr><td style="padding:0;"><table role="presentation" cellpadding="0" '
            f'cellspacing="0" border="0" width="100%">{rows}</table></td></tr>'
        )

    next_week_clean = (next_week or "").strip()
    next_week_html = ""
    if next_week_clean:
        next_week_html = f"""
        <tr>
          <td style="padding:32px 0 0 0;">
            <table role="presentation" cellpadding="0" cellspacing="0" border="0" width="100%"
                   style="background:{SURFACE};border-left:2px solid {ACCENT};">
              <tr>
                <td class="pad-card" style="padding:18px 22px;">
                  <div style="font-family:{MONO_EMAIL};font-size:10px;letter-spacing:0.2em;
                       text-transform:uppercase;color:{ACCENT};font-weight:bold;padding-bottom:6px;">
                    NEXT ISSUE &nbsp;&middot;&nbsp; 다음 호 예고
                  </div>
                  <div style="font-family:{SERIF_EMAIL};font-size:14px;line-height:1.7;
                       color:{BODY};word-break:keep-all;">
                    {esc(next_week_clean)}
                  </div>
                </td>
              </tr>
            </table>
          </td>
        </tr>"""

    footer_cta = ""
    if web_url:
        footer_cta = (
            f'<div style="padding-top:10px;">'
            f'<a href="{esc(web_url)}" target="_blank" rel="noopener noreferrer" '
            f'style="font-family:{SANS_EMAIL};font-size:11.5px;color:{ACCENT};font-weight:700;'
            f'text-decoration:none;border-bottom:1px solid {ACCENT};padding-bottom:1px;">'
            f'웹 매거진으로 읽기 &#8599;</a>'
            f' &nbsp;&middot;&nbsp; '
            f'<a href="{SITE_HOME}" target="_blank" rel="noopener noreferrer" '
            f'style="font-family:{SANS_EMAIL};font-size:11.5px;color:{MUTED};text-decoration:none;">'
            f'가판대 보기</a>'
            f'</div>'
        )

    return f"""<!doctype html>
<html lang="ko">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="color-scheme" content="light">
<meta name="supported-color-schemes" content="light">
<title>LIFE &amp; No. {issue_no:02d} &middot; {esc(clean_title or subtitle)}</title>
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Cormorant+Garamond:ital,wght@0,600;0,700;1,600&family=IBM+Plex+Mono:wght@400;500&family=Noto+Sans+KR:wght@400;500;600;700&family=Noto+Serif+KR:wght@400;600;700&display=swap" rel="stylesheet">
<style>
  body {{ -webkit-font-smoothing: antialiased; }}
  a:focus:not(:focus-visible) {{ outline: none; }}
  @media only screen and (max-width: 620px) {{
    .outer-pad {{ padding: 14px 10px 28px 10px !important; }}
    .sheet-pad {{ padding: 20px 18px 28px 18px !important; }}
    .pad-card {{ padding: 18px 18px !important; }}
    .h-lead {{ font-size: 20px !important; line-height: 1.36 !important; }}
    .h-item {{ font-size: 17px !important; line-height: 1.4 !important; }}
  }}
</style>
</head>
<body style="margin:0;padding:0;background:{DESK};color:{INK};-webkit-text-size-adjust:100%;">
<div style="display:none;font-size:1px;color:{DESK};line-height:1px;max-height:0;
     max-width:0;opacity:0;overflow:hidden;">{esc(preheader)}</div>

<table role="presentation" cellpadding="0" cellspacing="0" border="0" width="100%"
       style="background:{DESK};margin:0;padding:0;">
  <tr>
    <td align="center" class="outer-pad" style="padding:26px 14px 44px 14px;">

      <table role="presentation" cellpadding="0" cellspacing="0" border="0"
             width="648" style="width:100%;max-width:648px;background:{PAPER};border:1px solid {RULE};">
        <tr>
          <td class="sheet-pad" style="padding:26px 24px 36px 24px;">

            <table role="presentation" cellpadding="0" cellspacing="0" border="0" width="100%">
              <!-- utility bar -->
              <tr>
                <td style="padding:0 0 10px 0;">
                  <table role="presentation" cellpadding="0" cellspacing="0" border="0" width="100%">
                    <tr>
                      <td style="font-family:{MONO_EMAIL};font-size:10px;letter-spacing:0.18em;
                          text-transform:uppercase;color:{MUTED};">
                        {esc(subtitle)} &nbsp;&middot;&nbsp; SEOUL
                      </td>
                      <td align="right">{top_web_link}</td>
                    </tr>
                  </table>
                </td>
              </tr>

              <!-- issue folio -->
              <tr>
                <td style="padding:10px 0;border-top:2px solid {INK};border-bottom:1px solid {RULE};">
                  <table role="presentation" cellpadding="0" cellspacing="0" border="0" width="100%">
                    <tr>
                      <td style="font-family:{MONO_EMAIL};font-size:11px;letter-spacing:0.18em;
                          text-transform:uppercase;color:{ACCENT};font-weight:bold;">
                        NO. {issue_no:02d}
                      </td>
                      <td align="right" style="font-family:{MONO_EMAIL};font-size:10.5px;
                          letter-spacing:0.14em;text-transform:uppercase;color:{MUTED};">
                        {date_kr} ({wd_en})
                      </td>
                    </tr>
                  </table>
                </td>
              </tr>

              {masthead_html}
              {cover_html}
              {deck_block}
              {lead_html}
              {sec_html}
              {next_week_html}

              <!-- colophon -->
              <tr>
                <td style="padding:36px 0 0 0;">
                  <table role="presentation" cellpadding="0" cellspacing="0" border="0" width="100%"
                         style="border-top:2px solid {INK};">
                    <tr>
                      <td style="padding:18px 0 0 0;font-family:{SANS_EMAIL};font-size:11.5px;
                          line-height:1.75;color:{MUTED};">
                        <strong style="font-family:{DISPLAY_EMAIL};font-size:15px;color:{INK};
                                letter-spacing:0.04em;">LIFE &amp;</strong>
                        &nbsp;&mdash;&nbsp; {esc(subtitle)}<br>
                        {ARRIVAL_LINE}
                        {footer_cta}
                      </td>
                      <td align="right" valign="top" style="padding:20px 0 0 0;font-family:{MONO_EMAIL};
                          font-size:10px;line-height:1.6;letter-spacing:0.16em;
                          text-transform:uppercase;color:{MUTED};white-space:nowrap;">
                        {DESK_LABEL}<br>NO. {issue_no:02d}
                      </td>
                    </tr>
                  </table>
                </td>
              </tr>
            </table>

          </td>
        </tr>
      </table>

    </td>
  </tr>
</table>
</body>
</html>"""


def render_reader_web(
    articles: list[Article],
    issue: ComposedIssue,
    issue_no: int,
    issue_date: datetime | date,
    subtitle: str = "Weekend Papers",
    images: dict | None = None,
    file_paths: dict | None = None,
    next_week: str = "",
    web_url: str = "",
    season: str = "",
    lead_locked: bool = False,
) -> str:
    """Return the full responsive LIFE & web magazine issue sheet (docs/issues/)."""
    del web_url, season, lead_locked
    n = len(articles)
    date_kr = f"{issue_date.year}. {issue_date.month:02d}. {issue_date.day:02d}"
    wd_kr = _WEEKDAYS_KR[issue_date.weekday()]
    web_titles = issue.titles_for("web") if hasattr(issue, "titles_for") else []
    titles = [
        (web_titles[i] if i < len(web_titles) and web_titles[i] else None)
        or a.korean_title
        or a.title
        for i, a in enumerate(articles)
    ]

    clean_title = clean_cover_line(issue.cover_line) or f"LIFE & No. {issue_no:02d}"
    hero_title_html = _cover_lines_html(issue.cover_line or clean_title)
    standfirst = (issue.standfirst or "").strip()
    cover_src, is_clean_cover = _pick_web_cover(images, file_paths)
    toc_meta = " || ".join(titles[:4])

    rest_items = [(i, articles[i - 1], titles[i - 1]) for i in range(2, n + 1)]
    life_grp, travel_grp, brief_grp = _group_rest(rest_items)
    life_count = len(life_grp) + (1 if n >= 1 and articles[0].topic in LIFESTYLE_TOPICS else 0)
    other_count = n - life_count

    if cover_src and is_clean_cover:
        hero_html = f"""
      <figure class="life-hero life-hero-clean">
        <img src="{esc(cover_src)}" alt="LIFE &amp; No. {issue_no:02d} 표지 사진" loading="eager">
        <div class="cover-scrim-top-only" aria-hidden="true"></div>
        <div class="life-hero-overlay life-hero-overlay-top">
          <div class="life-cover-top">
            <div class="life-hero-logo">LIFE <span class="amp">&amp;</span></div>
            <div class="life-cover-stamp">NO. {issue_no:02d} &middot; SEOUL</div>
          </div>
        </div>
      </figure>
      <div class="life-hero-caption-head">
        <div class="life-hero-kicker life-hero-kicker-dark">COVER STORY &middot; {date_kr}</div>
        <h1 class="life-hero-title life-hero-title-dark">{hero_title_html}</h1>
      </div>"""
    elif cover_src:
        hero_html = f"""
      <figure class="life-hero-stamped">
        <img src="{esc(cover_src)}" alt="{esc(clean_title)}" loading="eager">
        <h1 class="sr-only">{esc(clean_title)}</h1>
      </figure>"""
    else:
        hero_html = f"""
      <div class="life-hero-typo">
        <div class="life-hero-logo life-hero-logo-dark">LIFE <span class="amp-dark">&amp;</span></div>
        <div class="life-hero-kicker life-hero-kicker-dark">COVER STORY &middot; NO. {issue_no:02d}</div>
        <h1 class="life-hero-title life-hero-title-dark">{hero_title_html}</h1>
      </div>"""

    lead_html = ""
    if n >= 1:
        a0, t0 = articles[0], titles[0]
        n0 = (a0.digest_note or "").strip()
        note0_html = f'<p class="life-note">{esc(n0)}</p>' if n0 else ""
        lead_html = f"""
      <section class="life-lead" id="story-01" aria-label="커버스토리">
        <div class="life-lead-num" aria-hidden="true">01</div>
        <div>
          <div class="life-cat">{_section_label(a0.topic)} <span class="sub">&middot; {esc(_topic_label(a0.topic))}</span></div>
          <h2 class="life-lead-title">
            <a href="{esc(a0.link)}" target="_blank" rel="noopener noreferrer">{esc(t0)}</a>
          </h2>
          {note0_html}
          <div class="life-meta-row">
            <span>{esc(_format_source(a0))}</span>
            <a class="life-read" href="{esc(a0.link)}" target="_blank" rel="noopener noreferrer">원문 보기 &#8599;</a>
          </div>
        </div>
      </section>"""

    def render_card(idx: int, a: Article, t: str, span_full: bool = False) -> str:
        note = (a.digest_note or "").strip()
        note_html = f'<p class="life-note">{esc(note)}</p>' if note else ""
        cls = "life-card span-full" if span_full else "life-card"
        return f"""        <article class="{cls}" id="story-{idx:02d}">
          <div>
            <div class="life-card-num">{idx:02d}</div>
            <div class="life-cat">{esc(_topic_label(a.topic))}</div>
            <h3 class="life-card-title">
              <a href="{esc(a.link)}" target="_blank" rel="noopener noreferrer">{esc(t)}</a>
            </h3>
            {note_html}
          </div>
          <div class="life-meta-row">
            <span>{esc(_format_source(a))}</span>
            <a class="life-read" href="{esc(a.link)}" target="_blank" rel="noopener noreferrer">원문 보기 &#8599;</a>
          </div>
        </article>"""

    sections_parts: list[str] = []
    if life_grp:
        cards = "\n".join(
            render_card(idx, a, t, len(life_grp) % 2 == 1 and pos == len(life_grp) - 1)
            for pos, (idx, a, t) in enumerate(life_grp)
        )
        sections_parts.append(f"""
      <section aria-label="LIFESTYLE">
        <div class="life-sec-head">
          <span class="en">LIFESTYLE</span>
          <span class="kr">몸과 일상의 리듬</span>
        </div>
        <div class="life-grid">
{cards}
        </div>
      </section>""")

    if travel_grp:
        cards = "\n".join(
            render_card(idx, a, t, len(travel_grp) % 2 == 1 and pos == len(travel_grp) - 1)
            for pos, (idx, a, t) in enumerate(travel_grp)
        )
        sections_parts.append(f"""
      <section aria-label="LEISURE &amp; TRAVEL">
        <div class="life-sec-head">
          <span class="en">LEISURE &amp; TRAVEL</span>
          <span class="kr">길 위의 발견과 문화</span>
        </div>
        <div class="life-grid">
{cards}
        </div>
      </section>""")

    if brief_grp:
        rows = []
        for idx, a, t in brief_grp:
            note = (a.digest_note or "").strip()
            note_html = f'<p class="life-brief-note">{esc(note)}</p>' if note else ""
            rows.append(f"""        <article class="life-brief" id="story-{idx:02d}">
          <span class="life-brief-num">{idx:02d}</span>
          <div>
            <h3 class="life-brief-title"><a href="{esc(a.link)}" target="_blank" rel="noopener noreferrer">{esc(t)}</a></h3>
            {note_html}
          </div>
          <div class="life-brief-right">
            <span>{esc(_format_source(a))}</span>
            <a class="life-read" href="{esc(a.link)}" target="_blank" rel="noopener noreferrer">원문 &#8599;</a>
          </div>
        </article>""")
        sections_parts.append(f"""
      <section aria-label="SHORT READS">
        <div class="life-sec-head">
          <span class="en">SHORT READS</span>
          <span class="kr">그 밖에 담아둔 이야기</span>
        </div>
        <div class="life-briefs">
{chr(10).join(rows)}
        </div>
      </section>""")

    next_week_clean = (next_week or "").strip()
    next_html = ""
    if next_week_clean:
        next_html = f"""
      <aside class="life-next" aria-label="다음 호 예고">
        <div class="life-next-label">NEXT ISSUE &middot; 다음 호 예고</div>
        <p class="life-next-copy">{esc(next_week_clean)}</p>
      </aside>"""

    return f"""<!doctype html>
<html lang="ko">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>LIFE &amp; No. {issue_no:02d} &mdash; {esc(clean_title)}</title>
<meta name="description" content="{esc(standfirst or clean_title)}">
<meta name="mag-brand" content="LIFE &amp;">
<meta name="mag-no" content="No. {issue_no:02d}">
<meta name="mag-date" content="{date_kr}">
<meta name="mag-title" content="{esc(clean_title)}">
<meta name="mag-standfirst" content="{esc(standfirst)}">
<meta name="mag-cover" content="{esc(cover_src)}">
<meta name="mag-clean" content="{'1' if is_clean_cover else '0'}">
<meta name="mag-season" content="">
<meta name="mag-count" content="{n}">
<meta name="mag-toc" content="{esc(toc_meta)}">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Cormorant+Garamond:ital,wght@0,500;0,600;0,700;1,600&family=IBM+Plex+Mono:wght@400;500&family=Noto+Sans+KR:wght@400;500;600;700&family=Noto+Serif+KR:wght@400;600;700&display=swap" rel="stylesheet">
<style>
  @font-face {{
    font-family: 'NanumMyeongjoLocal';
    src: url('../fonts/NanumMyeongjo-Regular.woff2') format('woff2');
    font-weight: 400; font-style: normal; font-display: swap;
  }}
  @font-face {{
    font-family: 'NanumMyeongjoLocal';
    src: url('../fonts/NanumMyeongjo-Bold.woff2') format('woff2');
    font-weight: 700; font-style: normal; font-display: swap;
  }}
  :root {{
    --desk: {DESK};
    --paper: {PAPER};
    --surface: {SURFACE};
    --ink: {INK};
    --body: {BODY};
    --muted: {MUTED};
    --rule: {RULE};
    --accent: {ACCENT};
    --font-display: 'Cormorant Garamond', 'Noto Serif KR', 'NanumMyeongjoLocal', Georgia, serif;
    --font-serif: 'Noto Serif KR', 'NanumMyeongjoLocal', 'AppleMyungjo', Georgia, serif;
    --font-sans: 'Noto Sans KR', 'Apple SD Gothic Neo', 'Malgun Gothic', sans-serif;
    --font-mono: 'IBM Plex Mono', ui-monospace, SFMono-Regular, Menlo, Consolas, 'Noto Sans KR', 'Apple SD Gothic Neo', 'Malgun Gothic', monospace;
  }}
  *, *::before, *::after {{ box-sizing: border-box; }}
  html {{ scroll-behavior: smooth; background: var(--desk); }}
  body {{
    margin: 0;
    padding: 28px 18px 56px;
    background: var(--desk);
    color: var(--ink);
    font-family: var(--font-serif);
    -webkit-font-smoothing: antialiased;
    text-rendering: optimizeLegibility;
  }}
  a {{ color: inherit; }}
  a:focus:not(:focus-visible) {{ outline: none; }}
  .sr-only {{
    position: absolute; width: 1px; height: 1px; padding: 0; margin: -1px;
    overflow: hidden; clip: rect(0,0,0,0); white-space: nowrap; border: 0;
  }}

  /* Printed magazine sheet */
  .sheet {{
    max-width: 960px;
    margin: 0 auto;
    background: var(--paper);
    border: 1px solid #DDD5C7;
    box-shadow: 0 18px 48px rgba(23, 22, 20, 0.08);
  }}
  .life-in {{
    padding: 28px 48px 52px;
  }}

  /* Single crisp top folio (no duplicate stacked logo) */
  .life-folio {{
    display: grid;
    grid-template-columns: 1fr auto 1fr;
    align-items: center;
    gap: 12px;
    padding-bottom: 14px;
    border-top: 2px solid var(--ink);
    border-bottom: 1px solid var(--rule);
    padding-top: 11px;
    font-family: var(--font-mono);
    font-size: 10.5px;
    letter-spacing: 0.16em;
    text-transform: uppercase;
    color: var(--muted);
  }}
  .life-back {{
    justify-self: start;
    font-family: var(--font-sans);
    font-size: 12px;
    font-weight: 500;
    letter-spacing: 0;
    color: var(--ink);
    text-decoration: none;
    transition: color 0.15s ease;
  }}
  .life-back:hover {{ color: var(--accent); }}
  .life-folio .accent {{ color: var(--accent); font-weight: 500; }}
  .life-folio-right {{ text-align: right; }}

  /* Full-bleed hero inside sheet — fits cleanly inside a laptop viewport */
  .life-hero {{
    position: relative;
    margin: 20px 0 0;
    aspect-ratio: 16 / 9.2;
    max-height: 70vh;
    min-height: 340px;
    width: 100%;
    overflow: hidden;
    background: #181715;
  }}
  .life-hero img {{
    width: 100%;
    height: 100%;
    object-fit: cover;
    object-position: 60% 54%;
    display: block;
  }}
  .cover-scrim-life {{
    position: absolute;
    inset: 0;
    background:
      radial-gradient(ellipse 76% 58% at 22% 90%, rgba(12, 11, 9, 0.72) 0%, rgba(12, 11, 9, 0) 72%),
      linear-gradient(180deg, rgba(14, 13, 11, 0.64) 0%, rgba(14, 13, 11, 0.10) 34%, rgba(14, 13, 11, 0.10) 50%, rgba(12, 11, 9, 0.90) 100%);
  }}
  .life-hero-overlay {{
    position: absolute;
    inset: 0;
    padding: clamp(22px, 3.6vw, 38px) clamp(22px, 4vw, 42px);
    display: flex;
    flex-direction: column;
    justify-content: space-between;
    color: #FAF7F1;
  }}
  .life-cover-top {{
    display: flex;
    align-items: flex-start;
    justify-content: space-between;
    gap: 12px;
  }}
  .life-hero-logo {{
    font-family: var(--font-display);
    font-weight: 700;
    font-size: clamp(42px, 6.8vw, 76px);
    line-height: 0.86;
    letter-spacing: -0.02em;
    text-shadow: 0 2px 14px rgba(0, 0, 0, 0.35);
  }}
  .life-hero-logo .amp {{
    font-style: italic;
    font-weight: 600;
    color: #E7CEAE;
  }}
  .life-hero-logo-dark {{ color: var(--ink); text-shadow: none; margin-bottom: 24px; }}
  .amp-dark {{ font-style: italic; font-weight: 600; color: var(--accent); }}
  .life-cover-stamp {{
    font-family: var(--font-mono);
    font-size: 10px;
    letter-spacing: 0.16em;
    text-transform: uppercase;
    padding: 5px 9px;
    border: 1px solid rgba(250, 247, 241, 0.45);
    color: rgba(250, 247, 241, 0.92);
    white-space: nowrap;
  }}
  .life-hero-kicker {{
    font-family: var(--font-mono);
    font-size: 10.5px;
    font-weight: 500;
    letter-spacing: 0.2em;
    text-transform: uppercase;
    color: #F0DAC0;
    margin-bottom: 10px;
    text-shadow: 0 1px 10px rgba(0, 0, 0, 0.65);
  }}
  .life-hero-kicker-dark {{ color: var(--accent); text-shadow: none; }}
  .life-hero-title {{
    margin: 0;
    font-family: var(--font-serif);
    font-weight: 600;
    font-size: clamp(24px, 3.4vw, 38px);
    line-height: 1.3;
    letter-spacing: -0.026em;
    word-break: keep-all;
    overflow-wrap: break-word;
    max-width: 16em;
    text-wrap: balance;
    text-shadow: 0 2px 16px rgba(0, 0, 0, 0.52);
  }}
  .life-hero-title-dark {{ color: var(--ink); text-shadow: none; max-width: none; }}
  .life-masthead-bar {{
    display: flex;
    align-items: flex-end;
    justify-content: space-between;
    gap: 12px;
    padding: 22px 0 14px;
    border-bottom: 1px solid var(--rule);
  }}
  .life-hero-logo-paper {{
    color: var(--ink);
    text-shadow: none;
    font-size: clamp(38px, 5.8vw, 64px);
  }}
  .life-masthead-sub {{
    font-family: var(--font-mono);
    font-size: 10.5px;
    letter-spacing: 0.2em;
    text-transform: uppercase;
    color: var(--muted);
    padding-bottom: 5px;
    white-space: nowrap;
  }}
  .life-hero-clean {{
    aspect-ratio: 16 / 9;
    max-height: 72vh;
    min-height: 240px;
    margin: 18px 0 0;
  }}
  .life-hero-clean img {{ object-position: center center; }}
  .cover-scrim-top-only {{
    position: absolute;
    inset: 0;
    pointer-events: none;
    background: linear-gradient(180deg, rgba(14, 13, 11, 0.34) 0%, rgba(14, 13, 11, 0.08) 26%, rgba(14, 13, 11, 0) 44%);
  }}
  .life-hero-overlay-top {{
    justify-content: flex-start;
    pointer-events: none;
  }}
  .life-hero-caption-head {{
    padding: 24px 0 4px;
  }}
  .life-hero-stamped {{ margin: 20px 0 0; }}
  .life-hero-stamped img {{ width: 100%; height: auto; display: block; }}
  .life-hero-typo {{
    margin: 20px 0 0;
    padding: 40px 38px;
    background: var(--surface);
    border-left: 4px solid var(--accent);
  }}

  /* 2-column standfirst + editorial spec deck bar */
  .life-deck-bar {{
    display: grid;
    grid-template-columns: 1.6fr 1fr;
    gap: 32px;
    padding: 26px 0;
    border-bottom: 1px solid var(--ink);
    align-items: start;
  }}
  .life-deck-text {{
    margin: 0;
    font-family: var(--font-serif);
    font-size: 16.5px;
    line-height: 1.8;
    color: var(--ink);
    word-break: keep-all;
  }}
  .life-deck-meta {{
    border-left: 1px solid var(--rule);
    padding-left: 24px;
    display: flex;
    flex-direction: column;
    gap: 7px;
    font-family: var(--font-sans);
    font-size: 12px;
    color: var(--muted);
  }}
  .life-deck-meta div {{
    display: flex;
    justify-content: space-between;
    gap: 10px;
    border-bottom: 1px dotted var(--rule);
    padding-bottom: 5px;
  }}
  .life-deck-meta div:last-child {{ border-bottom: 0; padding-bottom: 0; }}
  .life-deck-meta b {{ color: var(--ink); font-weight: 600; }}

  /* Lead Feature 01 */
  .life-lead {{
    margin-top: 32px;
    padding: 30px 34px;
    background: var(--surface);
    border-left: 3px solid var(--accent);
    display: grid;
    grid-template-columns: 76px 1fr;
    gap: 20px;
    align-items: start;
  }}
  .life-lead-num {{
    font-family: var(--font-display);
    font-size: 64px;
    font-weight: 500;
    line-height: 0.84;
    color: var(--accent);
  }}
  .life-cat {{
    font-family: var(--font-sans);
    font-size: 11px;
    font-weight: 600;
    letter-spacing: 0.06em;
    color: var(--accent);
    margin-bottom: 8px;
  }}
  .life-cat .sub {{ color: var(--muted); font-weight: 400; }}
  .life-lead-title {{
    margin: 0 0 12px;
    font-family: var(--font-serif);
    font-size: clamp(22px, 2.9vw, 29px);
    font-weight: 700;
    line-height: 1.34;
    letter-spacing: -0.025em;
    word-break: keep-all;
  }}
  .life-lead-title a,
  .life-card-title a,
  .life-brief-title a {{
    text-decoration: none;
    transition: color 0.15s ease;
  }}
  .life-lead-title a:hover,
  .life-card-title a:hover,
  .life-brief-title a:hover {{ color: var(--accent); }}
  .life-note {{
    margin: 0 0 14px;
    font-family: var(--font-serif);
    font-size: 14.5px;
    line-height: 1.78;
    color: var(--body);
    word-break: keep-all;
  }}
  .life-meta-row {{
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 10px;
    font-family: var(--font-sans);
    font-size: 11.5px;
    color: var(--muted);
  }}
  .life-read {{
    font-family: var(--font-sans);
    font-size: 11.5px;
    font-weight: 600;
    color: var(--ink);
    text-decoration: none;
    border-bottom: 1px solid var(--rule);
    padding-bottom: 1px;
    transition: color 0.15s ease, border-color 0.15s ease;
  }}
  .life-read:hover {{ color: var(--accent); border-color: var(--accent); }}

  /* Section Bar & 2-col Editorial Grid */
  .life-sec-head {{
    margin-top: 42px;
    padding: 10px 0 12px;
    border-top: 2px solid var(--ink);
    border-bottom: 1px solid var(--rule);
    display: flex;
    align-items: baseline;
    justify-content: space-between;
    gap: 12px;
  }}
  .life-sec-head .en {{
    font-family: var(--font-mono);
    font-size: 11px;
    font-weight: 500;
    letter-spacing: 0.18em;
    text-transform: uppercase;
    color: var(--ink);
  }}
  .life-sec-head .kr {{
    font-family: var(--font-sans);
    font-size: 12px;
    color: var(--muted);
  }}
  .life-grid {{
    display: grid;
    grid-template-columns: 1fr 1fr;
  }}
  .life-card {{
    padding: 28px 26px 28px 0;
    border-bottom: 1px solid var(--rule);
    display: flex;
    flex-direction: column;
    justify-content: space-between;
  }}
  .life-card:nth-child(even) {{
    padding: 28px 0 28px 26px;
    border-left: 1px solid var(--rule);
  }}
  .life-card.span-full {{
    grid-column: 1 / -1;
    padding: 26px 0;
    border-left: 0;
  }}
  .life-card-num {{
    font-family: var(--font-mono);
    font-size: 11px;
    color: var(--accent);
    letter-spacing: 0.1em;
    margin-bottom: 6px;
  }}
  .life-card-title {{
    margin: 0 0 11px;
    font-family: var(--font-serif);
    font-size: 19.5px;
    font-weight: 600;
    line-height: 1.4;
    letter-spacing: -0.02em;
    word-break: keep-all;
  }}

  /* Short Reads */
  .life-briefs {{ margin-top: 4px; }}
  .life-brief {{
    display: grid;
    grid-template-columns: 36px 1fr auto;
    gap: 14px;
    align-items: baseline;
    padding: 18px 0;
    border-bottom: 1px solid var(--rule);
  }}
  .life-brief-num {{
    font-family: var(--font-mono);
    font-size: 11px;
    color: var(--muted);
  }}
  .life-brief-title {{
    margin: 0;
    font-family: var(--font-serif);
    font-size: 16.5px;
    font-weight: 600;
    line-height: 1.44;
    word-break: keep-all;
  }}
  .life-brief-note {{
    margin: 6px 0 0;
    font-size: 13.5px;
    line-height: 1.68;
    color: var(--body);
    word-break: keep-all;
  }}
  .life-brief-right {{
    display: flex;
    align-items: center;
    gap: 12px;
    font-family: var(--font-sans);
    font-size: 11.5px;
    color: var(--muted);
    white-space: nowrap;
  }}

  /* Next issue preview */
  .life-next {{
    margin-top: 40px;
    padding: 22px 26px;
    background: var(--surface);
    border-left: 3px solid var(--accent);
  }}
  .life-next-label {{
    font-family: var(--font-mono);
    font-size: 10px;
    letter-spacing: 0.2em;
    text-transform: uppercase;
    color: var(--accent);
    margin-bottom: 7px;
  }}
  .life-next-copy {{
    margin: 0;
    font-size: 15px;
    line-height: 1.75;
    color: var(--body);
    word-break: keep-all;
  }}

  /* Colophon */
  .life-colophon {{
    margin-top: 48px;
    padding-top: 22px;
    border-top: 2px solid var(--ink);
    display: flex;
    justify-content: space-between;
    align-items: center;
    gap: 18px;
    flex-wrap: wrap;
    font-family: var(--font-sans);
    font-size: 12px;
    line-height: 1.75;
    color: var(--muted);
  }}
  .life-colophon strong {{
    font-family: var(--font-display);
    font-size: 17px;
    letter-spacing: 0.04em;
    color: var(--ink);
  }}
  .life-archive-btn {{
    display: inline-block;
    padding: 8px 16px;
    border: 1px solid var(--ink);
    font-size: 12px;
    font-weight: 500;
    color: var(--ink);
    text-decoration: none;
    transition: background 0.15s ease, color 0.15s ease;
  }}
  .life-archive-btn:hover {{ background: var(--ink); color: var(--paper); }}

  @media (max-width: 760px) {{
    body {{ padding: 0; background: var(--paper); }}
    .sheet {{ border: 0; box-shadow: none; }}
    .life-in {{ padding: 18px 18px 40px; }}
    .life-hero {{ aspect-ratio: 4 / 3; max-height: none; min-height: 220px; margin-top: 14px; }}
    .life-hero-clean {{ aspect-ratio: 16 / 10; min-height: 190px; }}
    .life-masthead-bar {{ padding: 16px 0 10px; }}
    .life-hero-caption-head {{ padding: 18px 0 2px; }}
    .life-cover-stamp {{ display: none; }}
    .life-deck-bar {{ grid-template-columns: 1fr; gap: 18px; padding: 20px 0; }}
    .life-deck-meta {{ border-left: 0; border-top: 1px solid var(--rule); padding: 14px 0 0; }}
    .life-lead {{ grid-template-columns: 1fr; gap: 8px; padding: 22px 20px; }}
    .life-lead-num {{ font-size: 46px; }}
    .life-grid {{ grid-template-columns: 1fr; }}
    .life-card, .life-card:nth-child(even) {{
      padding: 22px 0;
      border-left: 0;
    }}
    .life-brief {{ grid-template-columns: 30px 1fr; }}
    .life-brief-right {{ grid-column: 2; padding-top: 4px; }}
  }}
</style>
</head>
<body>
  <article class="sheet">
    <div class="life-in">
      <nav class="life-folio" aria-label="매거진 상단 이동">
        <a class="life-back" href="../index.html">&larr; 가판대</a>
        <span class="accent">NO. {issue_no:02d}</span>
        <span class="life-folio-right">{date_kr} &middot; SEOUL</span>
      </nav>
{hero_html}

      <section class="life-deck-bar" aria-label="이번 호 소개">
        <p class="life-deck-text">{esc(standfirst or clean_title)}</p>
        <div class="life-deck-meta">
          <div><span>발행 호수</span><b>No. {issue_no:02d}</b></div>
          <div><span>수록 편수</span><b>총 {n}편</b></div>
          <div><span>발행일</span><b>{date_kr} ({wd_kr})</b></div>
          <div><span>섹션</span><b>라이프 {life_count} &middot; 여행&middot;기타 {other_count}</b></div>
        </div>
      </section>
{lead_html}
{''.join(sections_parts)}
{next_html}

      <footer class="life-colophon">
        <div>
          <strong>LIFE &amp;</strong> &mdash; {esc(subtitle)}<br>
          {ARRIVAL_LINE} &middot; {DESK_LABEL}
        </div>
        <a class="life-archive-btn" href="../index.html">&larr; 가판대로 돌아가기</a>
      </footer>
    </div>
  </article>
</body>
</html>"""
