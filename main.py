import os
import re
import sys
from datetime import datetime, timedelta

import requests
from bs4 import BeautifulSoup
from dotenv import load_dotenv

# PyInstaller exe 지원: 실행 파일 위치 기준 경로 설정
if getattr(sys, 'frozen', False):
    BASE_DIR = os.path.dirname(sys.executable)
else:
    BASE_DIR = os.path.dirname(os.path.abspath(__file__))

load_dotenv(os.path.join(BASE_DIR, '.env'))

NAVER_CLIENT_ID = os.getenv("NAVER_CLIENT_ID")
NAVER_CLIENT_SECRET = os.getenv("NAVER_CLIENT_SECRET")
TOPIC_COUNT = int(os.getenv("TOPIC_COUNT", 3))

OUTPUT_DIR = os.path.join(BASE_DIR, "output")


def get_today_topics(count=None):
    if count is None:
        count = TOPIC_COUNT
    """Google News RSS에서 오늘의 주요 토픽 가져오기"""
    url = "https://news.google.com/rss?hl=ko&gl=KR&ceid=KR:ko"
    headers = {"User-Agent": "Mozilla/5.0"}

    response = requests.get(url, headers=headers)
    response.raise_for_status()

    soup = BeautifulSoup(response.text, "lxml-xml")
    items = soup.select("item")[:count]

    topics = []
    for item in items:
        title = item.select_one("title").get_text()
        topic = title.rsplit(" - ", 1)[0]
        topics.append(topic)

    return topics


def search_news(query, display=3):
    """네이버 뉴스 검색 API로 뉴스 가져오기"""
    url = "https://openapi.naver.com/v1/search/news.json"

    headers = {
        "X-Naver-Client-Id": NAVER_CLIENT_ID,
        "X-Naver-Client-Secret": NAVER_CLIENT_SECRET,
    }

    params = {
        "query": query,
        "display": display,
        "start": 1,
        "sort": "date",
    }

    response = requests.get(url, headers=headers, params=params)
    response.raise_for_status()

    return response.json()["items"]


def search_image(query):
    """뉴스 기사 본문에서 이미지 추출"""
    # 전체 토픽으로 뉴스 검색
    url = "https://openapi.naver.com/v1/search/news.json"

    headers = {
        "X-Naver-Client-Id": NAVER_CLIENT_ID,
        "X-Naver-Client-Secret": NAVER_CLIENT_SECRET,
    }

    params = {
        "query": query,  # 전체 토픽 사용
        "display": 5,
        "start": 1,
        "sort": "date",
    }

    try:
        response = requests.get(url, headers=headers, params=params)
        response.raise_for_status()
        items = response.json().get("items", [])
        
        for item in items:
            try:
                news_url = item.get("originallink") or item.get("link")
                img_url = extract_news_image(news_url)
                if img_url:
                    return img_url
            except Exception:
                continue
    except Exception:
        pass

    return None


def extract_news_image(url):
    """뉴스 기사 본문에서 이미지 URL 추출"""
    try:
        headers = {
            "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36"
        }
        response = requests.get(url, headers=headers, timeout=10)
        response.raise_for_status()
        soup = BeautifulSoup(response.text, "html.parser")
        
        # 1. OG 이미지 (가장 정확)
        og_image = soup.find("meta", property="og:image")
        if og_image and og_image.get("content"):
            img_url = og_image["content"]
            if is_valid_news_image(img_url):
                return img_url
        
        # 2. Twitter 이미지
        twitter_image = soup.find("meta", attrs={"name": "twitter:image"})
        if twitter_image and twitter_image.get("content"):
            img_url = twitter_image["content"]
            if is_valid_news_image(img_url):
                return img_url
        
        # 3. 기사 본문 내 이미지 (언론사별 셀렉터)
        article_selectors = [
            "article img",
            ".article_body img",
            ".news_body img",
            "#articleBodyContents img",
            ".article-body img",
            "#newsct_article img",
            ".view_con img",
            "#articeBody img",
        ]
        
        for selector in article_selectors:
            images = soup.select(selector)
            for img in images:
                src = img.get("src") or img.get("data-src")
                if src and is_valid_news_image(src):
                    # 상대 경로 처리
                    if src.startswith("//"):
                        src = "https:" + src
                    elif src.startswith("/"):
                        from urllib.parse import urlparse
                        parsed = urlparse(url)
                        src = f"{parsed.scheme}://{parsed.netloc}{src}"
                    return src
        
    except Exception:
        pass
    
    return None


