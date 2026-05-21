"""네이버 블로그 자동 포스팅 모듈 (Playwright 사용)"""

import os
import sys
import json
import time
import requests
import tempfile
from playwright.sync_api import sync_playwright, TimeoutError as PlaywrightTimeout
from bs4 import BeautifulSoup
from dotenv import load_dotenv

# PyInstaller exe 지원
if getattr(sys, 'frozen', False):
    BASE_DIR = os.path.dirname(sys.executable)
else:
    BASE_DIR = os.path.dirname(os.path.abspath(__file__))

load_dotenv(os.path.join(BASE_DIR, '.env'))

COOKIES_FILE = os.path.join(BASE_DIR, "naver_cookies.json")
NAVER_BLOG_ID = os.getenv("NAVER_BLOG_ID")
BLOG_CATEGORY = os.getenv("BLOG_CATEGORY", "뉴스헤드라인")
TEMP_IMAGE_DIR = tempfile.gettempdir()


def download_image(url):
    """이미지 URL에서 파일 다운로드"""
    try:
        headers = {"User-Agent": "Mozilla/5.0"}
        response = requests.get(url, headers=headers, timeout=10)
        response.raise_for_status()
        
        # 파일 확장자 추출
        ext = ".jpg"
        if "png" in url.lower() or response.headers.get("content-type", "").endswith("png"):
            ext = ".png"
        elif "webp" in url.lower() or response.headers.get("content-type", "").endswith("webp"):
            ext = ".webp"
        elif "gif" in url.lower() or response.headers.get("content-type", "").endswith("gif"):
            ext = ".gif"
        
        # 임시 파일로 저장
        filepath = os.path.join(TEMP_IMAGE_DIR, f"blog_image_{int(time.time())}{ext}")
        with open(filepath, "wb") as f:
            f.write(response.content)
        
        return filepath
    except Exception as e:
        print(f"    이미지 다운로드 실패: {e}")
        return None


def save_cookies(context):
    """브라우저 쿠키 저장"""
    cookies = context.cookies()
    with open(COOKIES_FILE, "w", encoding="utf-8") as f:
        json.dump(cookies, f)


def load_cookies(context):
    """저장된 쿠키 불러오기"""
    if os.path.exists(COOKIES_FILE):
        with open(COOKIES_FILE, "r", encoding="utf-8") as f:
            cookies = json.load(f)
        context.add_cookies(cookies)
        return True
    return False


def check_login(page):
    """로그인 상태 확인"""
    page.goto("https://www.naver.com")
    time.sleep(3)

    # 로그인 버튼이 있으면 미로그인
    login_selectors = [
        "a.MyView-module__link_login___HpHMW",
        "a[href*='nidlogin.login']",
        "a[class*='link_login']",
        "a:has-text('로그인')",
    ]
    for selector in login_selectors:
        try:
            btn = page.query_selector(selector)
            if btn and btn.is_visible():
                return False
        except Exception:
            continue

    # 로그인 상태를 나타내는 요소가 있으면 로그인됨
    logged_in_selectors = [
        ".MyView-module__my_menu___aFmFS",
        "#gnb_my_nameMy",
        ".gnb_my_area",
        "a[href*='myinfo']",
        ".gnb_profile_wrap",
    ]
    for selector in logged_in_selectors:
        try:
            elem = page.query_selector(selector)
            if elem and elem.is_visible():
                return True
        except Exception:
            continue

    # 로그인 버튼도 없고 로그인 상태 표시도 없으면 True 반환 (진행)
    return True


