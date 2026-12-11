# 자동차보험 뉴스 브리핑 사이트

매일 06:30 예약작업이 구글 시트 '자동차보험 뉴스 DB'의 '기사' 탭에 쌓은 기사를 읽어,
지정한 사람만 볼 수 있는 정적 웹사이트로 게시합니다.

```
[06:30 예약작업] → 구글 시트 '기사' 탭
                       ↓ 매일 08:00 / 09:30 (GitHub Actions)
   fetch_sheet.py → build.py → dist/ → Cloudflare Pages (Cloudflare Access로 접근 제한)
```

## 화면
| 주소 | 내용 |
|---|---|
| `/` | 최신 브리핑 (한눈에 보기, 분야별 기사 카드, 최근 7일 이슈) |
| `/d/YYYY-MM-DD/` | 날짜별 브리핑, 이전/다음 날 이동 |
| `/archive/` | 월별 달력 (날짜별 기사 수·분야 비율) |
| `/field/{auto,av,ev,uam,mobility,safety}/` | 분야별 최신순 목록, 지역·영향경로 필터 |
| `/issues/`, `/issue/<id>/` | 이슈태그별 날짜순 타임라인 |
| `/weekly/`, `/weekly/YYYY-MM-DD/` | 주간 리포트 (토~금, 금요일 날짜 기준). 매주 금요일 빌드 때 새 주가 추가됨 |

## 파일
- `fetch_sheet.py` — 서비스 계정으로 시트를 읽어 `data/sheet.json` 저장 (CI에서 실행)
- `build.py` — `data/sheet.json` → `dist/` 생성. 표준 라이브러리만 사용. 잘못된 행은 빼고 로그에 남김
- `static/` — 스타일과 필터 스크립트
- `.github/workflows/deploy.yml` — 매일 자동 빌드·배포

## 로컬에서 보기
```
py build.py
py -m http.server 8765 --directory dist
```
`data/sheet.json`이 있어야 합니다(CI에서는 `fetch_sheet.py`가 만듭니다).

## 처음 한 번 설정

### 1) 구글 서비스 계정 (시트 읽기 전용)
1. Google Cloud Console에서 프로젝트를 만들고 **Google Sheets API**를 사용 설정합니다.
2. IAM → 서비스 계정 → 만들기 → 키 → 새 키(JSON) 다운로드.
3. 서비스 계정 이메일(`...@...iam.gserviceaccount.com`)을 시트에 **뷰어**로 공유합니다.

### 2) Cloudflare Pages
1. Cloudflare 계정에 로그인(없으면 가입)하고, 대시보드 오른쪽의 **계정 ID**를 복사해 둡니다.
2. 내 프로필 → API 토큰 → 토큰 만들기 → 사용자 지정: 권한 `계정 · Cloudflare Pages · 편집`.
3. Pages 프로젝트(`jabo-news`)는 첫 배포 때 워크플로가 자동으로 만듭니다.

### 3) 접근 제한 (Cloudflare Access, 50명까지 무료)
1. Zero Trust → Access → Applications → Add → **Self-hosted**.
2. 도메인: `jabo-news.pages.dev` (미리보기 주소까지 막으려면 `*.jabo-news.pages.dev`도 추가).
3. 정책: Allow → Include → **Emails**에 볼 사람 이메일을 적습니다.
4. 로그인 방법: **One-time PIN**(이메일로 받은 코드로 로그인).

### 4) GitHub 저장소 (비공개)
Settings → Secrets and variables → Actions 에 등록:

| 이름 | 값 |
|---|---|
| `GOOGLE_SERVICE_ACCOUNT_JSON` | 1)에서 받은 키 JSON 전체 |
| `SHEET_ID` | 스프레드시트 ID |
| `CLOUDFLARE_API_TOKEN` | 2)의 API 토큰 |
| `CLOUDFLARE_ACCOUNT_ID` | 2)의 계정 ID |

Pages 프로젝트 이름이 `jabo-news`가 아니면 Variables에 `CF_PAGES_PROJECT`를 추가합니다.
등록 후 Actions 탭에서 워크플로를 수동 실행해 첫 배포를 확인합니다.

## 선택: '브리핑' 탭
시트에 '브리핑' 탭(머리글: `브리핑일 | 수집기간 | 핵심1 | 핵심2 | 핵심3`)이 있으면,
홈 상단에 '한눈에 보기' 대신 그날의 **오늘의 핵심**을 보여줍니다. 없으면 자동으로 한눈에 보기를 씁니다.

## 선택: '주간리포트' 탭
시트에 '주간리포트' 탭(머리글: `기준일 | 총평 | 다음주 관전포인트`, 기준일은 그 주 금요일 `YYYY-MM-DD`)이 있으면
해당 주간 리포트 상단에 **주간 총평**과 **다음 주 관전 포인트**를 보여줍니다. 줄바꿈으로 문단·항목을 나눕니다.
없어도 주간 리포트(주요 이슈 TOP5, 분야·영향경로별 기사 수, 후속 보도, 분야별 전체 기사)는 자동으로 만들어집니다.