def is_valid_news_image(url):
    """유효한 뉴스 이미지인지 확인"""
    if not url:
        return False
    
    # 너무 작은 이미지, 아이콘, 로고 등 제외
    exclude_patterns = [
        "logo", "icon", "btn", "button", "banner",
        "ad_", "ads_", "advertisement",
        "1x1", "pixel", "blank", "spacer",
        "facebook", "twitter", "sns", "share",
    ]
    
    url_lower = url.lower()
    for pattern in exclude_patterns:
        if pattern in url_lower:
            return False
    
    # 이미지 확장자 확인
    valid_extensions = [".jpg", ".jpeg", ".png", ".webp", ".gif"]
    has_valid_ext = any(ext in url_lower for ext in valid_extensions)
    
    # 이미지 서비스 URL도 허용
    image_services = ["imgnews", "image", "img", "photo", "phinf", "dimg"]
    is_image_service = any(svc in url_lower for svc in image_services)
    
    return has_valid_ext or is_image_service


def clean_html(text):
    """HTML 태그 제거"""
    return BeautifulSoup(text, "html.parser").get_text()


def extract_keywords(topic):
    """토픽에서 핵심 키워드 추출 (더 많은 검색 결과를 위해)"""
    # 따옴표 안 내용, 주요 인물명/지명 등 핵심 단어 추출
    keywords = re.findall(r'[가-힣A-Za-z]+', topic)
    # 2글자 이상 단어만 필터링
    keywords = [k for k in keywords if len(k) >= 2]
    # 앞에서 3개 키워드만 사용
    return " ".join(keywords[:3])


def collect_news_for_topic(topic):
    """단일 토픽의 뉴스 데이터 수집 (5개 기사 + 이미지 1장)"""
    # 원본 토픽으로 먼저 검색
    items = search_news(topic, display=5)

    # 결과가 부족하면 키워드로 재검색
    if len(items) < 3:
        keywords = extract_keywords(topic)
        items = search_news(keywords, display=5)

    articles = []
    for item in items:
        articles.append({
            "title": clean_html(item["title"]),
            "link": item["originallink"],
            "description": clean_html(item["description"]),
            "pubDate": item.get("pubDate", ""),
        })

    # 관련 이미지 검색
    image_url = search_image(topic)

    return {"topic": topic, "articles": articles, "image_url": image_url}


def extract_text_length(html_content):
    """HTML에서 순수 텍스트 글자 수 계산"""
    text = BeautifulSoup(html_content, "html.parser").get_text()
    text = re.sub(r"\s+", "", text)
    return len(text)


