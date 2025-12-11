from db import create_crawl_batch, get_conn

batch_id = create_crawl_batch('trungtamthuoc.com', {'test_run': True})
print('created batch_id=', batch_id)
conn = get_conn()
cur = conn.cursor()
cur.execute("SELECT count(*) FROM crawl_batches;")
print('crawl_batches count=', cur.fetchone()[0])
cur.execute("SELECT * FROM crawl_batches ORDER BY id DESC LIMIT 1;")
print('latest batch row:', cur.fetchone())
cur.close()
conn.close()
