"""HTML email & responsive web magazine rendering for LIFE &.

Palette (warm ivory contemporary editorial):
  paper   #F7F4EE    surface #EFEAE0    ink   #171614
  body    #3A352F    muted   #766F64    rule  #D8D1C4
  accent  #9E4A34    (Terracotta Brick — AA contrast >= 5.5:1 on #F7F4EE)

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

SERIF = "'AppleMyungjo', 'NanumMyeongjo', 'Batang', Georgia, 'Times New Roman', serif"
SANS = "'Apple SD Gothic Neo', 'Malgun Gothic', 'Noto Sans KR', Arial, sans-serif"
MONO = "'IBM Plex Mono', 'SFMono-Regular', Consolas, 'Courier New', monospace"

LIFESTYLE_TOPICS = {"sleep", "food", "move", "mind", "skin", "health"}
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


def _section_label_plain(topic: str) -> str:
    return "LIFESTYLE" if topic in LIFESTYLE_TOPICS else "LEISURE & TRAVEL"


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


def _email_lead_card(a: Article, title: str) -> str:
    note = (a.digest_note or "").strip()
    note_html = ""
    if note:
        note_html = (
            f'<div style="font-family:{SERIF};font-size:15px;line-height:1.7;'
            f'color:{BODY};padding-bottom:14px;word-break:keep-all;">{esc(note)}</div>'
        )
    source = esc(_format_source(a))
    tlabel = esc(topic_label(a.topic))
    return f"""
      <tr>
        <td style="padding:26px 0 0 0;">
          <table role="presentation" cellpadding="0" cellspacing="0" border="0" width="100%"
                 style="background:{SURFACE};border-top:2px solid {INK};border-bottom:1px solid {RULE};">
            <tr>
              <td class="pad-card" style="padding:24px 26px 24px 26px;">
                <div style="font-family:{MONO};font-size:10px;line-height:16px;
                     letter-spacing:0.2em;text-transform:uppercase;color:{ACCENT};
                     font-weight:bold;padding-bottom:10px;">
                  COVER STORY &nbsp;&middot;&nbsp; 01 &nbsp;&middot;&nbsp; {tlabel}
                </div>
                <a href="{esc(a.link)}" target="_blank" rel="noopener noreferrer"
                   style="text-decoration:none;color:{INK};">
                  <div class="h-lead" style="font-family:{SERIF};font-size:24px;line-height:1.32;
                       font-weight:700;letter-spacing:-0.015em;color:{INK};
                       padding-bottom:10px;word-break:keep-all;">
                    {esc(title)}
                  </div>
                </a>
                {note_html}
                <div style="font-family:{SANS};font-size:12px;line-height:18px;color:{MUTED};">
                  {source} &nbsp;&middot;&nbsp;
                  <a href="{esc(a.link)}" target="_blank" rel="noopener noreferrer"
                     style="color:{ACCENT};font-weight:700;text-decoration:none;
                     border-bottom:1px solid {ACCENT};padding-bottom:1px;">기사 읽기 &rarr;</a>
                </div>
              </td>
            </tr>
          </table>
        </td>
      </tr>"""


def _email_article_row(a: Article, index: int, first: bool, last: bool, title: str) -> str:
    top_pad = "20px" if first else "22px"
    bot_pad = "10px" if last else "22px"
    border = "" if last else f"border-bottom:1px solid {RULE};"
    note = (a.digest_note or "").strip()
    note_html = ""
    if note:
        note_html = (
            f'<div style="font-family:{SERIF};font-size:14.5px;line-height:1.68;'
            f'color:{BODY};padding-bottom:10px;word-break:keep-all;">{esc(note)}</div>'
        )
    source = esc(_format_source(a))
    tlabel = esc(topic_label(a.topic))
    return f"""
      <tr>
        <td style="padding:{top_pad} 0 {bot_pad} 0;{border}">
          <table role="presentation" cellpadding="0" cellspacing="0" border="0" width="100%">
            <tr>
              <td width="38" valign="top" style="padding:3px 0 0 0;
                  font-family:Georgia, 'Times New Roman', serif;font-size:16px;
                  line-height:20px;font-weight:700;color:{ACCENT};">
                {index:02d}
              </td>
              <td valign="top">
                <div style="font-family:{MONO};font-size:10px;line-height:15px;
                     letter-spacing:0.16em;text-transform:uppercase;color:{MUTED};
                     padding-bottom:6px;">
                  {_section_label(a.topic)} &nbsp;&middot;&nbsp; {tlabel}
                </div>
                <a href="{esc(a.link)}" target="_blank" rel="noopener noreferrer"
                   style="text-decoration:none;color:{INK};">
                  <div class="h-item" style="font-family:{SERIF};font-size:19.5px;line-height:1.36;
                       font-weight:700;letter-spacing:-0.01em;color:{INK};
                       padding-bottom:8px;word-break:keep-all;">
                    {esc(title)}
                  </div>
                </a>
                {note_html}
                <div style="font-family:{SANS};font-size:12px;line-height:18px;color:{MUTED};">
                  {source} &nbsp;&middot;&nbsp;
                  <a href="{esc(a.link)}" target="_blank" rel="noopener noreferrer"
                     style="color:{ACCENT};text-decoration:none;
                     border-bottom:1px solid {ACCENT_SOFT};padding-bottom:1px;">원문 보기 &rarr;</a>
                </div>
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
    del season, lead_locked  # Accepted for symmetric call signature with Soli Deo.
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
            f'style="font-family:{SANS};font-size:11px;color:{MUTED};'
            f'text-decoration:none;border-bottom:1px solid {RULE};padding-bottom:1px;">'
            f'웹 매거진으로 보기 &#8599;</a>'
        )

    cover = (images or {}).get("cover")
    masthead_html = ""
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
    else:
        masthead_html = (
            f'<tr><td style="padding:26px 0 4px 0;">'
            f'<div style="font-family:Georgia, \'Times New Roman\', serif;font-size:58px;'
            f'line-height:0.94;font-weight:700;letter-spacing:-0.02em;color:{INK};">LIFE &amp;</div>'
            f'</td></tr>'
            f'<tr><td style="padding:6px 0 18px 0;border-bottom:1px solid {RULE};">'
            f'<div style="font-family:{MONO};font-size:10px;letter-spacing:0.28em;'
            f'text-transform:uppercase;color:{MUTED};">{esc(subtitle)}</div>'
            f'</td></tr>'
        )

    fallback_headline = ""
    if not cover and clean_title:
        fallback_headline = (
            f'<div style="font-family:{SERIF};font-size:30px;line-height:1.25;font-weight:700;'
            f'letter-spacing:-0.02em;color:{INK};padding:6px 0 10px 0;word-break:keep-all;">'
            f'{_cover_lines_html(issue.cover_line)}</div>'
        )

    standfirst_block = ""
    if standfirst or fallback_headline:
        sf_inner = ""
        if standfirst:
            sf_inner = (
                f'<div style="font-family:{SERIF};font-size:15.5px;line-height:1.72;'
                f'color:{BODY};word-break:keep-all;">{esc(standfirst)}</div>'
            )
        standfirst_block = f"""
        <tr>
          <td style="padding:20px 0 0 0;">
            <table role="presentation" cellpadding="0" cellspacing="0" border="0" width="100%"
                   style="border-left:3px solid {ACCENT};background:{SURFACE};">
              <tr>
                <td class="pad-card" style="padding:18px 22px 18px 22px;">
                  <div style="font-family:{MONO};font-size:10px;line-height:15px;
                       letter-spacing:0.22em;text-transform:uppercase;color:{ACCENT};
                       font-weight:bold;padding-bottom:6px;">
                    THIS ISSUE &nbsp;&middot;&nbsp; 이번 호
                  </div>
                  {fallback_headline}
                  {sf_inner}
                </td>
              </tr>
            </table>
          </td>
        </tr>"""

    lead_html = _email_lead_card(articles[0], titles[0]) if n >= 1 else ""
    rest = list(enumerate(zip(articles[1:], titles[1:]), 2))
    rest_rows = "".join(
        _email_article_row(a, idx, idx == 2, idx == n, t)
        for idx, (a, t) in rest
    )
    rest_block = ""
    if rest_rows:
        rest_block = f"""
        <tr>
          <td style="padding:36px 0 0 0;">
            <table role="presentation" cellpadding="0" cellspacing="0" border="0" width="100%"
                   style="border-bottom:1px solid {INK};">
              <tr>
                <td style="padding:0 0 10px 0;font-family:{MONO};font-size:10px;
                    letter-spacing:0.22em;text-transform:uppercase;color:{MUTED};">
                  INSIDE THIS ISSUE
                </td>
                <td align="right" style="padding:0 0 10px 0;font-family:{SANS};font-size:11px;
                    color:{MUTED};">
                  총 {n}편
                </td>
              </tr>
            </table>
          </td>
        </tr>
        <tr>
          <td style="padding:0;">
            <table role="presentation" cellpadding="0" cellspacing="0" border="0" width="100%">
              {rest_rows}
            </table>
          </td>
        </tr>"""

    next_week_clean = (next_week or "").strip()
    next_week_html = ""
    if next_week_clean:
        next_week_html = f"""
        <tr>
          <td style="padding:32px 0 0 0;">
            <table role="presentation" cellpadding="0" cellspacing="0" border="0" width="100%"
                   style="background:{SURFACE};border-top:1px solid {RULE};border-bottom:1px solid {RULE};">
              <tr>
                <td class="pad-card" style="padding:18px 22px 18px 22px;">
                  <div style="font-family:{MONO};font-size:10px;letter-spacing:0.22em;
                       text-transform:uppercase;color:{ACCENT};padding-bottom:6px;">
                    NEXT ISSUE &nbsp;&middot;&nbsp; 다음 호 예고
                  </div>
                  <div style="font-family:{SERIF};font-size:14.5px;line-height:1.65;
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
            f'style="font-family:{SANS};font-size:11.5px;color:{ACCENT};font-weight:700;'
            f'text-decoration:none;border-bottom:1px solid {ACCENT};padding-bottom:1px;">'
            f'웹 매거진으로 편하게 읽기 &#8599;</a>'
            f' &nbsp;&middot;&nbsp; '
            f'<a href="{SITE_HOME}" target="_blank" rel="noopener noreferrer" '
            f'style="font-family:{SANS};font-size:11.5px;color:{MUTED};text-decoration:none;">'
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
<style>
  @media only screen and (max-width: 620px) {{
    .outer-pad {{ padding: 18px 12px 32px 12px !important; }}
    .pad-card {{ padding: 18px 18px 18px 18px !important; }}
    .h-lead {{ font-size: 21px !important; line-height: 1.34 !important; }}
    .h-item {{ font-size: 18px !important; line-height: 1.38 !important; }}
  }}
</style>
</head>
<body style="margin:0;padding:0;background:{PAPER};color:{INK};-webkit-text-size-adjust:100%;">
<div style="display:none;font-size:1px;color:{PAPER};line-height:1px;max-height:0;
     max-width:0;opacity:0;overflow:hidden;">{esc(preheader)}</div>

<table role="presentation" cellpadding="0" cellspacing="0" border="0" width="100%"
       style="background:{PAPER};margin:0;padding:0;">
  <tr>
    <td align="center" class="outer-pad" style="padding:28px 16px 46px 16px;">

      <table role="presentation" cellpadding="0" cellspacing="0" border="0"
             width="600" style="width:100%;max-width:600px;background:{PAPER};">

        <!-- utility bar -->
        <tr>
          <td style="padding:0 0 10px 0;">
            <table role="presentation" cellpadding="0" cellspacing="0" border="0" width="100%">
              <tr>
                <td style="font-family:{MONO};font-size:10px;letter-spacing:0.18em;
                    text-transform:uppercase;color:{MUTED};">
                  {esc(subtitle)}
                </td>
                <td align="right">{top_web_link}</td>
              </tr>
            </table>
          </td>
        </tr>

        <!-- issue strip -->
        <tr>
          <td style="padding:11px 0;border-top:2px solid {INK};border-bottom:1px solid {RULE};">
            <table role="presentation" cellpadding="0" cellspacing="0" border="0" width="100%">
              <tr>
                <td style="font-family:{MONO};font-size:11px;letter-spacing:0.2em;
                    text-transform:uppercase;color:{ACCENT};font-weight:bold;">
                  NO. {issue_no:02d}
                </td>
                <td align="right" style="font-family:{MONO};font-size:11px;
                    letter-spacing:0.14em;text-transform:uppercase;color:{MUTED};">
                  {date_kr} ({wd_en}) &nbsp;&middot;&nbsp; SEOUL
                </td>
              </tr>
            </table>
          </td>
        </tr>

        {masthead_html}
        {cover_html}
        {standfirst_block}
        {lead_html}
        {rest_block}
        {next_week_html}

        <!-- colophon -->
        <tr>
          <td style="padding:34px 0 0 0;">
            <table role="presentation" cellpadding="0" cellspacing="0" border="0" width="100%"
                   style="border-top:2px solid {INK};">
              <tr>
                <td style="padding:18px 0 0 0;font-family:{SANS};font-size:11.5px;
                    line-height:1.7;color:{MUTED};">
                  <strong style="font-family:Georgia, 'Times New Roman', serif;color:{INK};
                          letter-spacing:0.04em;">LIFE &amp;</strong>
                  &nbsp;&mdash;&nbsp; {esc(subtitle)}<br>
                  {ARRIVAL_LINE}
                  {footer_cta}
                </td>
                <td align="right" valign="top" style="padding:20px 0 0 0;font-family:{MONO};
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
    """Return a full responsive web magazine edition stored under docs/issues/."""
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
    toc_meta = " || ".join(titles[:3])

    if cover_src and is_clean_cover:
        sf_tag = f'<p class="hero-stand">{esc(standfirst)}</p>' if standfirst else ""
        hero_html = f"""
    <figure class="hero-bleed">
      <img src="{esc(cover_src)}" alt="{esc(clean_title)}" loading="eager">
      <div class="hero-scrim" aria-hidden="true"></div>
      <figcaption class="hero-overlay">
        <span class="hero-bar" aria-hidden="true"></span>
        <div class="hero-eyebrow">COVER ISSUE &middot; NO. {issue_no:02d}</div>
        <h1 class="hero-title">{hero_title_html}</h1>
        {sf_tag}
      </figcaption>
    </figure>"""
    elif cover_src:
        sf_tag = f'<p class="hero-caption-stand">{esc(standfirst)}</p>' if standfirst else ""
        hero_html = f"""
    <figure class="hero-stamped">
      <img src="{esc(cover_src)}" alt="{esc(clean_title)}" loading="eager">
      <figcaption class="hero-caption">
        <h1 class="sr-only">{esc(clean_title)}</h1>
        {sf_tag}
      </figcaption>
    </figure>"""
    else:
        sf_tag = f'<p class="hero-typo-stand">{esc(standfirst)}</p>' if standfirst else ""
        hero_html = f"""
    <div class="hero-typo">
      <span class="hero-bar hero-bar-dark" aria-hidden="true"></span>
      <div class="hero-eyebrow hero-eyebrow-dark">COVER ISSUE &middot; NO. {issue_no:02d}</div>
      <h1 class="hero-title hero-title-dark">{hero_title_html}</h1>
      {sf_tag}
    </div>"""

    toc_items = "\n".join(
        f'          <li><a href="#story-{i:02d}"><span class="toc-num">{i:02d}</span>'
        f'<span class="toc-text">{esc(t)}</span></a></li>'
        for i, t in enumerate(titles, 1)
    )

    lead_html = ""
    if n >= 1:
        a0, t0 = articles[0], titles[0]
        n0 = (a0.digest_note or "").strip()
        note0_html = f'<p class="lead-note">{esc(n0)}</p>' if n0 else ""
        lead_html = f"""
    <section class="lead-spread" id="story-01" aria-label="커버스토리">
      <div class="lead-index" aria-hidden="true">01</div>
      <div class="lead-body">
        <div class="kicker"><span class="kicker-accent">COVER STORY</span> &middot; {_section_label(a0.topic)} &middot; {esc(topic_label(a0.topic))}</div>
        <h2 class="lead-title"><a href="{esc(a0.link)}" target="_blank" rel="noopener noreferrer">{esc(t0)}</a></h2>
        {note0_html}
        <div class="meta-row">
          <span class="source-name">{esc(_format_source(a0))}</span>
          <a class="read-link" href="{esc(a0.link)}" target="_blank" rel="noopener noreferrer">원문 기사 읽기 &#8599;</a>
        </div>
      </div>
    </section>"""

    rest_pairs = list(enumerate(zip(articles[1:], titles[1:]), 2))
    has_closing_span = len(rest_pairs) >= 3 and (len(rest_pairs) % 2 == 1)
    cards = []
    for pos_in_rest, (idx, (a, t)) in enumerate(rest_pairs):
        is_closing = has_closing_span and (pos_in_rest == len(rest_pairs) - 1)
        cls = "story-card story-closing" if is_closing else "story-card"
        note = (a.digest_note or "").strip()
        note_html = f'<p class="story-note">{esc(note)}</p>' if note else ""
        closing_tag = '<span class="kicker-accent">CLOSING READ</span> &middot; ' if is_closing else ""
        cards.append(f"""      <article class="{cls}" id="story-{idx:02d}">
        <div class="story-top">
          <span class="story-num">{idx:02d}</span>
          <span class="kicker">{closing_tag}{_section_label(a.topic)} &middot; {esc(topic_label(a.topic))}</span>
        </div>
        <h3 class="story-title"><a href="{esc(a.link)}" target="_blank" rel="noopener noreferrer">{esc(t)}</a></h3>
        {note_html}
        <div class="meta-row">
          <span class="source-name">{esc(_format_source(a))}</span>
          <a class="read-link" href="{esc(a.link)}" target="_blank" rel="noopener noreferrer">원문 보기 &#8599;</a>
        </div>
      </article>""")

    grid_html = ""
    if cards:
        grid_html = f"""
    <section class="digest-section" aria-label="이번 호 수록 기사">
      <div class="section-bar">
        <span class="section-en">INSIDE THIS ISSUE</span>
        <span class="section-kr">이번 주의 기록 &middot; {n}편</span>
      </div>
      <div class="story-grid">
{chr(10).join(cards)}
      </div>
    </section>"""

    next_week_clean = (next_week or "").strip()
    next_html = ""
    if next_week_clean:
        next_html = f"""
    <aside class="next-band" aria-label="다음 호 예고">
      <div class="next-label">NEXT ISSUE &middot; 다음 호 예고</div>
      <p class="next-copy">{esc(next_week_clean)}</p>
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
<meta name="mag-season" content="">
<meta name="mag-count" content="{n}">
<meta name="mag-toc" content="{esc(toc_meta)}">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Cormorant+Garamond:ital,wght@0,500;0,600;0,700;1,500&family=IBM+Plex+Mono:wght@400;500&family=Noto+Sans+KR:wght@400;500;600&family=Noto+Serif+KR:wght@400;600;700&display=swap" rel="stylesheet">
<style>
  @font-face {{
    font-family: 'NanumMyeongjoLocal';
    src: url('../fonts/NanumMyeongjo-Regular.woff2') format('woff2');
    font-weight: 400;
    font-style: normal;
    font-display: swap;
  }}
  @font-face {{
    font-family: 'NanumMyeongjoLocal';
    src: url('../fonts/NanumMyeongjo-Bold.woff2') format('woff2');
    font-weight: 700;
    font-style: normal;
    font-display: swap;
  }}
  :root {{
    --paper: {PAPER};
    --surface: {SURFACE};
    --ink: {INK};
    --body: {BODY};
    --muted: {MUTED};
    --rule: {RULE};
    --accent: {ACCENT};
    --accent-soft: {ACCENT_SOFT};
    --display: 'Cormorant Garamond', 'Noto Serif KR', 'NanumMyeongjoLocal', Georgia, serif;
    --serif: 'Noto Serif KR', 'NanumMyeongjoLocal', 'AppleMyungjo', Georgia, serif;
    --sans: 'Noto Sans KR', 'Apple SD Gothic Neo', 'Malgun Gothic', sans-serif;
    --mono: 'IBM Plex Mono', ui-monospace, SFMono-Regular, Menlo, monospace;
  }}
  *, *::before, *::after {{ box-sizing: border-box; }}
  html {{ scroll-behavior: smooth; background: var(--paper); }}
  body {{
    margin: 0;
    background: var(--paper);
    color: var(--ink);
    font-family: var(--serif);
    -webkit-font-smoothing: antialiased;
    text-rendering: optimizeLegibility;
  }}
  a {{ color: inherit; }}
  .sr-only {{
    position: absolute; width: 1px; height: 1px; padding: 0; margin: -1px;
    overflow: hidden; clip: rect(0,0,0,0); white-space: nowrap; border: 0;
  }}

  /* Sticky reader chrome */
  .topbar {{
    position: sticky;
    top: 0;
    z-index: 20;
    background: rgba(247, 244, 238, 0.92);
    backdrop-filter: blur(10px);
    -webkit-backdrop-filter: blur(10px);
    border-bottom: 1px solid var(--rule);
  }}
  .topbar-inner {{
    max-width: 1020px;
    margin: 0 auto;
    padding: 12px 24px;
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 16px;
  }}
  .back-link {{
    font-family: var(--sans);
    font-size: 12.5px;
    font-weight: 500;
    color: var(--muted);
    text-decoration: none;
    transition: color 0.15s ease;
  }}
  .back-link:hover {{ color: var(--accent); }}
  .top-brand {{
    font-family: var(--display);
    font-size: 20px;
    font-weight: 700;
    letter-spacing: 0.08em;
    text-decoration: none;
    color: var(--ink);
  }}
  .top-issue {{
    font-family: var(--mono);
    font-size: 11px;
    letter-spacing: 0.12em;
    color: var(--muted);
  }}

  /* Main sheet */
  .page {{
    max-width: 1020px;
    margin: 0 auto;
    padding: 36px 24px 80px;
  }}

  /* Masthead */
  .masthead {{
    text-align: center;
    padding-bottom: 24px;
  }}
  .masthead-meta {{
    display: flex;
    justify-content: space-between;
    align-items: center;
    padding: 9px 0;
    border-top: 2px solid var(--ink);
    border-bottom: 1px solid var(--rule);
    font-family: var(--mono);
    font-size: 11px;
    letter-spacing: 0.16em;
    text-transform: uppercase;
    color: var(--muted);
    margin-bottom: 18px;
  }}
  .masthead-no {{ color: var(--accent); font-weight: 500; }}
  .wordmark {{
    font-family: var(--display);
    font-size: clamp(3.4rem, 9.5vw, 6.4rem);
    font-weight: 700;
    line-height: 0.88;
    letter-spacing: 0.06em;
    color: var(--ink);
    margin: 6px 0 10px;
  }}
  .tagline {{
    font-family: var(--mono);
    font-size: 11px;
    letter-spacing: 0.28em;
    text-transform: uppercase;
    color: var(--muted);
  }}

  /* Hero */
  .hero-bleed {{
    position: relative;
    margin: 12px 0 0;
    aspect-ratio: 16 / 10;
    overflow: hidden;
    background: #1f1c18;
  }}
  .hero-bleed img {{
    width: 100%;
    height: 100%;
    object-fit: cover;
    display: block;
  }}
  .hero-scrim {{
    position: absolute;
    inset: 0;
    background: linear-gradient(
      to top,
      rgba(16, 14, 12, 0.88) 0%,
      rgba(16, 14, 12, 0.54) 38%,
      rgba(16, 14, 12, 0.14) 68%,
      rgba(16, 14, 12, 0.04) 100%
    );
  }}
  .hero-overlay {{
    position: absolute;
    left: 0;
    right: 0;
    bottom: 0;
    padding: clamp(22px, 4.5vw, 52px);
    color: #FBF9F4;
  }}
  .hero-bar {{
    display: block;
    width: 40px;
    height: 2px;
    background: #E6AE9A;
    margin-bottom: 14px;
  }}
  .hero-bar-dark {{ background: var(--accent); }}
  .hero-eyebrow {{
    font-family: var(--mono);
    font-size: 11px;
    letter-spacing: 0.22em;
    text-transform: uppercase;
    color: rgba(251, 249, 244, 0.82);
    margin-bottom: 12px;
  }}
  .hero-eyebrow-dark {{ color: var(--accent); }}
  .hero-title {{
    margin: 0;
    font-family: var(--serif);
    font-size: clamp(1.65rem, 3.8vw, 2.95rem);
    font-weight: 700;
    line-height: 1.24;
    letter-spacing: -0.02em;
    max-width: 17em;
    word-break: keep-all;
    overflow-wrap: break-word;
    text-wrap: balance;
    text-shadow: 0 2px 18px rgba(0, 0, 0, 0.28);
  }}
  .hero-title-dark {{ color: var(--ink); text-shadow: none; }}
  .hero-stand {{
    margin: 16px 0 0;
    font-family: var(--serif);
    font-size: clamp(0.92rem, 1.35vw, 1.08rem);
    line-height: 1.72;
    color: rgba(247, 244, 238, 0.90);
    max-width: 38em;
    word-break: keep-all;
  }}
  .hero-stamped {{ margin: 12px 0 0; }}
  .hero-stamped img {{ width: 100%; height: auto; display: block; }}
  .hero-caption-stand {{
    margin: 14px 0 0;
    font-size: 1rem;
    line-height: 1.72;
    color: var(--body);
    word-break: keep-all;
  }}
  .hero-typo {{
    margin: 12px 0 0;
    padding: clamp(32px, 6vw, 64px);
    background: var(--surface);
    border-left: 4px solid var(--accent);
  }}
  .hero-typo-stand {{
    margin: 16px 0 0;
    font-size: 1.05rem;
    line-height: 1.78;
    color: var(--body);
    max-width: 38em;
    word-break: keep-all;
  }}

  /* Contents strip */
  .contents-strip {{
    display: grid;
    grid-template-columns: 240px 1fr;
    gap: 32px;
    padding: 28px 0;
    border-bottom: 1px solid var(--rule);
    align-items: start;
  }}
  .issue-facts-label {{
    font-family: var(--mono);
    font-size: 10.5px;
    letter-spacing: 0.22em;
    text-transform: uppercase;
    color: var(--accent);
    margin-bottom: 10px;
  }}
  .issue-facts-copy {{
    font-family: var(--sans);
    font-size: 13px;
    line-height: 1.85;
    color: var(--muted);
    margin: 0;
  }}
  .toc-list {{
    list-style: none;
    margin: 0;
    padding: 0;
    display: grid;
    grid-template-columns: repeat(2, minmax(0, 1fr));
    gap: 9px 28px;
  }}
  .toc-list a {{
    display: flex;
    gap: 10px;
    text-decoration: none;
    font-family: var(--sans);
    font-size: 13px;
    line-height: 1.5;
    color: var(--body);
    transition: color 0.15s ease;
  }}
  .toc-list a:hover {{ color: var(--accent); }}
  .toc-num {{
    font-family: var(--mono);
    font-size: 11px;
    color: var(--accent);
    flex-shrink: 0;
    padding-top: 2px;
  }}
  .toc-text {{
    word-break: keep-all;
    display: -webkit-box;
    -webkit-line-clamp: 2;
    -webkit-box-orient: vertical;
    overflow: hidden;
  }}

  /* Cover Story 01 */
  .lead-spread {{
    margin-top: 40px;
    padding: clamp(26px, 4vw, 44px);
    background: var(--surface);
    border-top: 2px solid var(--ink);
    border-bottom: 1px solid var(--rule);
    display: grid;
    grid-template-columns: auto 1fr;
    gap: clamp(18px, 3.5vw, 42px);
    align-items: start;
    scroll-margin-top: 72px;
  }}
  .lead-index {{
    font-family: var(--display);
    font-size: clamp(3.4rem, 6vw, 5.2rem);
    font-weight: 600;
    line-height: 0.85;
    color: var(--accent);
    letter-spacing: -0.02em;
  }}
  .kicker {{
    font-family: var(--mono);
    font-size: 10.5px;
    letter-spacing: 0.16em;
    text-transform: uppercase;
    color: var(--muted);
    margin-bottom: 10px;
  }}
  .kicker-accent {{ color: var(--accent); font-weight: 500; }}
  .lead-title {{
    margin: 0 0 14px;
    font-family: var(--serif);
    font-size: clamp(1.45rem, 2.7vw, 2.05rem);
    font-weight: 700;
    line-height: 1.32;
    letter-spacing: -0.02em;
    max-width: 24em;
    word-break: keep-all;
    text-wrap: balance;
  }}
  .lead-title a, .story-title a {{
    text-decoration: none;
    transition: color 0.15s ease;
  }}
  .lead-title a:hover, .story-title a:hover {{ color: var(--accent); }}
  .lead-note {{
    margin: 0 0 20px;
    font-size: 1rem;
    line-height: 1.82;
    color: var(--body);
    max-width: 40em;
    word-break: keep-all;
  }}
  .meta-row {{
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 12px;
    flex-wrap: wrap;
    font-family: var(--sans);
    font-size: 12.5px;
  }}
  .source-name {{ color: var(--muted); }}
  .read-link {{
    color: var(--accent);
    font-weight: 600;
    text-decoration: none;
    border-bottom: 1px solid var(--accent-soft);
    padding-bottom: 2px;
    transition: opacity 0.15s ease;
  }}
  .read-link:hover {{ opacity: 0.72; }}

  /* Grid 02..N */
  .digest-section {{ margin-top: 52px; }}
  .section-bar {{
    display: flex;
    justify-content: space-between;
    align-items: baseline;
    padding-bottom: 12px;
    border-bottom: 2px solid var(--ink);
  }}
  .section-en {{
    font-family: var(--mono);
    font-size: 11px;
    letter-spacing: 0.22em;
    text-transform: uppercase;
    color: var(--muted);
  }}
  .section-kr {{
    font-family: var(--sans);
    font-size: 13px;
    font-weight: 500;
    color: var(--ink);
  }}
  .story-grid {{
    display: grid;
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }}
  .story-card {{
    padding: 30px 0;
    border-bottom: 1px solid var(--rule);
    display: flex;
    flex-direction: column;
    scroll-margin-top: 72px;
  }}
  .story-card:nth-child(odd):not(.story-closing) {{
    padding-right: 34px;
    border-right: 1px solid var(--rule);
  }}
  .story-card:nth-child(even):not(.story-closing) {{
    padding-left: 34px;
  }}
  .story-closing {{
    grid-column: 1 / -1;
    padding: 34px 0;
    max-width: 44em;
  }}
  .story-top {{
    display: flex;
    align-items: baseline;
    gap: 12px;
    margin-bottom: 10px;
  }}
  .story-top .kicker {{ margin-bottom: 0; }}
  .story-num {{
    font-family: var(--display);
    font-size: 1.55rem;
    font-weight: 600;
    line-height: 1;
    color: var(--accent);
    flex-shrink: 0;
  }}
  .story-title {{
    margin: 0 0 12px;
    font-family: var(--serif);
    font-size: 1.24rem;
    font-weight: 700;
    line-height: 1.42;
    letter-spacing: -0.015em;
    word-break: keep-all;
  }}
  .story-closing .story-title {{ font-size: 1.42rem; }}
  .story-note {{
    margin: 0 0 18px;
    font-size: 0.94rem;
    line-height: 1.78;
    color: var(--body);
    word-break: keep-all;
  }}
  .story-card .meta-row {{ margin-top: auto; padding-top: 4px; }}

  /* Next issue */
  .next-band {{
    margin-top: 52px;
    padding: 26px 32px;
    background: var(--surface);
    border-left: 3px solid var(--accent);
  }}
  .next-label {{
    font-family: var(--mono);
    font-size: 10.5px;
    letter-spacing: 0.22em;
    text-transform: uppercase;
    color: var(--accent);
    margin-bottom: 8px;
  }}
  .next-copy {{
    margin: 0;
    font-size: 1.02rem;
    line-height: 1.75;
    color: var(--body);
    word-break: keep-all;
  }}

  /* Colophon */
  .colophon {{
    margin-top: 64px;
    padding-top: 26px;
    border-top: 2px solid var(--ink);
    display: flex;
    justify-content: space-between;
    align-items: flex-end;
    gap: 24px;
    flex-wrap: wrap;
  }}
  .colophon-brand {{
    font-family: var(--display);
    font-size: 1.55rem;
    font-weight: 700;
    letter-spacing: 0.06em;
    margin-bottom: 4px;
  }}
  .colophon-note {{
    font-family: var(--sans);
    font-size: 12.5px;
    line-height: 1.75;
    color: var(--muted);
    margin: 0;
  }}
  .archive-btn {{
    display: inline-block;
    font-family: var(--sans);
    font-size: 12.5px;
    font-weight: 500;
    color: var(--ink);
    text-decoration: none;
    padding: 10px 18px;
    border: 1px solid var(--ink);
    transition: background 0.15s ease, color 0.15s ease;
  }}
  .archive-btn:hover {{
    background: var(--ink);
    color: var(--paper);
  }}

  @media (max-width: 780px) {{
    .topbar-inner {{ padding: 11px 16px; }}
    .top-issue {{ display: none; }}
    .page {{ padding: 20px 16px 56px; }}
    .hero-bleed {{ aspect-ratio: 4 / 3; }}
    .hero-stand {{ display: -webkit-box; -webkit-line-clamp: 3; -webkit-box-orient: vertical; overflow: hidden; }}
    .contents-strip {{ grid-template-columns: 1fr; gap: 18px; }}
    .toc-list {{ grid-template-columns: 1fr; }}
    .lead-spread {{ grid-template-columns: 1fr; gap: 10px; }}
    .story-grid {{ grid-template-columns: 1fr; }}
    .story-card:nth-child(odd):not(.story-closing),
    .story-card:nth-child(even):not(.story-closing) {{
      padding: 24px 0;
      border-right: 0;
    }}
    .next-band {{ padding: 22px 20px; }}
  }}
