#!/usr/bin/env python3
"""자동차보험 뉴스 브리핑 사이트 생성기.

data/sheet.json(구글 시트 '기사' 탭 값)을 읽어 dist/ 에 정적 HTML을 만든다.
표준 라이브러리만 사용한다.
"""
import calendar
import hashlib
import json
import os
import re
import shutil
import sys
from collections import Counter, defaultdict
from datetime import date, datetime, timedelta, timezone
from html import escape
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DATA = ROOT / "data" / "sheet.json"
STATIC = ROOT / "static"
OUT = ROOT / "dist"

SITE_TITLE = "자동차보험 뉴스 브리핑"
# 사이트가 하위 경로에 놓일 때의 접두어 (예: /jabo-news/비밀키). 루트에 놓이면 빈 문자열
BASE = os.environ.get("SITE_BASE", "").rstrip("/")
KST =timezone(timedelta(hours=9))

# (시트의 분야명, URL 슬러그, 화면 표시명)
FIELDS = [
    ("자동차보험", "auto", "자동차보험"),
    ("자율주행 기술·법제화", "av", "자율주행"),
    ("친환경차", "ev", "친환경차"),
    ("UAM·AAM", "uam", "UAM·AAM"),
    ("모빌리티 서비스·신기술", "mobility", "모빌리티"),
    ("교통사고·교통안전", "safety", "교통안전"),
]
FIELD_INFO = {name: {"name": name, "slug": slug, "short": short, "no": i + 1}
              for i, (name, slug, short) in enumerate(FIELDS)}
FIELD_ORDER = {name: i for i, (name, _, _) in enumerate(FIELDS)}
PATHS = ["손해율", "보험료", "보상 실무", "상품", "규제"]
REGIONS = ["국내", "해외"]

HEADER = {
    "브리핑일": "date", "분야": "field", "제목": "title", "후속": "followup",
    "출처": "source", "게시일시": "published", "요약1": "s1", "요약2": "s2",
    "요약3": "s3", "시사점": "implication", "원문링크": "url",
    "국내/해외": "region", "한줄요약": "oneline", "영향경로": "path", "이슈태그": "tag",
}
# 선택 열: 홈페이지용 짧은 요약(핵심 키워드 위주). 있으면 3줄 요약 대신 보여준다.
OPTIONAL_HEADER = {"짧은요약1": "k1", "짧은요약2": "k2", "짧은요약3": "k3"}
WEEKDAYS = "월화수목금토일"
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
IMPL_PREFIX_RE = re.compile(r"^\(([^)]{1,30})\)\s*")

LOGO = ('<svg class="logo" viewBox="0 0 24 24" aria-hidden="true">'
        '<rect x="1" y="1" width="22" height="22" rx="6" fill="currentColor"/>'
        '<path d="M6.5 8h11M6.5 12h11M6.5 16h7" stroke="#fff" stroke-width="2" stroke-linecap="round"/></svg>')


# ---------------------------------------------------------------- 데이터

def clean(v):
    v = str(v).strip()
    if v.startswith("'"):  # 시트 입력 보호용 작은따옴표가 남아 있으면 제거
        v = v[1:]
    return v


def short_hash(s, n=10):
    return hashlib.sha1(s.encode("utf-8")).hexdigest()[:n]


def load():
    raw = json.loads(DATA.read_text(encoding="utf-8"))
    rows = raw["articles"]
    header = [h.strip() for h in rows[0]]
    missing = [h for h in HEADER if h not in header]
    if missing:
        sys.exit(f"시트 머리글이 예상과 다릅니다. 없는 열: {missing}")
    idx = {HEADER[h]: header.index(h) for h in HEADER}
    idx.update({k: header.index(h) for h, k in OPTIONAL_HEADER.items() if h in header})

    articles, problems, seen = [], [], {}
    for n, row in enumerate(rows[1:], start=2):
        row = list(row) + [""] * (len(header) - len(row))
        a = {k: clean(row[i]) for k, i in idx.items()}
        for k in OPTIONAL_HEADER.values():
            a.setdefault(k, "")
        where = f"{n}행"
        if not any(a.values()):
            continue
        if not DATE_RE.match(a["date"]):
            problems.append(f"{where}: 브리핑일 형식 오류 '{a['date']}' → 제외")
            continue
        if a["field"] not in FIELD_INFO:
            problems.append(f"{where}: 알 수 없는 분야 '{a['field']}' → 제외")
            continue
        if not a["url"].startswith("http"):
            problems.append(f"{where}: 원문링크 없음/형식 오류 → 제외")
            continue
        if not a["title"]:
            problems.append(f"{where}: 제목 없음 → 제외")
            continue
        if a["url"] in seen:
            problems.append(f"{where}: 원문링크 중복({seen[a['url']]}행과 같음) → 제외")
            continue
        seen[a["url"]] = n
        if a["region"] not in REGIONS:
            problems.append(f"{where}: 국내/해외 값 '{a['region']}' (표시는 함)")

        # 시사점 맨 앞의 "(손해율·보상 실무)" 같은 머리말은 라벨로 분리
        m = IMPL_PREFIX_RE.match(a["implication"])
        a["impl_paths"] = m.group(1) if m else ""
        a["impl_text"] = a["implication"][m.end():] if m else a["implication"]

        a["row"] = n
        a["id"] = short_hash(a["url"])
        a["f"] = FIELD_INFO[a["field"]]
        a["is_follow"] = a["followup"].upper() == "Y"
        a["d"] = date.fromisoformat(a["date"])
        articles.append(a)

    briefings = {}
    if raw.get("briefings"):
        b_rows = raw["briefings"]
        b_head = [h.strip() for h in b_rows[0]]
        for row in b_rows[1:]:
            rec = dict(zip(b_head, [clean(v) for v in row]))
            d = rec.get("브리핑일", "")
            if DATE_RE.match(d):
                briefings[d] = {
                    "period": rec.get("수집기간", ""),
                    "highlights": [rec[k] for k in ("핵심1", "핵심2", "핵심3") if rec.get(k)],
                }

    # 선택: '주간리포트' 탭 (머리글: 기준일 | 총평 | 다음주 관전포인트), 기준일은 금요일
    weekly_notes = {}
    if raw.get("weekly"):
        w_rows = raw["weekly"]
        w_head = [h.strip() for h in w_rows[0]]
        for row in w_rows[1:]:
            rec = dict(zip(w_head, [clean(v) for v in row]))
            d = rec.get("기준일", "")
            if DATE_RE.match(d):
                weekly_notes[d] = {"summary": rec.get("총평", ""), "next": rec.get("다음주 관전포인트", "")}
    return articles, briefings, weekly_notes, problems