def do_login(page, context):
    """로그인 수행 (필요시에만 호출됨)"""
    print("\n" + "=" * 50)
    print("네이버 로그인이 필요합니다.")
    print("브라우저에서 직접 로그인해 주세요.")
    print("로그인 후 네이버 메인 화면이 뜨면 Enter를 누르세요.")
    print("(2단계 인증, 기기 확인 등 모든 절차 완료 후 Enter)")
    print("=" * 50)

    page.goto("https://nid.naver.com/nidlogin.login")
    input("\n로그인 완료 후 Enter를 누르세요...")

    # 현재 URL이 로그인 관련 페이지면 추가 대기
    current_url = page.url
    if "nid.naver.com" in current_url or "login" in current_url:
        print("  추가 인증 페이지가 감지되었습니다. 모든 절차 완료 후 Enter를 누르세요.")
        input("  계속하려면 Enter를 누르세요...")

    page.goto("https://www.naver.com")
    time.sleep(4)

    save_cookies(context)
    print("로그인 정보가 저장되었습니다.\n")


def close_popups(page):
    """팝업/도움말 창 닫기"""
    
    # "작성 중인 글이 있습니다" 팝업 - 취소 버튼 클릭
    try:
        cancel_btn = page.query_selector("button.se-popup-button-cancel")
        if cancel_btn and cancel_btn.is_visible():
            cancel_btn.click()
            print("    '작성 중인 글' 팝업 닫음")
            time.sleep(1)
    except Exception:
        pass

    popup_selectors = [
        "button.se-help-panel-close-button",
        "button[class*='close']",
        "button[aria-label='닫기']",
        ".se-popup-close-button",
        ".layer_close",
        "a.btn_close",
    ]
    for selector in popup_selectors:
        try:
            close_btn = page.query_selector(selector)
            if close_btn and close_btn.is_visible():
                close_btn.click()
                time.sleep(0.5)
        except Exception:
            pass

    # ESC 키로도 닫기 시도
    page.keyboard.press("Escape")
    time.sleep(0.5)


def upload_image(page, image_url):
    """이미지 다운로드 후 네이버 블로그에 자동 업로드"""
    if not image_url:
        return False
    
    print("    이미지 업로드 중...")
    
    # 이미지 다운로드
    image_path = download_image(image_url)
    if not image_path:
        return False
    
    try:
        # 사진 버튼 클릭
        photo_btn = page.query_selector("button[data-name='image'], button.se-image-toolbar-button")
        if not photo_btn:
            print("    사진 버튼을 찾지 못함")
            print(f"    이미지 파일: {image_path}")
            input("    이미지 업로드 후 Enter를 누르세요...")
            return True
        
        # file_chooser 이벤트 대기하면서 버튼 클릭
        with page.expect_file_chooser(timeout=10000) as fc_info:
            photo_btn.click()
            time.sleep(1)
            
            # "내 PC" 버튼이 있으면 클릭
            pc_btn = page.query_selector("button:has-text('내 PC'), a:has-text('내 PC'), div:has-text('내 PC')")
            if pc_btn and pc_btn.is_visible():
                pc_btn.click()
        
        file_chooser = fc_info.value
        file_chooser.set_files(image_path)
        
        time.sleep(3)  # 업로드 완료 대기
        print("    이미지 업로드 완료")
        
        # 임시 파일 삭제
        try:
            os.remove(image_path)
        except Exception:
            pass
        
        return True
        
    except Exception as e:
        print(f"    이미지 자동 업로드 실패: {e}")
        print(f"    이미지 파일: {image_path}")
        input("    수동으로 이미지 업로드 후 Enter를 누르세요...")
        return True


