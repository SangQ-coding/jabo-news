#!/usr/bin/env python3
"""'웹에 게시'된 구글 시트를 CSV로 읽어 data/sheet.json 으로 저장한다.

GitHub Actions에서 실행한다. 표준 라이브러리만 사용하고 키가 필요 없다.
환경변수:
  SHEET_PUB_URL  시트의 '웹에 게시' 링크 (예: https://docs.google.com/spreadsheets/d/e/2PACX-.../pubhtml)
"""
import csv
import io
import json
import os
import re
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

OUT = Path(__file__).resolve().parent / "data" / "sheet.json"

# 탭 이름: gid (시트 URL의 #gid= 값)
TABS = {"articles": ("기사", 0), "weekly": ("주간리포트", 293738051)}


def csv_url(pub_url, gid):
    m = re.search(r"(https://docs\.google\.com/spreadsheets/d/e/[^/]+)", pub_url)
    if not m:
        sys.exit("SHEET_PUB_URL 형식이 올바르지 않습니다. '웹에 게시'에서 받은 링크를 넣어 주세요.")
    return f"{m.group(1)}/pub?gid={gid}&single=true&output=csv"


def fetch_csv(url, required):
    for attempt in range(3):
        try:
            with urllib.request.urlopen(url, timeout=60) as res:
                text = res.read().decode("utf-8")
            if text.lstrip().startswith("<"):  # 게시되지 않은 탭은 HTML 오류 페이지가 온다
                raise ValueError("CSV가 아닌 응답")
            return [row for row in csv.reader(io.StringIO(text))]
        except (urllib.error.URLError, ValueError) as e:
            if attempt == 2:
                if required:
                    sys.exit(f"시트를 읽지 못했습니다: {e}")
                return None
            time.sleep(5)


def status_of(url):
    try:
        with urllib.request.urlopen(url, timeout=60) as res:
            return res.status
    except urllib.error.HTTPError as e:
        return e.code
    except urllib.error.URLError as e:
        return str(e.reason)


def diagnose(pub):
    """실패 원인을 좁히기 위한 정보를 링크 키 없이 출력한다."""
    m = re.search(r"/d/e/([^/?#]+)", pub)
    key = m.group(1) if m else ""
    shape = re.sub(r"/d/e/[^/?#]+", "/d/e/<키>", pub)
    print(f"[진단] 링크 길이 {len(pub)}자, 키 길이 {len(key)}자, 모양: {shape}")
    if key:
        base = f"https://docs.google.com/spreadsheets/d/e/{key}"
        print(f"[진단] pubhtml 응답: {status_of(base + '/pubhtml')}")
        print(f"[진단] 첫 탭 CSV 응답: {status_of(base + '/pub?output=csv')}")


def main():
    pub = os.environ.get("SHEET_PUB_URL", "").strip()
    if not pub:
        sys.exit("SHEET_PUB_URL 환경변수가 필요합니다.")

    articles = fetch_csv(csv_url(pub, TABS["articles"][1]), required=False)
    if articles is None:
        diagnose(pub)
        sys.exit("'기사' 탭을 읽지 못했습니다. 위 [진단] 줄을 확인해 주세요.")
    if not articles or articles[0][:1] != ["브리핑일"]:
        sys.exit("'기사' 탭 머리글을 찾지 못했습니다. 게시 설정을 확인해 주세요.")
    weekly = fetch_csv(csv_url(pub, TABS["weekly"][1]), required=False)
    if weekly and weekly[0][:1] != ["기준일"]:
        weekly = None

    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(
        json.dumps(
            {
                "fetched_at": datetime.now(timezone.utc).isoformat(),
                "articles": articles,
                "briefings": None,
                "weekly": weekly,
            },
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    print(f"기사 {len(articles) - 1}행, 주간리포트 {'없음' if weekly is None else len(weekly) - 1}행 저장")


if __name__ == "__main__":
    main()