# ---------------------------------------------------------------- 표시 도우미

def kdate(d, weekday=True):
    s = f"{d.year}년 {d.month}월 {d.day}일"
    return f"{s} ({WEEKDAYS[d.weekday()]})" if weekday else s


def mdate(d):
    return f"{d.month}월 {d.day}일 ({WEEKDAYS[d.weekday()]})"


def sdate(d):
    return f"{d.month}.{d.day}({WEEKDAYS[d.weekday()]})"


def default_period(d):
    p = d - timedelta(days=1)
    return f"{p:%Y.%m.%d} 06:30 ~ {d:%Y.%m.%d} 06:30 (KST)"


def tag_url(tag):
    return f"/issue/{short_hash(tag, 8)}/"


def ext_link(url, text, cls=""):
    c = f' class="{cls}"' if cls else ""
    return f'<a{c} href="{escape(url)}" target="_blank" rel="noopener noreferrer">{text}</a>'


def badges(a, with_field=False):
    out = []
    if with_field:
        out.append(f'<span class="badge field f-{a["f"]["slug"]}">{escape(a["f"]["short"])}</span>')
    if a["region"]:
        out.append(f'<span class="badge region">{escape(a["region"])}</span>')
    if a["path"]:
        out.append(f'<span class="badge path">{escape(a["path"])}</span>')
    if a["is_follow"]:
        out.append('<span class="badge follow">후속</span>')
    return "".join(out)


def summary_block(a):
    full = [s for s in (a["s1"], a["s2"], a["s3"]) if s]
    short = [s for s in (a["k1"], a["k2"], a["k3"]) if s]
    items = "".join(f"<li>{escape(s)}</li>" for s in (short or full))
    orig = ""
    if short:  # 짧은 요약을 보여줄 때는 원래 3줄 요약을 접어서 둔다
        orig = ('<details class="sum-full"><summary>요약 자세히</summary><ul class="sum">'
                + "".join(f"<li>{escape(s)}</li>" for s in full) + "</ul></details>")
    impl = ""
    if a["impl_text"]:
        paths = f'<span class="impl-paths">{escape(a["impl_paths"])}</span>' if a["impl_paths"] else ""
        impl = (f'<div class="impl"><span class="impl-label">국내 자동차보험 시사점{paths}</span>'
                f'<p>{escape(a["impl_text"])}</p></div>')
    return f'<ul class="sum{" sum-short" if short else ""}">{items}</ul>{orig}{impl}'


def tag_link(a):
    if not a["tag"]:
        return ""
    return f'<a class="tag" href="{tag_url(a["tag"])}">#{escape(a["tag"])}</a>'


def card(a):
    """날짜별 브리핑 화면의 기사 카드(전체 내용)."""
    return f"""
<article class="card" id="a-{a['id']}">
  <div class="meta">{badges(a)}</div>
  <h3>{ext_link(a['url'], escape(a['title']))}</h3>
  <p class="src">{escape(a['source'])} · {escape(a['published'])}</p>
  {summary_block(a)}
  <div class="card-foot">{tag_link(a)}{ext_link(a['url'], '원문 보기 ↗', 'more')}</div>
</article>"""