</style>
</head>
<body>
  <nav class="topbar" aria-label="매거진 상단 이동">
    <div class="topbar-inner">
      <a class="back-link" href="../index.html">&larr; 가판대</a>
      <a class="top-brand" href="../index.html">LIFE &amp;</a>
      <span class="top-issue">NO. {issue_no:02d} &middot; {date_kr}</span>
    </div>
  </nav>

  <main class="page">
    <header class="masthead">
      <div class="masthead-meta">
        <span class="masthead-no">NO. {issue_no:02d}</span>
        <span>{date_kr} ({wd_kr}) &middot; SEOUL</span>
      </div>
      <div class="wordmark">LIFE &amp;</div>
      <div class="tagline">{esc(subtitle)}</div>
    </header>
{hero_html}

    <section class="contents-strip" aria-label="목차">
      <div>
        <div class="issue-facts-label">CONTENTS &middot; 차례</div>
        <p class="issue-facts-copy">
          발행일 {date_kr} ({wd_kr})<br>
          수록 기사 {n}편<br>
          {DESK_LABEL}
        </p>
      </div>
      <ol class="toc-list">
{toc_items}
      </ol>
    </section>
{lead_html}
{grid_html}
{next_html}

    <footer class="colophon">
      <div>
        <div class="colophon-brand">LIFE &amp;</div>
        <p class="colophon-note">
          {esc(subtitle)} &middot; {ARRIVAL_LINE}<br>
          {DESK_LABEL} &middot; NO. {issue_no:02d} &middot; SEOUL
        </p>
      </div>
      <a class="archive-btn" href="../index.html">&larr; 지난 호 가판대로</a>
    </footer>
  </main>
</body>
</html>"""