def post_single(page, context, title, content, image_url=None):
    """단일 글 포스팅 (브라우저 세션 재사용)"""
    print(f"  포스팅: {title[:40]}...")

    page.goto(f"https://blog.naver.com/{NAVER_BLOG_ID}/postwrite")
    time.sleep(5)

    try:
        # 팝업/도움말 닫기
        close_popups(page)
        time.sleep(1)

        # iframe 체크 - 에디터가 iframe 안에 있을 수 있음
        editor_frame = None
        frames = page.frames
        for frame in frames:
            if "editor" in frame.url or "smarteditor" in frame.url:
                editor_frame = frame
                break
        
        # iframe이 있으면 그 안에서 작업, 없으면 메인 페이지에서 작업
        target = editor_frame if editor_frame else page

        # 이미지 업로드
        if image_url:
            upload_image(page, image_url)
            time.sleep(1)

        # 제목 입력
        print("    제목 입력 중...")
        
        # 여러 셀렉터 시도
        title_selectors = [
            ".se-section-documentTitle .se-text-paragraph",
            ".se-section-documentTitle span",
            ".se-title-text p",
            ".se-module-text.se-title-text p",
            "span.se-fs32",
            ".se-section-documentTitle",
        ]
        
        title_element = None
        for selector in title_selectors:
            try:
                elem = page.query_selector(selector)
                if elem and elem.is_visible():
                    title_element = elem
                    print(f"    제목 셀렉터 찾음: {selector}")
                    break
            except Exception:
                continue
        
        if title_element:
            title_element.click()
            time.sleep(0.5)
            # 전체 선택 후 삭제
            page.keyboard.press("Meta+a")
            time.sleep(0.2)
            page.keyboard.press("Backspace")
            time.sleep(0.3)
            # 제목 입력
            page.keyboard.type(title, delay=15)
            print("    제목 입력 완료")
        else:
            print("    제목 영역을 찾지 못함")
            # 페이지 클릭 후 Tab으로 시도
            page.click("body")
            time.sleep(0.3)
            page.keyboard.press("Tab")
            time.sleep(0.3)
            page.keyboard.type(title, delay=15)

        time.sleep(2)
        
        # 본문 영역으로 이동 - se-section-text 영역 클릭
        print("    본문 입력 중...")
        
        # 본문 영역 찾기 (제목이 아닌 본문 섹션)
        body_section = page.query_selector(".se-section-text p.se-text-paragraph")
        if not body_section:
            body_section = page.query_selector("div.se-section:not(.se-section-documentTitle) p.se-text-paragraph")
        
        if body_section:
            body_section.click()
            time.sleep(0.5)
            print("    본문 영역 클릭 완료")
        else:
            # 본문 클릭 실패 시 Tab으로 이동
            print("    본문 영역 못찾음, Tab으로 이동")
            page.keyboard.press("Tab")
            time.sleep(0.5)

        # HTML을 텍스트로 변환 (링크 URL 포함)
        soup = BeautifulSoup(content, "html.parser")
        
        # 이미지 태그는 건너뛰기 (네이버 에디터에서 직접 업로드 필요)
        for img in soup.find_all('img'):
            img.decompose()
        
        # 링크를 텍스트 + URL 형식으로 변환
        for a in soup.find_all('a'):
            href = a.get('href', '')
            link_text = a.get_text(strip=True)
            if href and link_text:
                a.replace_with(f"{link_text}\n{href}")
            elif href:
                a.replace_with(href)
        
        text_parts = []
        for element in soup.find_all(['p', 'h2', 'h3', 'blockquote']):
            text = element.get_text(strip=True)
            if text:
                text_parts.append(text)
        
        # 각 줄마다 입력 (URL이 있으면 대기)
        import re
        url_pattern = re.compile(r'https?://\S+')
        
        for part in text_parts:
            page.keyboard.type(part, delay=3)
            page.keyboard.press("Enter")
            page.keyboard.press("Enter")
            
            # URL이 포함되어 있으면 링크 미리보기 생성 대기
            if url_pattern.search(part):
                print("    링크 미리보기 생성 대기...")
                time.sleep(4)
            else:
                time.sleep(0.2)
        
        print("    본문 입력 완료")
        time.sleep(2)

        # 1단계: 상단 발행 버튼 클릭 (발행 설정 패널 열기)
        print("    발행 설정 패널 열기...")
        top_publish_selectors = [
            "button:has-text('발행')",
            "button[class*='publish']",
            "button[class*='Publish']",
            ".btn_publish",
            "button[data-testid*='publish']",
        ]
        
        panel_opened = False
        for selector in top_publish_selectors:
            try:
                btn = page.query_selector(selector)
                if btn and btn.is_visible():
                    btn.click()
                    panel_opened = True
                    print("    발행 설정 패널 열림")
                    time.sleep(2)
                    break
            except Exception:
                continue
        
        if not panel_opened:
            print("    발행 설정 패널을 열지 못했습니다. 수동으로 발행해주세요.")
            input("    발행 완료 후 Enter를 누르세요...")
            print(f"  발행 완료: {title[:40]}")
            save_cookies(context)
            return True

        # 2단계: 카테고리 선택
        print(f"    카테고리 '{BLOG_CATEGORY}' 선택 중...")
        try:
            category_btn = page.wait_for_selector("button.selectbox_button__jb1Dt", timeout=3000)
            if category_btn:
                category_btn.click()
                time.sleep(1)
                
                # 카테고리 목록에서 선택
                category_item = page.query_selector(f"text={BLOG_CATEGORY}")
                if category_item:
                    category_item.click()
                    print(f"    카테고리 '{BLOG_CATEGORY}' 선택 완료")
                    time.sleep(1)
                else:
                    page.keyboard.press("Escape")
                    print(f"    '{BLOG_CATEGORY}' 못 찾음, 기본값 사용")
        except Exception as e:
            print(f"    카테고리 선택 건너뜀: {e}")

        time.sleep(1)

        # 3단계: 최종 발행 버튼 클릭
        print("    최종 발행 버튼 클릭...")
        try:
            publish_btn = page.wait_for_selector("button.confirm_btn__WEaBq", timeout=3000)
            if publish_btn:
                publish_btn.click()
                print("    발행 처리 중...")
                time.sleep(5)  # 발행 완료 대기
                print(f"  발행 완료: {title[:40]}")
        except Exception as e:
            print(f"    발행 버튼 클릭 실패, 수동 발행 필요: {e}")
            input("    발행 완료 후 Enter를 누르세요...")
        
        # 발행 후 페이지 안정화 대기
        time.sleep(3)
        save_cookies(context)
        return True

    except PlaywrightTimeout:
        print(f"  실패 (타임아웃): {title[:40]}")
        return False
    except Exception as e:
        print(f"  실패: {title[:40]} - {e}")
        return False


