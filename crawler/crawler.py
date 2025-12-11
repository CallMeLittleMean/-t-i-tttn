# crawler/crawler.py
import csv
import os
import time
import requests
import numpy as np
from urllib.parse import urljoin, urlparse
from bs4 import BeautifulSoup
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity
from concurrent.futures import ThreadPoolExecutor
import threading
from requests.adapters import HTTPAdapter

from crawler.config import MEDICAL_KEYWORDS, MAX_DEPTH, MAX_PAGES, SIMILARITY_THRESHOLD
from crawler.utils import detect_encoding, is_same_domain, is_medical_link, sanitize_filename, hash_content
from crawler.extractor import clean_and_extract
from crawler.storage import save_all

visited = set()
content_hashes = set()
content_texts = []
# locks for thread-safety
_visited_lock = threading.Lock()
_csv_lock = threading.Lock()
_content_lock = threading.Lock()

def is_near_duplicate(new_text, existing_texts, threshold=SIMILARITY_THRESHOLD):
    if not existing_texts:
        return False
    vectorizer = TfidfVectorizer(stop_words=None)
    tfidf_matrix = vectorizer.fit_transform(existing_texts + [new_text])
    sim_scores = cosine_similarity(tfidf_matrix[-1], tfidf_matrix[:-1])[0]
    return float(np.max(sim_scores)) >= threshold

def crawl_page(url, base_domain, csv_writer, save_folder, batch_id=None, depth=0, article_link_selector=None, content_selector=None, source_id=None, executor=None, session=None, politeness_delay=0.5):
    from datetime import datetime
    global visited, content_hashes, content_texts
    if depth > MAX_DEPTH:
        return
    with _visited_lock:
        if len(visited) >= MAX_PAGES or url in visited:
            return
        visited.add(url)
    crawl_time = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    print(f"[{len(visited)}] Crawling (Depth={depth}) ➜ {url} | Thời gian: {crawl_time}")

    try:
        # prefer using a session if provided for connection reuse
        if session is None:
            response = requests.get(url, timeout=10)
        else:
            response = session.get(url, timeout=10)
        response.raise_for_status()
    except requests.RequestException as e:
        # Log failure into CSV and DB (if available)
        status_code = None
        try:
            status_code = e.response.status_code
        except Exception:
            status_code = None
        print(f"⚠️ Không thể tải: {url} | lỗi: {e}")
        try:
            # write to csv and update DB with failure
            with _csv_lock:
                csv_writer.writerow({
                    'URL': url,
                    'FileName': None,
                    'Depth': depth,
                    'Status': 'CRAWL_FAILED',
                    'ContentHash': ''
                })
        except Exception:
            pass
        try:
            from db import update_article_result
            update_article_result(batch_id=batch_id, url=url, status='CRAWL_FAILED', http_status=status_code, error_message=str(e))
        except Exception:
            pass
        return

    encoding = detect_encoding(response.content)
    response.encoding = encoding
    html = response.text

    # Create soup early so content_selector can be applied safely
    soup = BeautifulSoup(html, "html.parser")
    # If a content_selector is provided, try to extract only that fragment and pass it to clean_and_extract
    if content_selector:
        try:
            content_node = soup.select_one(content_selector)
            if content_node:
                fragment_html = str(content_node)
            else:
                fragment_html = html
        except Exception:
            fragment_html = html
        clean_html, clean_text, main_text, title = clean_and_extract(fragment_html)
    else:
        clean_html, clean_text, main_text, title = clean_and_extract(html)
    content_hash = hash_content(main_text)
    filename = sanitize_filename(title or urlparse(url).path or "index")

    # Kiểm tra trùng
    if content_hash in content_hashes:
        save_all(html, clean_html, clean_text, base_domain, filename, url, depth, csv_writer, "duplicate_hash", batch_id=batch_id)
        print(f"⏭️ Đã crawl (trùng): {url} | Thời gian: {crawl_time}")
        return
    elif is_near_duplicate(main_text, content_texts):
        save_all(html, clean_html, clean_text, base_domain, filename, url, depth, csv_writer, "duplicate_sim", batch_id=batch_id)
        print(f"⏭️ Đã crawl (gần trùng): {url} | Thời gian: {crawl_time}")
        return
    else:
        with _content_lock:
            content_hashes.add(content_hash)
            content_texts.append(main_text)
        save_all(html, clean_html, clean_text, base_domain, filename, url, depth, csv_writer, "saved", batch_id=batch_id)
        print(f"✅ Đã crawl và lưu: {url} | Thời gian: {crawl_time}")

    # Use article_link_selector from sources table if provided; otherwise fallback to all <a>
    if article_link_selector:
        try:
            anchors = soup.select(article_link_selector)
        except Exception:
            anchors = soup.find_all("a", href=True)
    else:
        anchors = soup.find_all("a", href=True)

    for a in anchors:
        # anchors from select() might be elements without direct ['href'] (e.g., containers), handle both cases
        href = None
        if hasattr(a, 'get'):
            href = a.get('href')
        elif isinstance(a, str):
            href = a
        if not href:
            continue
        full_url = urljoin(url, href)
        parsed = urlparse(full_url)
        if parsed.scheme not in ["http", "https"]:
            continue
        if not is_same_domain(full_url, base_domain):
            continue
        if is_medical_link(full_url, MEDICAL_KEYWORDS):
            try:
                # register discovered url in master_articles and create pending article row
                from db import insert_master_article, insert_article_pending
                insert_master_article(full_url, base_domain, source_id=source_id)
                insert_article_pending(batch_id=batch_id, url=full_url, domain=base_domain, depth=int(depth) + 1)
            except Exception:
                pass
            # propagate selectors and source_id down the crawl
            if executor is not None:
                # schedule crawl task in executor
                executor.submit(crawl_page, full_url, base_domain, csv_writer, save_folder, batch_id, int(depth) + 1, article_link_selector, content_selector, source_id, executor, session, politeness_delay)
            else:
                crawl_page(full_url, base_domain, csv_writer, save_folder, batch_id=batch_id, depth=int(depth) + 1, article_link_selector=article_link_selector, content_selector=content_selector, source_id=source_id)

    # politeness delay (per-request)
    try:
        time.sleep(float(politeness_delay))
    except Exception:
        pass
