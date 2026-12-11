# 자동차보험 뉴스 브리핑 사이트

매일 06:30 예약작업이 구글 시트 '자동차보험 뉴스 DB'의 '기사' 탭에 쌓은 기사를 읽어,
**링크를 아는 사람만** 볼 수 있는 정적 웹사이트(GitHub Pages)로 게시합니다.

```
[06:30 일일 브리핑 예약작업] → 시트 '기사' 탭
[금 08:20 주간 총평 예약작업] → 시트 '주간리포트' 탭
          ↓ 매일 08:00 / 09:30 (GitHub Actions)
fetch_sheet.py(웹에 게시된 CSV) → build.py → GitHub Pages /jabo-news/<SITE_KEY>/
```

사이트는 추측할 수 없는 비밀 경로(`SITE_KEY`) 아래에만 올라갑니다. `https://<계정>.github.io/jabo-news/`
자체에는 빈 페이지만 있고, 모든 페이지에 검색엔진 수집 차단(noindex)이 걸려 있습니다.
링크를 받은 사람은 로그인 없이 볼 수 있으니, 링크는 볼 사람에게만 전달합니다.

## 화면
| 주소 | 내용 |
|---|---|
| `/` | 최신 브리핑 (한눈에 보기, 분야별 기사 카드, 최근 7일 이슈, 최신 주간 리포트) |
| `/d/YYYY-MM-DD/` | 날짜별 브리핑, 이전/다음 날 이동 |
| `/archive/` | 월별 달력 (날짜별 기사 수·분야 비율) |
| `/field/{auto,av,ev,uam,mobility,safety}/` | 분야별 최신순 목록, 지역·영향경로 필터 |
| `/issues/`, `/issue/<id>/` | 이슈태그별 날짜순 타임라인 |
| `/weekly/`, `/weekly/YYYY-MM-DD/` | 주간 리포트 (토~금, 금요일 날짜 기준), 주간 총평 포함 |

## 파일
- `fetch_sheet.py` — '웹에 게시'된 시트의 '기사'·'주간리포트' 탭을 CSV로 읽어 `data/sheet.json` 저장. 키 불필요
- `build.py` — `data/sheet.json` → `dist/` 생성. 표준 라이브러리만 사용. 잘못된 행은 빼고 로그에 남김.
  환경변수 `SITE_BASE`로 하위 경로를 지정
- `static/` — 스타일과 화면 스크립트
- `.github/workflows/deploy.yml` — 매일 자동 빌드·GitHub Pages 배포

## 로컬에서 보기
```
py build.py
py -m http.server 8765 --directory dist
```
`data/sheet.json`이 있어야 합니다(CI에서는 `fetch_sheet.py`가 만듭니다).

## 처음 한 번 설정
1. **시트 웹에 게시**: 구글 시트 → 파일 → 공유 → 웹에 게시 → `전체 문서` · `웹페이지` → 게시.
   나온 링크(`https://docs.google.com/spreadsheets/d/e/2PACX-.../pubhtml`)를 복사합니다.
2. **GitHub 비밀값** (Settings → Secrets and variables → Actions)

   | 이름 | 값 |
   |---|---|
   | `SHEET_PUB_URL` | 1)의 웹 게시 링크 |
   | `SITE_KEY` | 사이트 비밀 경로로 쓸 임의 문자열(영문·숫자 20자 이상) |

3. **GitHub Pages**: Settings → Pages → Source를 `GitHub Actions`로 지정합니다.
4. Actions 탭에서 워크플로를 수동 실행하면 `https://<계정>.github.io/jabo-news/<SITE_KEY>/` 에 올라갑니다.

링크가 퍼졌을 때는 `SITE_KEY`를 새 값으로 바꾸고 워크플로를 다시 실행하면 이전 링크는 더 이상 열리지 않습니다.

## '주간리포트' 탭
머리글: `기준일 | 총평 | 다음주 관전포인트` (기준일은 그 주 금요일 `YYYY-MM-DD`).
매주 금요일 08:20 클라우드 예약작업 '자동차보험 뉴스 주간 총평'이 채웁니다.
값이 있으면 해당 주간 리포트 상단에 **주간 총평**과 **다음 주 관전 포인트**를 보여줍니다.
없어도 주간 리포트(주요 이슈 TOP5, 분야·영향경로별 기사 수, 후속 보도, 분야별 전체 기사)는 자동으로 만들어집니다.
