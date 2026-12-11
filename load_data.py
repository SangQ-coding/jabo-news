#!/usr/bin/env python3
"""비공개 데이터 저장소(jabo-news-data)의 파일을 모아 data/sheet.json 으로 만든다.

  py load_data.py <데이터 저장소 경로>

- days/YYYY-MM-DD.json   하루치 브리핑 ({"브리핑일", "수집기간", "오늘의 핵심", "기사": [15개 항목 + "짧은요약"(3줄 목록)]})
- weekly/YYYY-MM-DD.json 주간 총평 ({"기준일", "총평", "다음주 관전포인트"})
build.py는 시트와 같은 행 형식을 읽으므로, 여기서 머리글 + 행 목록으로 바꿔 준다.
표준 라이브러리만 사용한다.
"""
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

OUT = Path(__file__).resolve().parent / "data" / "sheet.json"
ARTICLE_COLS = ["브리핑일", "분야", "제목", "후속", "출처", "게시일시", "요약1", "요약2", "요약3",
                "시사점", "원문링크", "국내/해외", "한줄요약", "영향경로", "이슈태그",
                "짧은요약1", "짧은요약2", "짧은요약3"]
WEEKLY_COLS = ["기준일", "총평", "다음주 관전포인트"]


def read_json(path):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        print(f"건너뜀: {path.name} ({e})")
        return None


def text(v):
    if isinstance(v, list):  # 관전포인트를 목록으로 저장한 경우
        return "\n".join(str(x) for x in v)
    return "" if v is None else str(v)


def main():
    if len(sys.argv) != 2:
        sys.exit("사용법: py load_data.py <데이터 저장소 경로>")
    root = Path(sys.argv[1])
    day_files = sorted((root / "days").glob("*.json"))
    if not day_files:
        sys.exit(f"{root / 'days'} 에 브리핑 파일이 없습니다.")

    articles = [ARTICLE_COLS]
    for f in day_files:
        doc = read_json(f)
        if not doc:
            continue
        day = doc.get("브리핑일") or f.stem
        for a in doc.get("기사") or []:
            short = a.get("짧은요약") or []  # 홈페이지용 짧은 요약 3줄(목록)
            a = {**a, "브리핑일": a.get("브리핑일") or day,
                 **{f"짧은요약{i + 1}": short[i] if i < len(short) else "" for i in range(3)}}
            articles.append([text(a.get(c)) for c in ARTICLE_COLS])

    weekly = [WEEKLY_COLS]
    for f in sorted((root / "weekly").glob("*.json")):
        doc = read_json(f)
        if doc:
            weekly.append([text(doc.get(c)) for c in WEEKLY_COLS])

    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps({
        "fetched_at": datetime.now(timezone.utc).isoformat(),
        "articles": articles,
        "briefings": None,  # 처음 버전과 같게 홈 상단은 '한눈에 보기'(한줄요약)로 보여준다
        "weekly": weekly if len(weekly) > 1 else None,
    }, ensure_ascii=False), encoding="utf-8")
    print(f"브리핑 {len(day_files)}일, 기사 {len(articles) - 1}건, 주간 총평 {len(weekly) - 1}건")


if __name__ == "__main__":
    main()
