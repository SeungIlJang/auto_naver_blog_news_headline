# Auto Blog Headline

Google 뉴스에서 오늘의 주요 토픽을 수집하고, 네이버 블로그에 자동으로 포스팅하는 도구입니다.

## 주요 기능

- **토픽 자동 수집**: Google News RSS에서 오늘의 핫이슈 가져오기
- **뉴스 검색**: 네이버 뉴스 API로 관련 기사 5개 수집
- **이미지 자동 추출**: 뉴스 기사에서 대표 이미지 추출
- **블로그 글 생성**: SEO 최적화된 HTML 포스트 자동 생성 (1000자 이상)
- **해시태그 자동 생성**: 토픽 기반 해시태그 30개 생성
- **자동 포스팅**: Playwright로 네이버 블로그에 자동 발행
- **중복 방지**: 이미 작성한 토픽은 건너뛰기
- **오래된 파일 정리**: 3일 이전 파일 자동 삭제

## 설치

### 1. 의존성 설치

```bash
# uv 사용 시
uv sync

# pip 사용 시
pip install -e .
```

### 2. Playwright 브라우저 설치

```bash
playwright install chromium
```

### 3. 환경 변수 설정

`.env` 파일 생성:

```env
NAVER_CLIENT_ID=네이버_개발자_클라이언트ID
NAVER_CLIENT_SECRET=네이버_개발자_시크릿
NAVER_BLOG_ID=블로그아이디
BLOG_CATEGORY=뉴스헤드라인
TOPIC_COUNT=3
```

| 변수 | 설명 |
|------|------|
| `NAVER_CLIENT_ID` | [네이버 개발자 센터](https://developers.naver.com)에서 발급 |
| `NAVER_CLIENT_SECRET` | 네이버 검색 API 시크릿 |
| `NAVER_BLOG_ID` | 블로그 URL이 `blog.naver.com/abc123`이면 `abc123` |
| `BLOG_CATEGORY` | 포스트를 발행할 카테고리명 |
| `TOPIC_COUNT` | 생성할 블로그 포스트 개수 (기본값: 3) |

### 4. 네이버 로그인 쿠키 (최초 1회)

첫 실행 시 브라우저가 열리면 네이버에 직접 로그인합니다.  
로그인 후 쿠키가 `naver_cookies.json`에 저장되어 이후 자동 로그인됩니다.

## 실행

```bash
# uv 사용 시
uv run python main.py

# 일반 Python
python main.py
```

### 실행 흐름

1. 오래된 파일 정리 (3일 이전)
2. 기존 작성된 토픽 확인 (중복 방지)
3. Google News에서 오늘의 토픽 수집
4. 각 토픽별 뉴스 검색 및 이미지 추출
5. HTML 블로그 포스트 생성
6. `output/` 폴더에 파일 저장
7. 네이버 블로그에 자동 발행

### 출력 파일

```
output/
├── 2026-05-17_1_[속보]_토픽제목1.html
├── 2026-05-17_2_[속보]_토픽제목2.html
└── 2026-05-17_3_[속보]_토픽제목3.html
```

## Windows EXE 빌드

Windows 환경에서 실행:

```cmd
build_exe.bat
```

빌드 완료 후 `dist\auto_blog_headline.exe` 생성됩니다.

### EXE 실행 시 필요 파일

exe와 같은 폴더에 배치:
- `.env` - API 키 설정
- `naver_cookies.json` - 네이버 로그인 쿠키

### 사전 요구사항 (Windows)

```cmd
pip install playwright
playwright install chromium
```

## 프로젝트 구조

```
auto_blog_headline/
├── main.py              # 메인 실행 파일
├── blog_poster.py       # 네이버 블로그 포스팅 모듈
├── .env                 # 환경 변수 (API 키 등)
├── naver_cookies.json   # 네이버 로그인 쿠키
├── output/              # 생성된 HTML 파일
├── pyproject.toml       # 프로젝트 설정
├── build_exe.bat        # Windows EXE 빌드 스크립트
└── auto_blog_headline.spec  # PyInstaller 설정
```

## 의존성

- `beautifulsoup4` - HTML 파싱
- `lxml` - XML 파싱 (Google News RSS)
- `playwright` - 브라우저 자동화
- `python-dotenv` - 환경 변수 관리
- `requests` - HTTP 요청

## 주의사항

- 네이버 뉴스 검색 API는 일일 호출 제한이 있습니다.
- 자동 포스팅 중 브라우저 창을 닫지 마세요.
- 네이버 로그인 세션이 만료되면 다시 로그인이 필요합니다.
- 과도한 자동 포스팅은 네이버 정책 위반이 될 수 있습니다.
