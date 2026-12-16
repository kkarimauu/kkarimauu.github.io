#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""새 글 초안 생성 + 빌드

    python3 blog/new_post.py "제목" --category 캠핑 --slug tent-condensation
    python3 blog/new_post.py "제목" --category 제품리뷰 --slug stove-guide --date 2026-12-20
    python3 blog/new_post.py "제목" --category 캠핑 --slug x --no-build

- content/{date}-{slug}.md 파일을 만들고 build.py를 실행합니다.
- --slug 를 생략하면 날짜 기반 임시 slug를 씁니다. 영문 소문자·숫자·하이픈만 가능.
"""

from __future__ import annotations

import argparse
import re
import subprocess
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

BASE = Path(__file__).resolve().parent
CONTENT = BASE / "content"
KST = timezone(timedelta(hours=9))
CATEGORIES = ["캠핑", "제품리뷰"]

TEMPLATE = """---
title: {title}
slug: {slug}
category: {category}
date: {date}
tags: 
summary: 
affiliate: false
---

여기에 본문을 씁니다. (마크다운)

## 첫 번째 소제목

- 항목
- 항목

| 항목 | 기준 | 비고 |
| --- | --- | --- |
| 예시 | 예시 | 예시 |

> 주의할 점은 인용 블록으로 강조합니다.
"""


def main() -> int:
    today = datetime.now(KST).strftime("%Y-%m-%d")
    ap = argparse.ArgumentParser(description="블로그 새 글 초안 생성")
    ap.add_argument("title", help="글 제목")
    ap.add_argument("--category", default=CATEGORIES[0], choices=CATEGORIES)
    ap.add_argument("--slug", help="URL slug (영문 소문자·숫자·하이픈)")
    ap.add_argument("--date", default=today, help="발행일 YYYY-MM-DD (기본: 오늘)")
    ap.add_argument("--tags", default="", help="쉼표로 구분한 태그")
    ap.add_argument("--summary", default="", help="목록에 보일 한두 문장 요약")
    ap.add_argument("--no-build", action="store_true", help="파일만 만들고 빌드 생략")
    args = ap.parse_args()

    try:
        datetime.strptime(args.date, "%Y-%m-%d")
    except ValueError:
        print(f"[!] --date 형식은 YYYY-MM-DD: {args.date!r}")
        return 2

    slug = args.slug or f"post-{args.date.replace('-', '')}"
    if not re.fullmatch(r"[a-z0-9][a-z0-9-]*", slug):
        print(f"[!] slug는 영문 소문자·숫자·하이픈만: {slug!r}")
        return 2

    CONTENT.mkdir(parents=True, exist_ok=True)
    path = CONTENT / f"{args.date}-{slug}.md"
    if path.exists():
        print(f"[!] 이미 있습니다: {path}")
        return 1

    path.write_text(
        TEMPLATE.format(
            title=args.title, slug=slug, category=args.category, date=args.date
        ),
        encoding="utf-8",
    )
    # tags / summary 는 값에 콜론이 있어도 안전하도록 따로 채운다.
    text = path.read_text(encoding="utf-8")
    text = text.replace("tags: \n", f"tags: {args.tags}\n").replace(
        "summary: \n", f"summary: {args.summary}\n"
    )
    path.write_text(text, encoding="utf-8")

    print(f"초안 생성: {path.relative_to(BASE.parent.parent)}")
    if args.no_build:
        return 0

    print("\n--- build ---")
    return subprocess.call([sys.executable, str(BASE / "build.py")])


if __name__ == "__main__":
    sys.exit(main())