def row(a, show_field=False):
    """분야별·이슈 화면의 한 줄 요약 행(펼치면 상세)."""
    return f"""
<details class="row" data-region="{escape(a['region'])}" data-path="{escape(a['path'])}">
  <summary>
    <span class="row-badges">{badges(a, with_field=show_field)}</span>
    <span class="oneline">{escape(a['oneline'] or a['title'])}</span>
  </summary>
  <div class="row-body">
    <p class="row-title">{ext_link(a['url'], escape(a['title']))}</p>
    <p class="src">{escape(a['source'])} · {escape(a['published'])}</p>
    {summary_block(a)}
    <div class="card-foot">{tag_link(a)}<a class="more" href="/d/{a['date']}/#a-{a['id']}">{sdate(a['d'])} 브리핑에서 보기 →</a></div>
  </div>
</details>"""


def chip_buttons(group, options, labels=None):
    labels = labels or options
    btns = [f'<button type="button" data-filter="{group}" data-value="" aria-pressed="true">전체</button>']
    btns += [f'<button type="button" data-filter="{group}" data-value="{escape(v)}" aria-pressed="false">{escape(l)}</button>'
             for v, l in zip(options, labels)]
    return "".join(btns)


class Site:
    def __init__(self, built_at):
        self.built_at = built_at

    def layout(self, title, body, active=""):
        nav_items = [
            ("today", "/", "오늘"),
            ("archive", "/archive/", "날짜별"),
            ("field", "/field/auto/", "분야별"),
            ("issue", "/issues/", "이슈 흐름"),
            ("weekly", "/weekly/", "주간 리포트"),
        ]
        nav = "".join(
            f'<a href="{href}"' + (' aria-current="page"' if key == active else "") + f">{label}</a>"
            for key, href, label in nav_items
        )
        page_title = f"{title} · {SITE_TITLE}" if title else SITE_TITLE
        return f"""<!DOCTYPE html>
<html lang="ko">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="robots" content="noindex, nofollow">
<title>{escape(page_title)}</title>
<link rel="icon" href="/static/favicon.svg" type="image/svg+xml">
<link rel="preconnect" href="https://cdn.jsdelivr.net" crossorigin>
<link rel="stylesheet" href="https://cdn.jsdelivr.net/gh/orioncactus/pretendard@v1.3.9/dist/web/variable/pretendardvariable-dynamic-subset.min.css">
<link rel="stylesheet" href="/static/style.css">
</head>
<body data-base="{BASE}">
<header class="site-header">
  <div class="wrap header-inner">
    <a class="brand" href="/">{LOGO}<span>{SITE_TITLE}</span></a>
    <nav class="nav">{nav}</nav>
  </div>
</header>
<main class="wrap">
{body}
</main>
<footer class="site-footer wrap">
  <p>마지막 갱신 {self.built_at:%Y.%m.%d %H:%M} KST · 매일 06:30 수집, 08:00 게시 · 주간 리포트는 매주 금요일</p>
  <p>원문 제목과 자체 요약, 원문 링크만 제공합니다. 기사 저작권은 각 언론사에 있습니다.</p>
</footer>
<button type="button" class="to-top" data-to-top hidden aria-label="맨 위로">↑</button>
<script src="/static/app.js" defer></script>
</body>
</html>
"""


def write(rel, html):
    if BASE:  # 사이트 내부 링크(/로 시작)에 하위 경로 접두어를 붙인다
        html = html.replace('href="/', f'href="{BASE}/').replace('src="/', f'src="{BASE}/')
    path = OUT / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(html, encoding="utf-8")


# ---------------------------------------------------------------- 브리핑(홈·날짜)

def day_switch(d, prev_d, next_d, first, last):
    prev_html = (f'<a class="ds-btn" href="/d/{prev_d.isoformat()}/" data-prev>← {sdate(prev_d)}</a>'
                 if prev_d else '<span class="ds-btn disabled">←</span>')
    next_html = (f'<a class="ds-btn" href="/d/{next_d.isoformat()}/" data-next>{sdate(next_d)} →</a>'
                 if next_d else '<span class="ds-btn disabled">→</span>')
    return f"""
<div class="day-switch">
  {prev_html}
  <label class="ds-pick"><span>날짜 선택</span>
    <input type="date" value="{d.isoformat()}" min="{first.isoformat()}" max="{last.isoformat()}" data-date-pick>
  </label>
  {next_html}
</div>"""