def generate_naver_blog_post(topic_data):
    """네이버 블로그용 HTML 포스트 생성 (1토픽 = 1포스트, 약 1000자)"""
    today = datetime.now().strftime("%Y년 %m월 %d일")
    today_weekday = ["월", "화", "수", "목", "금", "토", "일"][datetime.now().weekday()]
    topic = topic_data["topic"]
    articles = topic_data["articles"]
    image_url = topic_data.get("image_url")

    lines = []

    # 상단 이미지
    if image_url:
        lines.append(f'<p><img src="{image_url}" alt="{topic}" style="max-width:100%;"></p>')
        lines.append("<p>&nbsp;</p>")

    # 서론 (풍부하게)
    # lines.append(f"<p>안녕하세요, {today} {today_weekday}요일입니다.</p>")
    lines.append("<p>오늘도 주요 뉴스 소식을 전해드리러 왔습니다.</p>")
    lines.append("<p>&nbsp;</p>")
    lines.append(f"<p>오늘의 핫이슈는 바로 <strong>'{topic}'</strong>입니다.</p>")
    lines.append("<p>이 주제가 왜 화제가 되고 있는지, 다양한 언론사의 보도를 통해 자세히 살펴보겠습니다.</p>")
    lines.append("<p>&nbsp;</p>")

    # 토픽 제목
    lines.append(f"<h2>{topic}</h2>")
    lines.append("<p>&nbsp;</p>")

    if not articles:
        lines.append("<p>관련 뉴스를 찾지 못했습니다.</p>")
    else:
        # 첫 번째 기사 (메인)
        main_article = articles[0]
        lines.append("<h3>핵심 보도 내용</h3>")
        lines.append("<p>&nbsp;</p>")
        lines.append(f"<p><strong>{main_article['title']}</strong></p>")
        lines.append("<p>&nbsp;</p>")
        lines.append(f"<p>{main_article['description']}</p>")
        lines.append("<p>&nbsp;</p>")
        lines.append("<p>위 내용이 오늘 이 이슈의 핵심입니다.</p>")
        lines.append(f'<p><a href="{main_article["link"]}" target="_blank">[기사 원문에서 더 자세히 보기]</a></p>')
        lines.append("<p>&nbsp;</p>")
        lines.append("<hr>")
        lines.append("<p>&nbsp;</p>")

        # 나머지 기사들 (관련 보도)
        if len(articles) > 1:
            lines.append("<h3>각 언론사별 관련 보도</h3>")
            lines.append("<p>&nbsp;</p>")
            lines.append("<p>이 주제에 대해 여러 언론사에서 다양한 시각으로 보도하고 있습니다.</p>")
            lines.append("<p>각 기사의 주요 내용을 정리해 보았습니다.</p>")
            lines.append("<p>&nbsp;</p>")

            for i, article in enumerate(articles[1:], start=2):
                lines.append(f"<p><strong>{i}. {article['title']}</strong></p>")
                lines.append(f"<p>{article['description']}</p>")
                lines.append(f'<p><a href="{article["link"]}" target="_blank">[원문 보기]</a></p>')
                lines.append("<p>&nbsp;</p>")

    lines.append("<hr>")
    lines.append("<p>&nbsp;</p>")

    # 마무리 (풍부하게)
    lines.append("<h3>정리하며</h3>")
    lines.append("<p>&nbsp;</p>")
    lines.append(f"<p>지금까지 오늘의 핫이슈 '{topic}'에 관한 주요 뉴스를 정리해 보았습니다.</p>")
    lines.append("<p>&nbsp;</p>")
    lines.append("<p>해당 이슈는 현재 진행 중인 사안으로, 앞으로 어떻게 전개될지 계속 관심을 가지고 지켜볼 필요가 있습니다.</p>")
    lines.append("<p>추가적인 소식이 들어오면 다시 정리해서 전해드리겠습니다.</p>")
    lines.append("<p>&nbsp;</p>")
    lines.append("<p>더 자세한 내용이 궁금하시다면 위의 기사 원문 링크를 통해 직접 확인해 보시기 바랍니다.</p>")
    lines.append("<p>&nbsp;</p>")
    # lines.append("<p>오늘 하루도 좋은 하루 보내시고, 내일 또 유익한 뉴스로 찾아뵙겠습니다.</p>")
    # lines.append("<p>이 글이 도움이 되셨다면 공감과 댓글 부탁드립니다.</p>")
    # lines.append("<p>감사합니다.</p>")
    # lines.append("<p>&nbsp;</p>")
    # lines.append(f"<p><em>{today} 작성</em></p>")
    # lines.append("<p>&nbsp;</p>")
    
    # 해시태그 생성 및 추가
    hashtags = generate_hashtags(topic, articles)
    lines.append(f"<p>{hashtags}</p>")

    content = "\n".join(lines)
    char_count = extract_text_length(content)

    # 글자 수가 부족하면 보충 문장 추가
    if char_count < 900:
        supplement = generate_supplement_content(topic, 900 - char_count)
        # 마무리 섹션 앞에 보충 내용 삽입
        content = content.replace(
            "<h3>정리하며</h3>",
            supplement + "<h3>정리하며</h3>"
        )
        char_count = extract_text_length(content)

    # 검색 노출용 제목 생성
    today_short = datetime.now().strftime("%m/%d")
    seo_title = f"[속보] {topic} ({today_short} 최신)"
    
    return {
        "title": seo_title,
        "content": content,
        "char_count": char_count,
        "image_url": image_url,
    }


