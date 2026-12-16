#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""캠핑·제품리뷰 블로그 정적 빌더 (표준 라이브러리만 사용)

    content/*.md  ->  index.html
                      posts/{slug}/index.html
                      posts.json
                      sitemap.xml
                      rss.xml

사용법:
    python3 blog/build.py

글 추가:
    python3 blog/new_post.py "제목" --category 캠핑 --slug my-post
    (또는 content/ 에 .md 파일을 직접 만들고 build.py 실행)
"""

from __future__ import annotations

import html
import json
import re
import shutil
import sys
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

BASE = Path(__file__).resolve().parent
CONTENT = BASE / "content"
POSTS_DIR = BASE / "posts"

SITE_URL = "https://kkarimauu.github.io"
BLOG_URL = f"{SITE_URL}/blog/"
SITE_TITLE = "캠핑 · 리뷰 노트"
SITE_BRAND = "캠핑 · 리뷰 노트"
SITE_DESC = "캠핑 장비와 생활 제품을 공개된 스펙과 비교 기준으로 정리합니다."
AUTHOR = "@kkarimauu"
CATEGORY_ORDER = ["캠핑", "제품리뷰"]
KST = timezone(timedelta(hours=9))

DISCLOSURE = (
    "이 블로그에는 제휴(쿠팡파트너스 등) 링크가 포함될 수 있으며, "
    "링크를 통한 구매 시 일정액의 수수료를 받을 수 있습니다. "
    "가격과 순위에는 영향을 주지 않습니다."
)


# ---------------------------------------------------------------- front matter

def parse_post(path: Path) -> dict:
    raw = path.read_text(encoding="utf-8").replace("\r\n", "\n")
    meta: dict[str, str] = {}
    body = raw
    if raw.startswith("---"):
        parts = raw.split("---", 2)
        if len(parts) >= 3:
            for line in parts[1].split("\n"):
                if ":" not in line:
                    continue
                key, val = line.split(":", 1)
                meta[key.strip()] = val.strip().strip('"').strip("'")
            body = parts[2]

    slug = meta.get("slug") or path.stem
    if not re.fullmatch(r"[a-z0-9][a-z0-9-]*", slug):
        raise SystemExit(f"[!] slug는 영문 소문자·숫자·하이픈만: {path.name} -> {slug!r}")

    title = meta.get("title")
    if not title:
        raise SystemExit(f"[!] title 없음: {path.name}")

    category = meta.get("category", "캠핑").strip()
    date_str = meta.get("date") or datetime.now(KST).strftime("%Y-%m-%d")
    try:
        published = datetime.strptime(date_str, "%Y-%m-%d").date()
    except ValueError:
        raise SystemExit(f"[!] date 형식은 YYYY-MM-DD: {path.name} -> {date_str!r}")

    tags = [t.strip() for t in meta.get("tags", "").split(",") if t.strip()]
    summary = meta.get("summary", "").strip()
    if not summary:
        summary = first_paragraph_text(body)[:140]

    return {
        "slug": slug,
        "title": title,
        "category": category,
        "date": published,
        "summary": summary,
        "tags": tags,
        "affiliate": meta.get("affiliate", "false").lower() in ("true", "yes", "1"),
        "body_html": md_to_html(body.strip()),
        "source": path.name,
    }


def first_paragraph_text(md: str) -> str:
    for line in md.split("\n"):
        s = line.strip()
        if s and not s.startswith(("#", ">", "-", "*", "|", "```")) and not re.match(r"^\d+[.)]", s):
            return re.sub(r"[*_`\[\]]", "", s)
    return ""


# ---------------------------------------------------------------- inline markdown

def inline(text: str) -> str:
    codes: list[str] = []

    def stash(m: re.Match) -> str:
        codes.append(m.group(1))
        return f"\x00{len(codes) - 1}\x00"

    text = re.sub(r"`([^`]+)`", stash, text)
    text = html.escape(text, quote=False)
    text = re.sub(
        r"\[([^\]]+)\]\(([^)\s]+)\)",
        lambda m: f'<a href="{m.group(2)}">{m.group(1)}</a>',
        text,
    )
    text = re.sub(r"\*\*([^*]+)\*\*", r"<strong>\1</strong>", text)
    text = re.sub(r"(?<![*\w])\*([^*\n]+)\*(?!\*)", r"<em>\1</em>", text)

    def unstash(m: re.Match) -> str:
        return "<code>" + html.escape(codes[int(m.group(1))], quote=False) + "</code>"

    return re.sub(r"\x00(\d+)\x00", unstash, text)


def heading_id(text: str) -> str:
    plain = re.sub(r"[`*_\[\]]", "", text)
    plain = re.sub(r"[^0-9A-Za-z\uac00-\ud7a3\s-]", "", plain).strip().lower()
    plain = re.sub(r"[\s]+", "-", plain)
    return plain or "section"


# ---------------------------------------------------------------- block markdown

HEAD_RE = re.compile(r"^(#{1,6})\s+(.*)$")
UL_RE = re.compile(r"^[-*+]\s+(.*)$")
OL_RE = re.compile(r"^\d+[.)]\s+(.*)$")
HR_RE = re.compile(r"^(\*\s*){3,}$|^(-\s*){3,}$|^(_\s*){3,}$")
TABLE_SEP_RE = re.compile(r"^\|?[\s:\-|]+\|[\s:\-|]*$")
STOP_RE = re.compile(r"^(#{1,6}\s|[-*+]\s|\d+[.)]\s|>|\||```)")


def md_to_html(md: str) -> str:
    lines = md.split("\n")
    out: list[str] = []
    i, n = 0, len(lines)

    while i < n:
        raw = lines[i]
        s = raw.strip()

        if not s:
            i += 1
            continue

        if s.startswith("```"):
            i += 1
            buf = []
            while i < n and not lines[i].strip().startswith("```"):
                buf.append(lines[i])
                i += 1
            i += 1
            out.append("<pre><code>" + html.escape("\n".join(buf)) + "</code></pre>")
            continue

        m = HEAD_RE.match(s)
        if m:
            level = len(m.group(1))
            level = 2 if level == 1 else level
            text = m.group(2).strip()
            hid = heading_id(text)
            out.append(f'<h{level} id="{hid}">{inline(text)}</h{level}>')
            i += 1
            continue

        if HR_RE.match(s):
            out.append("<hr>")
            i += 1
            continue

        if s.startswith(">"):
            buf = []
            while i < n and lines[i].strip().startswith(">"):
                buf.append(lines[i].strip()[1:].strip())
                i += 1
            out.append("<blockquote>" + md_to_html("\n".join(buf)) + "</blockquote>")
            continue

        if "|" in s and i + 1 < n and TABLE_SEP_RE.match(lines[i + 1].strip()):
            header = [c.strip() for c in s.strip().strip("|").split("|")]
            aligns = []
            for cell in lines[i + 1].strip().strip("|").split("|"):
                cell = cell.strip()
                if cell.startswith(":") and cell.endswith(":"):
                    aligns.append("center")
                elif cell.endswith(":"):
                    aligns.append("right")
                else:
                    aligns.append("left")
            i += 2
            rows = []
            while i < n and "|" in lines[i] and lines[i].strip():
                rows.append([c.strip() for c in lines[i].strip().strip("|").split("|")])
                i += 1
            th = "".join(
                f'<th style="text-align:{aligns[k] if k < len(aligns) else "left"}">{inline(c)}</th>'
                for k, c in enumerate(header)
            )
            body_rows = []
            for row in rows:
                cells = "".join(
                    f'<td style="text-align:{aligns[k] if k < len(aligns) else "left"}">{inline(c)}</td>'
                    for k, c in enumerate(row)
                )
                body_rows.append(f"<tr>{cells}</tr>")
            out.append(
                '<div class="table-wrap"><table><thead><tr>'
                + th
                + "</tr></thead><tbody>"
                + "".join(body_rows)
                + "</tbody></table></div>"
            )
            continue

        m = UL_RE.match(s)
        if m:
            items = []
            while i < n:
                mm = UL_RE.match(lines[i].strip())
                if not mm:
                    break
                items.append(mm.group(1))
                i += 1
            out.append("<ul>" + "".join(f"<li>{inline(t)}</li>" for t in items) + "</ul>")
            continue

        m = OL_RE.match(s)
        if m:
            items = []
            while i < n:
                mm = OL_RE.match(lines[i].strip())
                if not mm:
                    break
                items.append(mm.group(1))
                i += 1
            out.append("<ol>" + "".join(f"<li>{inline(t)}</li>" for t in items) + "</ol>")
            continue

        buf = [s]
        i += 1
        while i < n and lines[i].strip() and not STOP_RE.match(lines[i].strip()):
            buf.append(lines[i].strip())
            i += 1
        out.append("<p>" + inline(" ".join(buf)) + "</p>")

    return "\n".join(out)


# ---------------------------------------------------------------- templates

def esc(text: str) -> str:
    return html.escape(text, quote=True)


def head_block(title: str, desc: str, canonical: str, extra: str = "") -> str:
    return f"""<!DOCTYPE html>
<html lang="ko">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{esc(title)}</title>
<meta name="description" content="{esc(desc)}">
<link rel="canonical" href="{esc(canonical)}">
<meta name="author" content="{esc(AUTHOR)}">
<meta name="theme-color" content="#fbfbf9" media="(prefers-color-scheme: light)">
<meta name="theme-color" content="#0f1211" media="(prefers-color-scheme: dark)">
<meta property="og:site_name" content="{esc(SITE_TITLE)}">
<meta property="og:type" content="website">
<meta property="og:title" content="{esc(title)}">
<meta property="og:description" content="{esc(desc)}">
<meta property="og:url" content="{esc(canonical)}">
<meta property="og:locale" content="ko_KR">
<meta name="twitter:card" content="summary">
<link rel="alternate" type="application/rss+xml" title="{esc(SITE_TITLE)} RSS" href="/blog/rss.xml">
<link rel="icon" href="data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 100 100'%3E%3Ctext y='.9em' font-size='88'%3E%E2%9B%BA%3C/text%3E%3C/svg%3E">
<link rel="stylesheet" href="/blog/assets/style.css">
{extra}</head>
<body>
<header class="site-header">
  <div class="wrap header-inner">
    <a class="brand" href="/blog/"><span class="brand-mark" aria-hidden="true">⛺</span><span>{esc(SITE_BRAND)}</span></a>
    <nav class="site-nav" aria-label="블로그 메뉴">
      <a href="/blog/">글 목록</a>
      <a href="/blog/rss.xml">RSS</a>
    </nav>
  </div>
</header>
"""


FOOTER = f"""<footer class="site-footer">
  <div class="wrap">
    <p class="links">
      <a href="/blog/">글 목록</a>
      <a href="/blog/rss.xml">RSS</a>
      <a href="/">링크</a>
    </p>
    <p>{esc(SITE_DESC)}</p>
    <p class="disclosure">{esc(DISCLOSURE)}</p>
    <p>© {datetime.now(KST).year} {esc(AUTHOR)}</p>
  </div>
</footer>
<script src="/blog/assets/app.js" defer></script>
</body>
</html>
"""


def render_index(posts: list[dict]) -> str:
    categories = [c for c in CATEGORY_ORDER if any(p["category"] == c for p in posts)]
    for p in posts:
        if p["category"] not in categories:
            categories.append(p["category"])

    chips = [f'<button class="chip is-active" type="button" role="tab" aria-selected="true" aria-controls="post-list" data-filter="전체">전체 <span class="count">{len(posts)}</span></button>']
    for cat in categories:
        count = sum(1 for p in posts if p["category"] == cat)
        chips.append(
            f'<button class="chip" type="button" role="tab" aria-selected="false" aria-controls="post-list" '
            f'data-filter="{esc(cat)}">{esc(cat)} <span class="count">{count}</span></button>'
        )

    cards = []
    for p in posts:
        tags = "".join(f"<span>#{esc(t)}</span>" for t in p["tags"])
        cards.append(
            f"""<li class="post-card" data-cat="{esc(p['category'])}">
  <a href="/blog/posts/{p['slug']}/">
    <p class="card-meta"><span class="badge">{esc(p['category'])}</span><time datetime="{p['date'].isoformat()}">{p['date'].strftime('%Y.%m.%d')}</time></p>
    <h2 class="card-title">{esc(p['title'])}</h2>
    <p class="card-sum">{esc(p['summary'])}</p>
    <p class="card-tags">{tags}</p>
  </a>
</li>"""
        )

    body = f"""<main class="wrap">
  <section class="hero">
    <p class="eyebrow">Camping &amp; Gear Notes</p>
    <h1>캠핑 장비와 생활 제품을, 스펙과 기준으로.</h1>
    <p class="lede">직접 써 본 것은 후기로, 아직 안 써 본 것은 공개된 스펙과 비교 기준으로 정리합니다.</p>
  </section>

  <div class="filters" role="tablist" aria-label="카테고리 필터">
    {''.join(chips)}
  </div>

  <ul class="post-list" id="post-list">
    {''.join(cards)}
  </ul>
</main>
"""
    return (
        head_block(SITE_TITLE, SITE_DESC, BLOG_URL)
        + body
        + FOOTER
    )


def render_post(post: dict, prev_post: dict | None, next_post: dict | None) -> str:
    url = f"{BLOG_URL}posts/{post['slug']}/"
    title = f"{post['title']} — {SITE_TITLE}"

    ld = {
        "@context": "https://schema.org",
        "@type": "BlogPosting",
        "headline": post["title"],
        "description": post["summary"],
        "datePublished": post["date"].isoformat(),
        "dateModified": post["date"].isoformat(),
        "inLanguage": "ko",
        "articleSection": post["category"],
        "keywords": ", ".join(post["tags"]),
        "url": url,
        "mainEntityOfPage": {"@type": "WebPage", "@id": url},
        "author": {"@type": "Person", "name": AUTHOR, "url": SITE_URL + "/"},
        "publisher": {"@type": "Person", "name": AUTHOR, "url": SITE_URL + "/"},
    }
    extra = '<script type="application/ld+json">' + json.dumps(ld, ensure_ascii=False) + "</script>\n"

    tags = "".join(f"<span>#{esc(t)}</span>" for t in post["tags"])
    notice = ""
    if post["affiliate"]:
        notice = f'<p class="notice">{esc(DISCLOSURE)}</p>'

    pager = ""
    if prev_post or next_post:
        cells = []
        if next_post:
            cells.append(
                f'<a class="next" href="/blog/posts/{next_post["slug"]}/">'
                f'<span class="label">다음 글</span><span class="title">{esc(next_post["title"])}</span></a>'
            )
        else:
            cells.append("<span></span>")
        if prev_post:
            cells.append(
                f'<a class="prev" href="/blog/posts/{prev_post["slug"]}/">'
                f'<span class="label">이전 글</span><span class="title">{esc(prev_post["title"])}</span></a>'
            )
        pager = '<nav class="pager" aria-label="글 이동">' + "".join(cells) + "</nav>"

    body = f"""<main class="wrap">
  <article class="post">
    <p class="crumbs"><a href="/blog/">글 목록</a> / {esc(post['category'])}</p>
    <header class="post-head">
      <h1>{esc(post['title'])}</h1>
      <p class="post-meta"><span class="badge">{esc(post['category'])}</span><time datetime="{post['date'].isoformat()}">{post['date'].strftime('%Y년 %m월 %d일')}</time></p>
      <p class="post-sum">{esc(post['summary'])}</p>
    </header>
    <div class="prose">
{post['body_html']}
    </div>
    <p class="post-tags">{tags}</p>
    {notice}
    {pager}
    <p class="crumbs" style="margin-top:28px"><a href="/blog/">← 글 목록으로</a></p>
  </article>
</main>
"""
    return head_block(title, post["summary"], url, extra) + body + FOOTER


def render_posts_json(posts: list[dict]) -> str:
    data = [
        {
            "slug": p["slug"],
            "title": p["title"],
            "category": p["category"],
            "date": p["date"].isoformat(),
            "summary": p["summary"],
            "tags": p["tags"],
            "url": f"{BLOG_URL}posts/{p['slug']}/",
            "path": f"/blog/posts/{p['slug']}/",
        }
        for p in posts
    ]
    return json.dumps(data, ensure_ascii=False, indent=2) + "\n"


def render_sitemap(posts: list[dict]) -> str:
    entries = [f"""  <url>
    <loc>{BLOG_URL}</loc>
    <lastmod>{max((p['date'] for p in posts), default=date.today()).isoformat()}</lastmod>
    <changefreq>daily</changefreq>
    <priority>0.8</priority>
  </url>"""]
    for p in posts:
        entries.append(f"""  <url>
    <loc>{BLOG_URL}posts/{p['slug']}/</loc>
    <lastmod>{p['date'].isoformat()}</lastmod>
    <changefreq>monthly</changefreq>
    <priority>0.6</priority>
  </url>""")
    return (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
        + "\n".join(entries)
        + "\n</urlset>\n"
    )


def render_rss(posts: list[dict]) -> str:
    items = []
    for p in posts:
        dt = datetime.combine(p["date"], datetime.min.time()).replace(tzinfo=KST)
        items.append(f"""    <item>
      <title>{esc(p['title'])}</title>
      <link>{BLOG_URL}posts/{p['slug']}/</link>
      <guid isPermaLink="true">{BLOG_URL}posts/{p['slug']}/</guid>
      <pubDate>{dt.strftime('%a, %d %b %Y %H:%M:%S %z')}</pubDate>
      <category>{esc(p['category'])}</category>
      <description>{esc(p['summary'])}</description>
    </item>""")
    last = max((p["date"] for p in posts), default=date.today())
    last_dt = datetime.combine(last, datetime.min.time()).replace(tzinfo=KST)
    return (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<rss version="2.0" xmlns:atom="http://www.w3.org/2005/Atom">\n'
        "  <channel>\n"
        f"    <title>{esc(SITE_TITLE)}</title>\n"
        f"    <link>{BLOG_URL}</link>\n"
        f"    <description>{esc(SITE_DESC)}</description>\n"
        "    <language>ko</language>\n"
        f"    <lastBuildDate>{last_dt.strftime('%a, %d %b %Y %H:%M:%S %z')}</lastBuildDate>\n"
        f'    <atom:link href="{BLOG_URL}rss.xml" rel="self" type="application/rss+xml"/>\n'
        + "\n".join(items)
        + "\n  </channel>\n</rss>\n"
    )


# ---------------------------------------------------------------- build

def main() -> int:
    if not CONTENT.is_dir():
        raise SystemExit(f"[!] content 디렉터리가 없습니다: {CONTENT}")

    posts = [parse_post(p) for p in sorted(CONTENT.glob("*.md"))]
    if not posts:
        raise SystemExit("[!] content/ 에 글이 없습니다")

    slugs = [p["slug"] for p in posts]
    dupes = {s for s in slugs if slugs.count(s) > 1}
    if dupes:
        raise SystemExit(f"[!] slug 중복: {', '.join(sorted(dupes))}")

    posts.sort(key=lambda p: (p["date"], p["slug"]), reverse=True)

    POSTS_DIR.mkdir(parents=True, exist_ok=True)
    keep = {p["slug"] for p in posts}
    for child in POSTS_DIR.iterdir():
        if child.is_dir() and child.name not in keep:
            shutil.rmtree(child)
            print(f"  - 낡은 글 디렉터리 삭제: posts/{child.name}")

    for idx, post in enumerate(posts):
        prev_post = posts[idx + 1] if idx + 1 < len(posts) else None
        next_post = posts[idx - 1] if idx > 0 else None
        out_dir = POSTS_DIR / post["slug"]
        out_dir.mkdir(parents=True, exist_ok=True)
        (out_dir / "index.html").write_text(
            render_post(post, prev_post, next_post), encoding="utf-8"
        )

    (BASE / "index.html").write_text(render_index(posts), encoding="utf-8")
    (BASE / "posts.json").write_text(render_posts_json(posts), encoding="utf-8")
    (BASE / "sitemap.xml").write_text(render_sitemap(posts), encoding="utf-8")
    (BASE / "rss.xml").write_text(render_rss(posts), encoding="utf-8")

    print(f"빌드 완료: 글 {len(posts)}편")
    for p in posts:
        print(f"  · [{p['category']}] {p['date']}  {p['title']}  -> posts/{p['slug']}/")
    return 0


if __name__ == "__main__":
    sys.exit(main())