def briefing_body(d, items, briefings, prev_d, next_d, first, last, notice="", kicker=""):
    ds = d.isoformat()
    b = briefings.get(ds, {})
    period = b.get("period") or default_period(d)

    by_field = defaultdict(list)
    for a in items:
        by_field[a["field"]].append(a)
    n_dom = sum(1 for a in items if a["region"] == "국내")

    chips = []
    for name, slug, short in FIELDS:
        n = len(by_field[name])
        if n:
            chips.append(f'<a class="count-chip f-{slug}" href="#sec-{slug}">{escape(short)} <b>{n}</b></a>')
        else:
            chips.append(f'<span class="count-chip f-{slug} zero">{escape(short)} <b>0</b></span>')

    if b.get("highlights"):
        hl_title = "오늘의 핵심"
        hl_items = "".join(f'<li><span class="hl-text">{escape(h)}</span></li>' for h in b["highlights"])
    else:
        hl_title = "한눈에 보기"
        hl_items = "".join(
            f'<li><span class="hl-field f-{a["f"]["slug"]}">{escape(a["f"]["short"])}</span>'
            f'<a class="hl-text" href="#a-{a["id"]}">{escape(a["oneline"] or a["title"])}</a></li>'
            for name, _, _ in FIELDS for a in by_field[name]
        )

    sections, empty = [], []
    for name, slug, short in FIELDS:
        lst = by_field[name]
        if not lst:
            empty.append(name)
            continue
        f = FIELD_INFO[name]
        sections.append(f"""
<section class="field-sec f-{slug}" id="sec-{slug}">
  <h2><span class="sec-no">{f['no']}</span>{escape(name)}<span class="sec-count">{len(lst)}건</span>
    <a class="sec-more" href="/field/{slug}/">분야 전체 →</a></h2>
  {''.join(card(a) for a in lst)}
</section>""")
    empty_html = (f'<p class="empty-fields"><b>해당 기간 주요 기사 없음</b> {escape(" · ".join(empty))}</p>'
                  if empty else "")

    return f"""
{notice}
<section class="day-head">
  <p class="kicker">{kicker or ('최신 브리핑' if next_d is None else '브리핑')}</p>
  <h1>{kdate(d)}</h1>
  <p class="period">수집 기간 {escape(period)}</p>
  <p class="period">기사 {len(items)}건 · 국내 {n_dom} · 해외 {len(items) - n_dom}</p>
  <div class="counts">{''.join(chips)}</div>
  {day_switch(d, prev_d, next_d, first, last)}
</section>
<section class="highlights">
  <h2>{hl_title}</h2>
  <ol>{hl_items}</ol>
</section>
{''.join(sections)}
{empty_html}
"""


def recent_issues_aside(articles, latest):
    since = latest - timedelta(days=6)
    c = Counter(a["tag"] for a in articles if a["tag"] and a["d"] >= since)
    if not c:
        return ""
    items = "".join(
        f'<a class="tag" href="{tag_url(t)}">#{escape(t)} <b>{n}</b></a>'
        for t, n in c.most_common(12)
    )
    return f"""
<section class="recent-issues">
  <h2>최근 7일 많이 다룬 이슈</h2>
  <div class="tag-cloud">{items}</div>
</section>"""


def weekly_teaser(week):
    if not week:
        return ""
    end, start, n, tags = week
    tag_html = " ".join(f"#{escape(t)}" for t in tags[:3])
    return f"""
<a class="weekly-teaser" href="/weekly/{end.isoformat()}/">
  <span class="wt-kicker">주간 리포트</span>
  <span class="wt-title">{start.month}월 {start.day}일 ~ {end.month}월 {end.day}일 · 기사 {n}건</span>
  <span class="wt-tags">{tag_html}</span>
  <span class="wt-go">보기 →</span>
</a>"""


def build_dates(site, articles, briefings, latest_week=None):
    by_date = defaultdict(list)
    for a in articles:
        by_date[a["d"]].append(a)
    days = sorted(by_date)  # 오름차순
    for d in days:
        by_date[d].sort(key=lambda a: (FIELD_ORDER[a["field"]], a["row"]))
    first, last = days[0], days[-1]

    for i, d in enumerate(days):
        prev_d = days[i - 1] if i > 0 else None
        next_d = days[i + 1] if i < len(days) - 1 else None
        body = briefing_body(d, by_date[d], briefings, prev_d, next_d, first, last)
        write(f"d/{d.isoformat()}/index.html", site.layout(kdate(d, False), body, "archive"))

    today = site.built_at.date()
    notice = ""
    if last < today:
        notice = (f'<div class="notice">오늘({today.month}월 {today.day}일) 브리핑은 아직 올라오지 않았습니다. '
                  f'가장 최근인 {last.month}월 {last.day}일 브리핑을 보여드립니다.</div>')
    home = briefing_body(last, by_date[last], briefings,
                         days[-2] if len(days) > 1 else None, None, first, last, notice,
                         kicker="" if notice else "오늘의 브리핑")
    home += weekly_teaser(latest_week)
    home += recent_issues_aside(articles, last)
    write("index.html", site.layout("", home, "today"))
    write("dates.json", json.dumps([d.isoformat() for d in days]))
    return by_date, days


# ---------------------------------------------------------------- 날짜별(달력)