def generate_hashtags(topic, articles):
    """토픽과 기사 내용을 기반으로 해시태그 10개 생성"""
    hashtags = set()
    
    # 1. 토픽에서 키워드 추출 (2글자 이상 한글/영문)
    topic_words = re.findall(r'[가-힣A-Za-z]{2,}', topic)
    for word in topic_words:
        if len(word) >= 2:
            hashtags.add(word)
    
    # 2. 기사 제목에서 키워드 추출
    for article in articles[:3]:
        title_words = re.findall(r'[가-힣A-Za-z]{2,}', article.get('title', ''))
        for word in title_words:
            if len(word) >= 2 and len(word) <= 10:
                hashtags.add(word)
    
    # 3. 불용어 제거
    stopwords = {
        '오늘', '내일', '어제', '이번', '지난', '다음', '위해', '통해', '대한',
        '있는', '없는', '하는', '되는', '있다', '없다', '한다', '된다', '이다',
        '그리고', '하지만', '그러나', '따라서', '그래서', '때문', '위한',
        '에서', '으로', '에게', '까지', '부터', '처럼', '만큼',
    }
    hashtags = {tag for tag in hashtags if tag not in stopwords}
    
    # 4. 일반 뉴스 관련 태그 추가
    common_tags = [
        '뉴스', '오늘뉴스', '뉴스헤드라인', '시사', '이슈', '핫이슈',
        '속보', '뉴스속보', '실시간뉴스', '오늘의뉴스', '데일리뉴스',
        '뉴스정리', '뉴스요약', '시사이슈', '사회이슈'
    ]
    
    # 해시태그 리스트 생성 (최대 30개)
    tag_list = list(hashtags)[:20]  # 키워드에서 20개
    for tag in common_tags:
        if len(tag_list) < 30 and tag not in tag_list:
            tag_list.append(tag)
    
    # 해시태그 형식으로 변환
    return " ".join([f"#{tag}" for tag in tag_list[:30]])


def generate_supplement_content(topic, target_chars):
    """글자 수가 부족할 때 보충 콘텐츠 생성"""
    lines = []

    lines.append("<h3>이 이슈가 중요한 이유</h3>")
    lines.append("<p>&nbsp;</p>")
    lines.append(f"<p>'{topic}'은(는) 현재 많은 관심을 받고 있는 주제입니다.</p>")
    lines.append("<p>이 이슈가 주목받는 이유는 우리 사회와 일상에 직간접적인 영향을 미칠 수 있기 때문입니다.</p>")
    lines.append("<p>&nbsp;</p>")
    lines.append("<p>앞으로의 전개 방향에 따라 관련 분야에 변화가 생길 수 있으므로, 지속적인 관심이 필요합니다.</p>")
    lines.append("<p>특히 이번 사안은 여러 이해관계가 얽혀 있어, 다양한 시각에서 바라볼 필요가 있습니다.</p>")
    lines.append("<p>&nbsp;</p>")

    if target_chars > 150:
        lines.append("<p>관련 전문가들은 이 이슈의 향후 전개에 대해 다양한 의견을 제시하고 있습니다.</p>")
        lines.append("<p>어떤 방향으로 결론이 나든, 그 결과가 미칠 파급력에 대해 관심을 가질 필요가 있습니다.</p>")
        lines.append("<p>&nbsp;</p>")

    if target_chars > 250:
        lines.append("<p>이 주제에 대해 더 알고 싶으시다면, 위의 기사 원문들을 꼼꼼히 읽어보시는 것을 추천드립니다.</p>")
        lines.append("<p>각 언론사마다 조금씩 다른 관점에서 보도하고 있어, 여러 기사를 비교해 보시면 균형 잡힌 시각을 가질 수 있습니다.</p>")
        lines.append("<p>&nbsp;</p>")

    lines.append("<hr>")
    lines.append("<p>&nbsp;</p>")

    return "\n".join(lines)


def sanitize_filename(text):
    """파일명에 사용할 수 없는 문자 제거"""
    text = re.sub(r'[\\/*?:"<>|]', "", text)
    text = text.replace(" ", "_")
    return text[:50]


def cleanup_old_files(days=3):
    """output 폴더에서 지정된 일수 이전 파일 삭제"""
    if not os.path.exists(OUTPUT_DIR):
        return 0
    
    deleted_count = 0
    cutoff_date = datetime.now() - timedelta(days=days)
    
    for filename in os.listdir(OUTPUT_DIR):
        if filename.endswith(".html"):
            filepath = os.path.join(OUTPUT_DIR, filename)
            try:
                # 파일명에서 날짜 추출 (2026-05-17_1_xxx.html 형식)
                date_str = filename.split("_")[0]
                file_date = datetime.strptime(date_str, "%Y-%m-%d")
                
                if file_date < cutoff_date:
                    os.remove(filepath)
                    print(f"  삭제: {filename}")
                    deleted_count += 1
            except (ValueError, IndexError):
                pass
    
    return deleted_count


