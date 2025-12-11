from db import get_conn

conn = get_conn()
cur = conn.cursor()
domain = 'trungtamthuoc.com'
cur.execute("SELECT id, domain, params, started_at FROM crawl_batches WHERE domain=%s ORDER BY id DESC LIMIT 5;", (domain,))
print('recent batches:', cur.fetchall())
cur.execute("SELECT count(*) FROM master_articles WHERE domain=%s;", (domain,))
print('master_articles count:', cur.fetchone()[0])
cur.execute("SELECT count(*) FROM articles WHERE domain=%s;", (domain,))
print('articles count:', cur.fetchone()[0])
cur.execute("SELECT id, url, status, batch_id, http_status FROM articles WHERE domain=%s ORDER BY created_at DESC LIMIT 10;", (domain,))
rows = cur.fetchall()
print('recent articles (limit 10):')
for r in rows:
    print(r)
cur.close()
conn.close()
