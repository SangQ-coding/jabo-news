# 자동차보험 뉴스 브리핑 사이트

매일 06:30 예약작업이 만든 브리핑 메일(지메일 임시보관함)을 07:00 클라우드 예약작업이 시트와 같은 15개 항목으로 나눠
비공개 저장소 `jabo-news-data`에 쌓고, 이 저장소의 배포 작업이 그걸 읽어 **링크를 아는 사람만** 볼 수 있는
정적 웹사이트(GitHub Pages)로 게시합니다.

```
[06:30 일일 브리핑 예약작업] → 지메일 임시보관함
[07:00 '자동차보험 뉴스 사이트 데이터' 예약작업] → jabo-news-data/days/날짜.json (비공개)
[금 08:20 '자동차보험 뉴스 주간 총평' 예약작업] → jabo-news-data/weekly/날짜.json
          ↓ 매일 08:00 / 09:30 (GitHub Actions, 읽기 전용 배포 키)
load_data.py → build.py → GitHub Pages /jabo-news/<SITE_KEY>/
```

사이트는 추측할 수 없는 비밀 경로(`SITE_KEY`) 아래에만 올라갑니다. `https://<계정>.github.io/jabo-news/`
자체에는 빈 페이지만 있고, 모든 페이지에 검색엔진 수집 차단(noindex)이 걸려 있습니다.
이 저장소는 공개지만 기사 데이터는 들어 있지 않습니다. 링크는 볼 사람에게만 전달합니다.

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
- `load_data.py` — 데이터 저장소의 `days/`·`weekly/` 파일을 모아 `data/sheet.json` 생성
- `build.py` — `data/sheet.json` → `dist/` 생성. 표준 라이브러리만 사용. 잘못된 행은 빼고 로그에 남김.
  환경변수 `SITE_BASE`로 하위 경로를 지정
- `static/` — 스타일과 화면 스크립트
- `.github/workflows/deploy.yml` — 매일 자동 빌드·GitHub Pages 배포

## 로컬에서 보기
```
git clone https://github.com/SangQ-coding/jabo-news-data.git ../jabo-news-data
py load_data.py ../jabo-news-data
py build.py
py -m http.server 8765 --directory dist
```

## 설정 (GitHub 비밀값)
| 이름 | 값 |
|---|---|
| `DATA_DEPLOY_KEY` | `jabo-news-data`의 읽기 전용 배포 키(개인 키) |
| `SITE_KEY` | 사이트 비밀 경로로 쓰는 임의 문자열 |

Settings → Pages → Source는 `GitHub Actions`입니다.
링크가 퍼졌을 때는 `SITE_KEY`를 새 값으로 바꾸고 워크플로를 다시 실행하면 이전 링크는 더 이상 열리지 않습니다.

## 데이터 형식
`jabo-news-data/days/YYYY-MM-DD.json`: `{"브리핑일", "수집기간", "오늘의 핵심": [...], "기사": [...]}`.
기사 항목은 시트와 같은 15개(`브리핑일 분야 제목 후속 출처 게시일시 요약1 요약2 요약3 시사점 원문링크 국내/해외 한줄요약 영향경로 이슈태그`)에 홈페이지용 `짧은요약`(핵심 키워드 위주 3줄 목록)이 더해집니다.
화면에는 `짧은요약`을 보여주고, 원래 3줄 요약은 '요약 자세히'를 누르면 펼쳐집니다(`짧은요약`이 없으면 원래 요약을 그대로 보여줌).
`jabo-news-data/weekly/YYYY-MM-DD.json`(기준일은 금요일): `{"기준일", "총평", "다음주 관전포인트"}`.
주간 총평이 없어도 주간 리포트(주요 이슈 TOP5, 분야·영향경로별 기사 수, 후속 보도, 분야별 전체 기사)는 자동으로 만들어집니다.