def get_existing_topics():
    """output 폴더에서 이미 작성된 토픽 목록 가져오기"""
    existing_topics = set()
    
    if not os.path.exists(OUTPUT_DIR):
        return existing_topics
    
    for filename in os.listdir(OUTPUT_DIR):
        if filename.endswith(".html"):
            # 파일 내용에서 제목 추출
            filepath = os.path.join(OUTPUT_DIR, filename)
            try:
                with open(filepath, "r", encoding="utf-8") as f:
                    first_line = f.readline()
                    # <!-- 제목: xxx --> 형식에서 제목 추출
                    if "<!-- 제목:" in first_line:
                        title = first_line.replace("<!-- 제목:", "").replace("-->", "").strip()
                        existing_topics.add(title)
            except Exception:
                pass
    
    return existing_topics


def is_duplicate_topic(topic, existing_topics):
    """토픽이 이미 존재하는지 확인 (부분 일치 포함)"""
    # 정확히 일치
    if topic in existing_topics:
        return True
    
    # 핵심 키워드 비교 (80% 이상 일치하면 중복으로 판단)
    topic_words = set(re.findall(r'[가-힣A-Za-z]{2,}', topic))
    
    for existing in existing_topics:
        existing_words = set(re.findall(r'[가-힣A-Za-z]{2,}', existing))
        if topic_words and existing_words:
            # 교집합 비율 계산
            intersection = topic_words & existing_words
            similarity = len(intersection) / max(len(topic_words), len(existing_words))
            if similarity >= 0.7:  # 70% 이상 일치하면 중복
                return True
    
    return False


def save_blog_posts(posts):
    """블로그 포스트들을 파일로 저장"""
    os.makedirs(OUTPUT_DIR, exist_ok=True)

    today = datetime.now().strftime("%Y-%m-%d")
    saved_files = []

    for i, post in enumerate(posts, start=1):
        filename = f"{today}_{i}_{sanitize_filename(post['title'])}.html"
        filepath = os.path.join(OUTPUT_DIR, filename)

        with open(filepath, "w", encoding="utf-8") as f:
            f.write(f"<!-- 제목: {post['title']} -->\n")
            f.write(f"<!-- 글자수: {post['char_count']}자 -->\n\n")
            f.write(post["content"])

        saved_files.append({"path": filepath, "char_count": post["char_count"]})

    return saved_files


def main():
    print("=== 오래된 파일 정리 중... ===\n")
    deleted = cleanup_old_files(days=3)
    if deleted:
        print(f"  {deleted}개 파일 삭제됨\n")
    else:
        print("  삭제할 파일 없음\n")
    
    print("=== 기존 토픽 확인 중... ===\n")
    existing_topics = get_existing_topics()
    print(f"기존 작성된 토픽: {len(existing_topics)}개\n")

    print("=== 오늘의 토픽 가져오는 중... ===\n")
    # 중복 제외를 위해 더 많이 가져옴
    all_topics = get_today_topics(count=TOPIC_COUNT * 3)
    
    # 중복 토픽 제외
    new_topics = []
    for topic in all_topics:
        if is_duplicate_topic(topic, existing_topics):
            print(f"  [중복] {topic[:40]}...")
        else:
            new_topics.append(topic)
            print(f"  [신규] {topic[:40]}...")
        
        if len(new_topics) >= TOPIC_COUNT:
            break
    
    print()
    
    if not new_topics:
        print("새로운 토픽이 없습니다.")
        return
    
    print(f"=== 신규 토픽 {len(new_topics)}개 블로그 포스트 생성 중... ===\n")
    posts = []

    for topic in new_topics:
        print(f"  - {topic[:40]}...")
        topic_data = collect_news_for_topic(topic)
        post = generate_naver_blog_post(topic_data)
        posts.append(post)

    print()

    saved_files = save_blog_posts(posts)

    print("=== 저장된 블로그 포스트 ===\n")
    for file_info in saved_files:
        print(f"  {file_info['path']} ({file_info['char_count']}자)")

    print(f"\n총 {len(saved_files)}개의 블로그 포스트가 생성되었습니다.")

    # 자동 포스팅
    from blog_poster import post_all
    post_all(posts, delay_seconds=30)


if __name__ == "__main__":
    main()
