# blog/ — 캠핑 · 제품리뷰 노트

`https://kkarimauu.github.io/blog/` 에 올라가는 정적 블로그입니다. 빌드 도구 없이 파이썬 표준 라이브러리만 씁니다.

## 구조

```
blog/
├── build.py            # content/*.md → index.html, posts/, posts.json, sitemap.xml, rss.xml
├── new_post.py         # 새 글 초안 생성 + 빌드
├── content/            # 글 원본 (마크다운 + front matter)  ← 여기만 고치면 됩니다
├── posts/<slug>/index.html   # 글별 정적 페이지 (자동 생성, 직접 수정 금지)
├── assets/style.css    # 디자인
├── assets/app.js       # 카테고리 필터
├── index.html          # 글 목록 (자동 생성)
├── posts.json          # 글 목록 데이터 (자동 생성)
├── sitemap.xml         # (자동 생성)
└── rss.xml             # (자동 생성)
```

## 새 글 추가

```bash
python3 blog/new_post.py "겨울 텐트 결로 잡는 법" --category 캠핑 --slug tent-condensation
```

- `content/{날짜}-{slug}.md` 초안이 만들어지고 바로 빌드됩니다.
- `--category` 는 `캠핑` 또는 `제품리뷰`.
- `--slug` 는 영문 소문자·숫자·하이픈만. 글 URL(`/blog/posts/{slug}/`)이 되므로 한 번 정하면 바꾸지 않는 편이 좋습니다.
- `--date`, `--tags`, `--summary` 로 초안 값을 채울 수 있습니다.

직접 파일을 만들어도 됩니다. `build.py` 는 `content/*.md` 를 모두 읽습니다.

## front matter

```markdown
---
title: 글 제목
category: 캠핑
date: 2026-12-20
tags: 캠핑, 결로, 텐트
summary: 목록 카드에 보일 한두 문장.
affiliate: false
---
```

- `affiliate: true` 이면 글 하단에 제휴 링크 고지 문구가 붙습니다. 쿠팡파트너스 링크를 넣은 글에는 반드시 `true`.
- 본문은 제목(`##`), 목록, 표, 인용(`>`), 굵게(`**`), 링크, 코드 순을 지원합니다.

## 빌드와 배포

```bash
python3 blog/build.py
cd kkarimauu.github.io && git add blog && git commit -m "Blog: 새 글" && git push
```

푸시 후 1분 안에 GitHub Pages에 반영됩니다. 확인: `curl -s -o /dev/null -w "%{http_code}" https://kkarimauu.github.io/blog/`

## 원칙

- 직접 써 보지 않은 제품을 써 본 것처럼 쓰지 않습니다. 공개된 스펙·비교 기준은 가이드로, 사용감은 직접 쓴 뒤에만 후기로 씁니다.
- 가격·스펙에는 기준 시점을 밝히고, 구매 전 판매처 확인을 안내합니다.
- 쓰지 않는 글은 `content/` 에서 .md 를 지우고 다시 빌드하면 `posts/` 디렉터리도 함께 정리됩니다.