def build_archive(site, by_date, days):
    cal = calendar.Calendar(firstweekday=6)  # 일요일 시작
    months, y, m = [], days[-1].year, days[-1].month
    while (y, m) >= (days[0].year, days[0].month):
        months.append((y, m))
        y, m = (y, m - 1) if m > 1 else (y - 1, 12)

    head = "".join(f'<span class="cal-wd{" sun" if i == 0 else " sat" if i == 6 else ""}">{w}</span>'
                   for i, w in enumerate("일월화수목금토"))
    latest = days[-1]
    blocks = []
    for y, m in months:
        cells = []
        month_total = 0
        for d in cal.itermonthdates(y, m):
            if d.month != m:
                cells.append('<span class="cal-day out"></span>')
                continue
            wd = " sun" if d.weekday() == 6 else " sat" if d.weekday() == 5 else ""
            items = by_date.get(d)
            if not items:
                cells.append(f'<span class="cal-day{wd}"><span class="cd-num">{d.day}</span></span>')
                continue
            month_total += len(items)
            cnt = Counter(a["field"] for a in items)
            bar = "".join(f'<i class="f-{FIELD_INFO[n]["slug"]}" style="flex:{cnt[n]}" title="{escape(n)} {cnt[n]}건"></i>'
                          for n, _, _ in FIELDS if cnt[n])
            cur = " latest" if d == latest else ""
            cells.append(
                f'<a class="cal-day has{wd}{cur}" href="/d/{d.isoformat()}/" aria-label="{kdate(d)} 기사 {len(items)}건">'
                f'<span class="cd-num">{d.day}</span><span class="cd-count">{len(items)}<small>건</small></span>'
                f'<span class="cd-bar">{bar}</span></a>'
            )
        blocks.append(f"""
<section class="month">
  <h2>{y}년 {m}월 <small>기사 {month_total}건</small></h2>
  <div class="cal">{head}{''.join(cells)}</div>
</section>""")

    legend = "".join(f'<span class="legend-item"><span class="dot f-{s}"></span>{escape(sh)}</span>'
                     for _, s, sh in FIELDS)
    body = f"""
<section class="page-head">
  <h1>날짜별 브리핑</h1>
  <p class="period">{days[0]:%Y.%m.%d} ~ {days[-1]:%Y.%m.%d} · {len(days)}일 · 기사 {sum(len(v) for v in by_date.values())}건</p>
  <div class="legend">{legend}</div>
</section>
{''.join(blocks)}"""
    write("archive/index.html", site.layout("날짜별", body, "archive"))


# ---------------------------------------------------------------- 분야별

def build_fields(site, articles, latest):
    def tabs(cur):
        return "".join(
            f'<a class="tab f-{s}" href="/field/{s}/"' + (' aria-current="page"' if s == cur else "") + f">{escape(sh)}</a>"
            for _, s, sh in FIELDS
        )

    since7, since30 = latest - timedelta(days=6), latest - timedelta(days=29)
    for name, slug, short in FIELDS:
        items = sorted((a for a in articles if a["field"] == name),
                       key=lambda a: (a["d"], -a["row"]), reverse=True)
        n_dom = sum(1 for a in items if a["region"] == "국내")
        n7 = sum(1 for a in items if a["d"] >= since7)
        tags30 = Counter(a["tag"] for a in items if a["tag"] and a["d"] >= since30).most_common(10)
        tag_html = "".join(f'<a class="tag" href="{tag_url(t)}">#{escape(t)} <b>{n}</b></a>' for t, n in tags30)

        groups, cur_d, buf, cur_month = [], None, [], None

        def flush():
            if buf:
                groups.append(f'<div class="day-group" data-group><h3 class="group-date">'
                              f'<a href="/d/{cur_d.isoformat()}/">{mdate(cur_d)}</a></h3>'
                              f'<div class="rows">{"".join(buf)}</div></div>')

        for a in items:
            if a["d"] != cur_d:
                flush()
                buf = []
                if (a["d"].year, a["d"].month) != cur_month:
                    cur_month = (a["d"].year, a["d"].month)
                    groups.append(f'<h2 class="month-sep" data-month>{cur_month[0]}년 {cur_month[1]}월</h2>')
                cur_d = a["d"]
            buf.append(row(a))
        flush()

        present_paths = [p for p in PATHS if any(a["path"] == p for a in items)]
        body = f"""
<section class="page-head">
  <div class="tabs">{tabs(slug)}</div>
  <h1 class="f-{slug} with-bar">{escape(name)}</h1>
  <div class="stats">
    <div><b>{len(items)}</b><span>전체 기사</span></div>
    <div><b>{n_dom}</b><span>국내</span></div>
    <div><b>{len(items) - n_dom}</b><span>해외</span></div>
    <div><b>{n7}</b><span>최근 7일</span></div>
  </div>
  {f'<div class="sub-head">최근 30일 주요 이슈</div><div class="tag-cloud">{tag_html}</div>' if tag_html else ''}
  <div class="filters" data-filters>
    <div class="filter-group"><span class="fg-label">지역</span>{chip_buttons("region", REGIONS)}</div>
    <div class="filter-group"><span class="fg-label">영향경로</span>{chip_buttons("path", present_paths)}</div>
    <p class="filter-count"><b data-count>{len(items)}</b>건 · 한줄요약을 누르면 펼쳐집니다</p>
  </div>
</section>
<div data-rows>{''.join(groups) or '<p class="empty">아직 기사가 없습니다.</p>'}</div>
<p class="empty" data-empty hidden>조건에 맞는 기사가 없습니다.</p>"""
        write(f"field/{slug}/index.html", site.layout(short, body, "field"))


# ---------------------------------------------------------------- 이슈

