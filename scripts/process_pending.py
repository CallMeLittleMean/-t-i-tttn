import os
import sys

# Ensure the project root is on sys.path so imports like `db` work when this
# script is executed directly (python scripts/process_pending.py)
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)
import csv
from datetime import datetime
from db import get_conn, update_article_result, get_active_sources
from crawler.crawler import crawl_page


def fetch_pending(limit=10, domain=None):
    conn = get_conn()
    cur = conn.cursor()
    # New schema stores `article_url` and does not have `domain` column.
    cur.execute("SELECT id, article_url, batch_id, crawled_at FROM articles WHERE status='PENDING' ORDER BY crawled_at ASC NULLS FIRST LIMIT %s", (limit,))
    rows = cur.fetchall()
    # If domain filtering requested, perform in-Python filtering by parsing article_url
    if domain:
        from urllib.parse import urlparse
        filtered = []
        for r in rows:
            aid, article_url, batch_id, crawled_at = r
            try:
                dom = urlparse(article_url).netloc
            except Exception:
                dom = None
            if dom == domain:
                filtered.append((aid, article_url, dom, batch_id))
        rows = filtered
    else:
        # normalize return shape to (id, url, domain, batch_id)
        normalized = []
        from urllib.parse import urlparse
        for r in rows:
            aid, article_url, batch_id, crawled_at = r
            try:
                dom = urlparse(article_url).netloc
            except Exception:
                dom = None
            normalized.append((aid, article_url, dom, batch_id))
        rows = normalized
    cur.close()
    conn.close()
    return rows


class CrawlWriter:
    def __init__(self, domain, crawl_date=None):
        self.domain = domain
        self.crawl_date = crawl_date or datetime.now().strftime('%Y-%m-%d')
        index_folder = 'data/raw_html'
        os.makedirs(index_folder, exist_ok=True)
        self.csv_path = os.path.join(index_folder, f"{domain}_index.csv")
        self.file_exists = os.path.exists(self.csv_path)
        self.csv_file = open(self.csv_path, 'a', encoding='utf-8', newline='')
        self.csv_writer = csv.DictWriter(self.csv_file, fieldnames=["CrawlDate", "URL", "FileName", "Depth", "Status", "ContentHash"])
        if not self.file_exists:
            self.csv_writer.writeheader()

    def writerow(self, row_dict):
        row_dict["CrawlDate"] = self.crawl_date
        self.csv_writer.writerow(row_dict)
        self.csv_file.flush()

    def close(self):
        try:
            self.csv_file.close()
        except Exception:
            pass


def process_pending(limit=10, domain=None):
    rows = fetch_pending(limit=limit, domain=domain)
    if not rows:
        print('No pending articles found')
        return

    # load sources for domains involved
    active_sources = get_active_sources()
    source_map = {s.get('domain'): s for s in active_sources}

    for r in rows:
        # r: tuple (id, url, domain, batch_id)
        aid, url, dom, batch_id = r
        print(f"Processing pending article id={aid} url={url} domain={dom} batch={batch_id}")

        # Mark IN_PROGRESS
        try:
            update_article_result(batch_id=batch_id, url=url, status='IN_PROGRESS')
        except Exception as e:
            print('Could not mark IN_PROGRESS:', e)

        # Prepare writer and save_folder
        crawl_date = datetime.now().strftime('%Y-%m-%d')
        save_folder = os.path.join('data', 'raw_html', crawl_date)
        os.makedirs(save_folder, exist_ok=True)
        writer = CrawlWriter(dom, crawl_date=crawl_date)

        # find source selectors
        src = source_map.get(dom)
        article_link_selector = src.get('article_link_selector') if src else None
        content_selector = src.get('content_selector') if src else None
        source_id = src.get('id') if src else None

        try:
            crawl_page(url, dom, writer, save_folder, batch_id=batch_id, depth=0, article_link_selector=article_link_selector, content_selector=content_selector, source_id=source_id)
        except Exception as e:
            print('Error crawling url:', url, e)
            try:
                update_article_result(batch_id=batch_id, url=url, status='CRAWL_FAILED', error_message=str(e))
            except Exception:
                pass
        finally:
            writer.close()


if __name__ == '__main__':
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument('--limit', type=int, default=5)
    parser.add_argument('--domain', type=str, default='trungtamthuoc.com')
    args = parser.parse_args()
    process_pending(limit=args.limit, domain=args.domain)
