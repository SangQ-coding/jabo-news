#!/usr/bin/env python3
"""구글 시트 '자동차보험 뉴스 DB'를 읽어 data/sheet.json 으로 저장한다.

GitHub Actions에서 실행한다. 필요한 환경변수:
  GOOGLE_SERVICE_ACCOUNT_JSON  서비스 계정 키(JSON 전체 문자열)
  SHEET_ID                     스프레드시트 ID
필요 패키지: google-auth, requests
"""
import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import quote

from google.auth.transport.requests import AuthorizedSession
from google.oauth2 import service_account

SCOPES = ["https://www.googleapis.com/auth/spreadsheets.readonly"]
OUT = Path(__file__).resolve().parent / "data" / "sheet.json"


def get_range(session, sheet_id, rng):
    url = (
        f"https://sheets.googleapis.com/v4/spreadsheets/{sheet_id}/values/{quote(rng)}"
        "?valueRenderOption=FORMATTED_VALUE"
    )
    res = session.get(url, timeout=60)
    if res.status_code == 400:  # 탭이 없을 때
        return None
    res.raise_for_status()
    return res.json().get("values", [])


def main():
    key = os.environ.get("GOOGLE_SERVICE_ACCOUNT_JSON")
    sheet_id = os.environ.get("SHEET_ID")
    if not key or not sheet_id:
        sys.exit("GOOGLE_SERVICE_ACCOUNT_JSON 과 SHEET_ID 환경변수가 필요합니다.")

    creds = service_account.Credentials.from_service_account_info(json.loads(key), scopes=SCOPES)
    session = AuthorizedSession(creds)

    articles = get_range(session, sheet_id, "'기사'!A:O")
    if not articles:
        sys.exit("'기사' 탭을 읽지 못했습니다.")
    briefings = get_range(session, sheet_id, "'브리핑'!A:F")  # 선택: 없으면 None
    weekly = get_range(session, sheet_id, "'주간리포트'!A:C")  # 선택: 없으면 None

    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(
        json.dumps(
            {
                "fetched_at": datetime.now(timezone.utc).isoformat(),
                "articles": articles,
                "briefings": briefings,
                "weekly": weekly,
            },
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    print(f"기사 {len(articles) - 1}행, 브리핑 {'없음' if briefings is None else len(briefings) - 1}행, "
          f"주간리포트 {'없음' if weekly is None else len(weekly) - 1}행 저장")


if __name__ == "__main__":
    main()
