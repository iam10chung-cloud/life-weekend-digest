"""Manual overrides for the two lines a person actually wants to control.

The cover line is the one piece of copy that cannot be automated well. It is a
*whole-issue* judgement: "what is this week about" is not derivable from eight
headlines, and an anchor taken from whichever article happened to supply the
photograph is actively wrong — a picture of a Bangkok street cannot summarise an
issue about walking.

So the override file wins over everything: over the LLM, over the anchor, over
the extractive fallback.

    cover.txt
    ─────────
    가을, 서두르지 않는 걸음
    이번 주 여덟 편은 걷는 일과 머무는 일에 대한 기록입니다.

Line 1 is the cover line, line 2 the standfirst. Anything after a blank line is
a comment and is ignored, so the file can carry its own instructions.

This module never raises: a missing or unreadable file simply means "no
override", and the caller falls back to generated copy.
"""

from __future__ import annotations

import os
from dataclasses import dataclass

DEFAULT_NAMES = ("cover.txt", ".life-cover")


@dataclass
class Override:
    cover_line: str = ""
    standfirst: str = ""
    # Optional third line: which photograph to use as the cover.
    #   photo: 3      -> article 3 of the issue
    #   photo: 3.png  -> that image file
    photo: str = ""

    @property
    def used(self) -> bool:
        # Any of the three fields counts. A file containing only `photo:` is a
        # valid instruction ("use this picture"); gating on the cover line made
        # that silently do nothing.
        return bool(self.cover_line or self.photo)

    @property
    def wants_photo(self) -> bool:
        return bool(self.photo)


def _candidate_paths(explicit: str | None) -> list[str]:
    """Where to look, most specific first.

    An explicit --cover flag wins. Otherwise look beside the script, then in the
    working directory, so it works whether the job runs from the repo root or a
    subdirectory.
    """
    paths: list[str] = []
    if explicit:
        paths.append(explicit)

    here = os.path.dirname(os.path.abspath(__file__))
    repo = os.path.dirname(here)
    for base in (os.getcwd(), repo):
        for name in DEFAULT_NAMES:
            paths.append(os.path.join(base, name))
    return paths


def _parse(text: str) -> Override:
    lines: list[str] = []
    photo = ""
    # Two passes: metadata (`photo:`) may appear anywhere, and a blank line
    # after the two content lines must not swallow it. Reading the whole file
    # for `photo:` first keeps the file format forgiving — a person editing this
    # by hand should not have to remember line ordering.
    for raw in (text or "").splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        if line.lower().startswith("photo:"):
            photo = line.split(":", 1)[1].strip()

    for raw in (text or "").splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        if line.lower().startswith("photo:"):
            continue
        lines.append(line)
        if len(lines) == 2:
            break

    cover = lines[0] if len(lines) > 0 else ""
    stand = lines[1] if len(lines) > 1 else ""
    return Override(cover_line=cover[:80], standfirst=stand[:160],
                    photo=(photo or "")[:200])

def load(explicit: str | None = None) -> Override:
    """Read the override file. Returns an empty Override if none is usable."""
    for path in _candidate_paths(explicit):
        try:
            with open(path, "r", encoding="utf-8") as fh:
                parsed = _parse(fh.read())
        except (FileNotFoundError, IsADirectoryError, PermissionError):
            continue
        except Exception:
            continue
        if parsed.used:
            parsed.source_path = getattr(parsed, "source_path", path)
            return parsed
    return Override()


def write_template(path: str, cover_line: str = "", standfirst: str = "") -> bool:
    """Write a ready-to-edit file, pre-filled with this week's generated copy.

    This is the point of the feature: the automatic line is a starting point a
    person adjusts, not a final answer they have to accept.
    """
    body = [
        cover_line or "가을, 서두르지 않는 걸음",
        standfirst or "이번 주 여덟 편은 걷는 일과 머무는 일에 대한 기록입니다.",
        "",
        "# ─────────────────────────────────────────────────────────────",
        "# 표지 문구를 직접 고치는 파일입니다.",
        "#",
        "#   1번째 줄  커버라인 — 표지에 크게 들어갑니다",
        "#   2번째 줄  스탠드퍼스트 — 커버라인 아래 한 줄",
        "#",
        "# 이 파일이 있으면 프로그램이 만든 문구보다 우선합니다.",
        "# 두 줄을 지우고 저장하면 자동 생성으로 돌아갑니다.",
        "#",
        "# 커밋하면 다음 실행부터 적용됩니다.",
        "# ─────────────────────────────────────────────────────────────",
    ]
    try:
        with open(path, "w", encoding="utf-8") as fh:
            fh.write("\n".join(body) + "\n")
        return True
    except Exception:
        return False