def build_issues(site, articles):
    by_tag = defaultdict(list)
    for a in articles:
        if a["tag"]:
            by_tag[a["tag"]].append(a)

    entries = []
    for tag, items in by_tag.items():
        items.sort(key=lambda a: (a["d"], a["row"]))
        first, last = items[0]["d"], items[-1]["d"]
        main_field = Counter(a["field"] for a in items).most_common(1)[0][0]
        f = FIELD_INFO[main_field]
        n_dom = sum(1 for a in items if a["region"] == "국내")
        entries.append({"tag": tag, "n": len(items), "first": first, "last": last, "f": f})

        tl = "".join(f"""
<li class="tl-item">
  <div class="tl-date"><a href="/d/{a['date']}/#a-{a['id']}">{a['d']:%Y.%m.%d}</a></div>
  <div class="tl-body">{row(a, show_field=True)}</div>
</li>""" for a in items)
        span = (last - first).days + 1
        body = f"""
<section class="page-head">
  <p class="kicker"><a href="/issues/">← 이슈 흐름</a></p>
  <h1>#{escape(tag)}</h1>
  <div class="stats">
    <div><b>{len(items)}</b><span>기사</span></div>
    <div><b>{span}</b><span>일간 추적</span></div>
    <div><b>{n_dom}</b><span>국내</span></div>
    <div><b>{len(items) - n_dom}</b><span>해외</span></div>
  </div>
  <p class="period">{first:%Y.%m.%d} ~ {last:%Y.%m.%d} · 주 분야 {escape(f['name'])} · 오래된 기사부터 순서대로</p>
</section>
<ol class="timeline">{tl}</ol>"""
        write(f"issue/{short_hash(tag, 8)}/index.html", site.layout(f"#{tag}", body, "issue"))

    entries.sort(key=lambda e: (e["last"], e["n"]), reverse=True)
    lis = "".join(
        f'<li class="issue-item" data-text="{escape(e["tag"])}" data-field="{e["f"]["slug"]}" '
        f'data-last="{e["last"].isoformat()}" data-n="{e["n"]}">'
        f'<a href="{tag_url(e["tag"])}" class="f-{e["f"]["slug"]}">'
        f'<span class="it-name">#{escape(e["tag"])}</span>'
        f'<span class="it-meta"><span class="dot"></span>{escape(e["f"]["short"])} · {e["n"]}건 · '
        f'{e["first"]:%m.%d}~{e["last"]:%m.%d}</span></a></li>'
        for e in entries
    )
    body = f"""
<section class="page-head">
  <h1>이슈 흐름</h1>
  <p class="period">같은 이슈태그의 기사를 날짜순으로 이어 봅니다. ({len(entries)}개)</p>
  <input class="search" type="search" placeholder="이슈 이름으로 찾기 (예: 8주룰, 로보택시)" data-issue-search>
  <div class="filters" data-issue-filters>
    <div class="filter-group"><span class="fg-label">분야</span>{chip_buttons("field", [s for _, s, _ in FIELDS], [sh for _, _, sh in FIELDS])}</div>
    <div class="filter-group"><span class="fg-label">정렬</span>
      <button type="button" data-sort="last" aria-pressed="true">최근 다룬 순</button>
      <button type="button" data-sort="n" aria-pressed="false">기사 많은 순</button></div>
  </div>
</section>
<ul class="issue-list" data-issue-list>{lis}</ul>
<p class="empty" data-empty hidden>찾는 이슈가 없습니다.</p>"""
    write("issues/index.html", site.layout("이슈 흐름", body, "issue"))
    return len(entries)


# ---------------------------------------------------------------- 주간 리포트

def week_end_of(d):
    """토~금을 한 주로 보고, 그 주의 금요일을 돌려준다."""
    return d + timedelta(days=(4 - d.weekday()) % 7)


def delta_text(cur, prev):
    diff = cur - prev
    if diff > 0:
        return f'<span class="delta">▲{diff}</span>'
    if diff < 0:
        return f'<span class="delta">▼{-diff}</span>'
    return '<span class="delta">-</span>'


def bar_chart(rows, aria):
    """가로 막대. rows: [(라벨html, 값, 증감html, 툴팁, 분야클래스)]"""
    top = max((v for _, v, _, _, _ in rows), default=0) or 1
    out = []
    for label, v, delta, tip, fcls in rows:
        w = 0 if v == 0 else max(v / top * 100, 2)
        out.append(
            f'<div class="bar-row {fcls}" tabindex="0" data-tip="{escape(tip)}" aria-label="{escape(tip)}">'
            f'<span class="bar-label">{label}</span>'
            f'<span class="bar-track"><span class="bar" style="width:{w:.1f}%"></span></span>'
            f'<span class="bar-val">{v}</span>{delta}</div>'
        )
    return f'<div class="bars" role="list" aria-label="{escape(aria)}">{"".join(out)}</div>'