def post_all(posts, delay_seconds=30):
    """모든 글을 한 브라우저 세션에서 포스팅"""
    if not NAVER_BLOG_ID or NAVER_BLOG_ID == "여기에_블로그아이디_입력":
        print("\n[오류] .env 파일에 NAVER_BLOG_ID를 설정해 주세요.")
        print("블로그 아이디 확인: 내 블로그 URL이 blog.naver.com/abc123 이면 abc123 입니다.")
        return

    print(f"\n=== 네이버 블로그 자동 포스팅 ({len(posts)}개) ===\n")

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=False)
        context = browser.new_context()
        page = context.new_page()

        # 쿠키 로드
        load_cookies(context)

        # 로그인 확인 (필요시 로그인)
        if not check_login(page):
            do_login(page, context)

        # 로그인 재확인 (최대 2회 재시도)
        for attempt in range(2):
            if check_login(page):
                break
            print(f"  로그인 확인 재시도 {attempt + 1}/2...")
            if attempt == 0:
                do_login(page, context)
            else:
                print("로그인에 실패했습니다. 다시 시도해 주세요.")
                browser.close()
                return

        print("로그인 확인 완료. 포스팅을 시작합니다.\n")

        success_count = 0
        for i, post in enumerate(posts, start=1):
            print(f"[{i}/{len(posts)}]", end="")
            image_url = post.get("image_url")
            if post_single(page, context, post["title"], post["content"], image_url):
                success_count += 1

            if i < len(posts):
                print(f"  {delay_seconds}초 대기...")
                time.sleep(delay_seconds)

        browser.close()

    print(f"\n=== 포스팅 완료: {success_count}/{len(posts)}개 성공 ===")


if __name__ == "__main__":
    print("이 모듈은 main.py에서 호출됩니다.")
    print("실행: uv run python main.py")