def run_crawler(base_url, crawl_date=None):
    """Điểm khởi chạy toàn bộ quá trình crawl
    
    Args:
        base_url: URL gốc để bắt đầu crawl
        crawl_date: Ngày crawl (str format YYYY-MM-DD), nếu None sẽ dùng ngày hiện tại
    """
    from urllib.parse import urlparse
    from datetime import datetime
    
    if not base_url.startswith("http"):
        base_url = "https://" + base_url

    if crawl_date is None:
        crawl_date = datetime.now().strftime("%Y-%m-%d")
        
    base_domain = urlparse(base_url).netloc
    print(f"🚀 Bắt đầu crawl từ: {base_url}")
    print(f"📅 Ngày crawl: {crawl_date}\n")

    # Tạo thư mục theo ngày
    save_folder = os.path.join("data/raw_html", crawl_date)
    os.makedirs(save_folder, exist_ok=True)
    
    # File index.csv sẽ chứa thông tin về các lần crawl
    index_folder = "data/raw_html"
    os.makedirs(index_folder, exist_ok=True)
    csv_path = os.path.join(index_folder, f"{base_domain}_index.csv")

    # Đọc index cũ nếu có
    existing_urls = set()
    if os.path.exists(csv_path):
        with open(csv_path, "r", encoding="utf-8") as f:
            reader = csv.DictReader(f)
            for row in reader:
                url = row.get('URL') or row.get('Url') or row.get('url') or row.get('Link') or row.get('link') or row.get('ArticleURL') or row.get('article_url')
                if not url:
                    try:
                        print(f"[run_crawler] Warning: index row missing URL field; available columns: {list(row.keys())}")
                    except Exception:
                        pass
                    continue
                existing_urls.add(url)
                
    # Mở file index ở chế độ append
    file_exists = os.path.exists(csv_path)
    # create DB batch record
    try:
        from db import create_crawl_batch, insert_master_article, insert_article_pending, get_active_sources
        batch_id = create_crawl_batch(base_domain, {'base_url': base_url})
        # load sources for this domain (if any)
        sources = [s for s in get_active_sources() if s.get('domain') == base_domain]
        chosen_source = sources[0] if len(sources) > 0 else None
        article_link_selector = chosen_source.get('article_link_selector') if chosen_source else None
        content_selector = chosen_source.get('content_selector') if chosen_source else None
        source_id = chosen_source.get('id') if chosen_source else None
    except Exception:
        batch_id = None
        article_link_selector = None
        content_selector = None
        source_id = None

    # prepare a session with connection pooling for better throughput
    session = requests.Session()
    adapter = HTTPAdapter(pool_connections=20, pool_maxsize=20, max_retries=2)
    session.mount('http://', adapter)
    session.mount('https://', adapter)

    with open(csv_path, "a", encoding="utf-8", newline="") as csv_file:
        csv_writer = csv.DictWriter(csv_file, 
            fieldnames=["CrawlDate", "URL", "FileName", "Depth", "Status", "ContentHash"])
        
        # Chỉ ghi header nếu là file mới
        if not file_exists:
            csv_writer.writeheader()
            
        # Bọc csv_writer để thêm ngày crawl and make thread-safe
        class CrawlWriter:
            def writerow(self, row_dict):
                row_dict["CrawlDate"] = crawl_date
                with _csv_lock:
                    csv_writer.writerow(row_dict)
                
        # register base url into master/articles pending
        try:
            if batch_id is not None:
                # register base url with source_id if available
                insert_master_article(base_url, base_domain, source_id=source_id)
                insert_article_pending(batch_id=batch_id, url=base_url, domain=base_domain, depth=0)
        except Exception:
            pass

        # Use a ThreadPoolExecutor to fetch discovered links concurrently. This only changes crawling concurrency
        concurrency = 8
        with ThreadPoolExecutor(max_workers=concurrency) as executor:
            crawl_page(base_url, base_domain, CrawlWriter(), save_folder, batch_id=batch_id, article_link_selector=article_link_selector, content_selector=content_selector, source_id=source_id, executor=executor, session=session, politeness_delay=0.5)
            # wait for all scheduled tasks to complete when exiting context

    print("\n✅ Crawl hoàn tất!")
    
    # Hiển thị thống kê
    # Read index with explicit UTF-8 encoding to avoid UnicodeDecodeError on Windows
    with open(csv_path, 'r', encoding='utf-8', newline='') as _f:
        new_urls = set()
        for row in csv.DictReader(_f):
            url = row.get('URL') or row.get('Url') or row.get('url') or row.get('Link') or row.get('link') or row.get('ArticleURL') or row.get('article_url')
            if url:
                new_urls.add(url)
        new_urls = new_urls - existing_urls
    if len(new_urls) > 0:
        print(f"\n🆕 Phát hiện {len(new_urls)} URL mới:")
        for url in sorted(new_urls):
            print(f"  - {url}")