def build_weekly(site, articles, notes, latest):
    weeks = defaultdict(list)
    for a in articles:
        weeks[week_end_of(a["d"])].append(a)
    ends = sorted(e for e in weeks if e <= latest)  # 금요일 브리핑까지 끝난 주만
    if not ends:
        write("weekly/index.html", site.layout("주간 리포트", '<section class="page-head"><h1>주간 리포트</h1>'
                                                '<p class="period">아직 완성된 주가 없습니다. 매주 금요일에 올라옵니다.</p></section>', "weekly"))
        return None, 0

    first_seen = {}
    for a in sorted(articles, key=lambda a: (a["d"], a["row"])):
        if a["tag"]:
            first_seen.setdefault(a["tag"], a["d"])

    cards = []
    for i, end in enumerate(ends):
        start = end - timedelta(days=6)
        items = sorted(weeks[end], key=lambda a: (a["d"], FIELD_ORDER[a["field"]], a["row"]))
        prev_items = weeks.get(end - timedelta(days=7), [])
        n_dom = sum(1 for a in items if a["region"] == "국내")
        n_days = len({a["d"] for a in items})
        tags_week = Counter(a["tag"] for a in items if a["tag"])
        cum = Counter(a["tag"] for a in articles if a["tag"] and a["d"] <= end)

        # 주요 이슈: 이번 주 2건 이상 우선, 최대 5개
        ranked = sorted(tags_week.items(),
                        key=lambda kv: (kv[1], max(a["d"] for a in items if a["tag"] == kv[0])), reverse=True)
        top = [t for t, n in ranked if n >= 2][:5] or [t for t, _ in ranked[:3]]
        top_html = []
        for t in top:
            lst = [a for a in items if a["tag"] == t]
            is_new = first_seen.get(t, start) >= start
            lis = "".join(
                f'<li><a href="/d/{a["date"]}/#a-{a["id"]}"><span class="ti-date">{sdate(a["d"])}</span>'
                f'<span>{escape(a["oneline"] or a["title"])}</span></a></li>' for a in lst)
            top_html.append(f"""
<li class="ti">
  <div class="ti-head"><a class="ti-name" href="{tag_url(t)}">#{escape(t)}</a>
    {'<span class="badge follow">새 이슈</span>' if is_new else ''}
    <span class="ti-meta">이번 주 {len(lst)}건 · 누적 {cum[t]}건</span></div>
  <ul class="ti-list">{lis}</ul>
</li>""")
        new_tags = [t for t in tags_week if first_seen.get(t) and first_seen[t] >= start and t not in top]
        new_html = "".join(f'<a class="tag" href="{tag_url(t)}">#{escape(t)}</a>' for t in new_tags)

        cnt, pcnt = Counter(a["field"] for a in items), Counter(a["field"] for a in prev_items)
        field_chart = bar_chart([
            (f'<span class="dot"></span>{escape(short)}', cnt[name], delta_text(cnt[name], pcnt[name]),
             f"{name}: 이번 주 {cnt[name]}건, 지난 주 {pcnt[name]}건", f"f-{slug}")
            for name, slug, short in FIELDS
        ], "분야별 기사 수")
        pth, ppth = Counter(a["path"] for a in items), Counter(a["path"] for a in prev_items)
        path_chart = bar_chart([
            (escape(p), pth[p], delta_text(pth[p], ppth[p]),
             f"{p}: 이번 주 {pth[p]}건, 지난 주 {ppth[p]}건", "accent") for p in PATHS
        ], "영향경로별 기사 수")

        note = notes.get(end.isoformat(), {})
        note_html = ""
        if note.get("summary") or note.get("next"):
            paras = "".join(f"<p>{escape(p)}</p>" for p in note.get("summary", "").splitlines() if p.strip())
            nxt = "".join(f"<li>{escape(p.lstrip('-·• ').strip())}</li>"
                          for p in note.get("next", "").splitlines() if p.strip())
            note_html = f"""
<section class="w-sec note">
  <h2>주간 총평</h2>{paras}
  {f'<h3>다음 주 관전 포인트</h3><ul>{nxt}</ul>' if nxt else ''}
</section>"""

        by_field = defaultdict(list)
        for a in items:
            by_field[a["field"]].append(a)
        field_lists = "".join(f"""
<div class="w-field f-{slug}">
  <h3><span class="dot"></span>{escape(name)} <small>{len(by_field[name])}건</small></h3>
  <div class="rows">{''.join(row(a) for a in by_field[name])}</div>
</div>""" for name, slug, _ in FIELDS if by_field[name])

        follows = [a for a in items if a["is_follow"]]
        follow_html = ("".join(row(a, show_field=True) for a in follows))

        prev_e = ends[i - 1] if i > 0 else None
        next_e = ends[i + 1] if i < len(ends) - 1 else None
        nav = f"""
<div class="day-switch">
  {f'<a class="ds-btn" href="/weekly/{prev_e.isoformat()}/" data-prev>← 지난 주</a>' if prev_e else '<span class="ds-btn disabled">←</span>'}
  <a class="ds-btn ds-mid" href="/weekly/">전체 주간 리포트</a>
  {f'<a class="ds-btn" href="/weekly/{next_e.isoformat()}/" data-next>다음 주 →</a>' if next_e else '<span class="ds-btn disabled">→</span>'}
</div>"""

        body = f"""
<section class="page-head">
  <p class="kicker">주간 리포트 · {end.month}월 {end.day}일(금) 발행</p>
  <h1>{start.month}월 {start.day}일 ~ {end.month}월 {end.day}일</h1>
  <p class="period">{start:%Y.%m.%d}(토) ~ {end:%Y.%m.%d}(금) 브리핑 {n_days}일분{'' if n_days == 7 else f' (7일 중 {7 - n_days}일 브리핑 없음)'}</p>
  <div class="stats">
    <div><b>{len(items)}</b><span>기사 {delta_text(len(items), len(prev_items)) if prev_items else ''}</span></div>
    <div><b>{n_dom}</b><span>국내</span></div>
    <div><b>{len(items) - n_dom}</b><span>해외</span></div>
    <div><b>{len(tags_week)}</b><span>다룬 이슈</span></div>
  </div>
  {nav}
</section>
{note_html}
<section class="w-sec">
  <h2>이번 주 주요 이슈</h2>
  <ol class="top-issues">{''.join(top_html)}</ol>
  {f'<div class="sub-head">이번 주 새로 등장한 이슈</div><div class="tag-cloud">{new_html}</div>' if new_html else ''}
</section>
<section class="w-sec w-charts">
  <div><h2>분야별 기사 수</h2><p class="chart-note">막대: 이번 주 · 오른쪽: 지난 주 대비</p>{field_chart}</div>
  <div><h2>영향경로별 기사 수</h2><p class="chart-note">국내 자동차보험에 주는 영향 경로 기준</p>{path_chart}</div>
</section>
{f'<section class="w-sec"><h2>후속 보도 <small>{len(follows)}건</small></h2><div class="rows">{follow_html}</div></section>' if follows else ''}
<section class="w-sec">
  <h2>분야별 전체 기사</h2>
  <p class="chart-note">한줄요약을 누르면 3줄 요약과 시사점이 펼쳐집니다.</p>
  {field_lists}
</section>"""
        write(f"weekly/{end.isoformat()}/index.html",
              site.layout(f"주간 리포트 {start.month}.{start.day}~{end.month}.{end.day}", body, "weekly"))

        top3 = "".join(f'<span class="tag">#{escape(t)}</span>' for t in top[:3])
        cards.append(f"""
<li><a class="week-card" href="/weekly/{end.isoformat()}/">
  <span class="wc-date">{start.month}월 {start.day}일 ~ {end.month}월 {end.day}일</span>
  <span class="wc-meta">기사 {len(items)}건 · 국내 {n_dom} · 해외 {len(items) - n_dom}{' · 총평 있음' if note_html else ''}</span>
  <span class="wc-tags">{top3}</span>
</a></li>""")

    body = f"""
<section class="page-head">
  <h1>주간 리포트</h1>
  <p class="period">매주 금요일, 토요일~금요일 브리핑을 모아 주요 이슈와 분야별 흐름을 정리합니다. ({len(ends)}주)</p>
</section>
<ul class="week-list">{''.join(reversed(cards))}</ul>"""
    write("weekly/index.html", site.layout("주간 리포트", body, "weekly"))

    last_end = ends[-1]
    last_items = weeks[last_end]
    last_tags = [t for t, _ in Counter(a["tag"] for a in last_items if a["tag"]).most_common(3)]
    return (last_end, last_end - timedelta(days=6), len(last_items), last_tags), len(ends)


