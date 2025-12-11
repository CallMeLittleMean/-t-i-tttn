from db import get_conn

conn = get_conn()
cur = conn.cursor()
cur.execute("SELECT table_name FROM information_schema.tables WHERE table_schema='public' AND table_name IN ('crawl_batches','master_articles','articles');")
print('tables:', cur.fetchall())
for t in ['crawl_batches','master_articles','articles']:
    try:
        cur.execute(f"SELECT count(*) FROM {t};")
        print(t, cur.fetchone()[0])
    except Exception as e:
        print(t, 'ERROR:', e)
cur.close()
conn.close()
