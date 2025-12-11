from processor.db_loop2 import get_crawl_success_articles

articles = get_crawl_success_articles(limit=2, domain='trungtamthuoc.com')
print(f'Found {len(articles)} articles')
for a in articles:
    print(f"id={a['id']} url={a['url']} clean_text_len={len(a['clean_text']) if a['clean_text'] else 0}")