# ---------------------------------------------------------------- 기타

def build_misc(site):
    shutil.copytree(STATIC, OUT / "static")
    # Cloudflare Pages: 검색엔진 수집 차단
    (OUT / "_headers").write_text("/*\n  X-Robots-Tag: noindex, nofollow\n", encoding="utf-8")
    (OUT / "robots.txt").write_text("User-agent: *\nDisallow: /\n", encoding="utf-8")
    write("404.html", site.layout("페이지 없음", '<section class="page-head"><h1>페이지를 찾을 수 없습니다</h1>'
                                   '<p><a href="/">오늘의 브리핑으로 →</a></p></section>'))


def main():
    articles, briefings, weekly_notes, problems = load()
    if not articles:
        sys.exit("유효한 기사가 하나도 없어 빌드를 중단합니다.")
    if OUT.exists():
        shutil.rmtree(OUT)
    OUT.mkdir()

    site = Site(datetime.now(KST))
    latest = max(a["d"] for a in articles)
    latest_week, n_weeks = build_weekly(site, articles, weekly_notes, latest)
    by_date, days = build_dates(site, articles, briefings, latest_week)
    build_archive(site, by_date, days)
    build_fields(site, articles, days[-1])
    n_issues = build_issues(site, articles)
    build_misc(site)

    print(f"완료: 기사 {len(articles)}건, 브리핑 {len(days)}일, 이슈 {n_issues}개, 주간 {n_weeks}주, 최신 {days[-1]}")
    if problems:
        print(f"확인 필요 {len(problems)}건:")
        for p in problems:
            print("  -", p)


if __name__ == "__main__":
    main()
