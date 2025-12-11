from db import get_conn

conn = get_conn()
cur = conn.cursor()
# Upsert into sources: if domain exists, update selectors; else insert
domain = 'trungtamthuoc.com'
start_url = 'https://trungtamthuoc.com/hoat-chat/acetazolamide'
article_link_selector = 'a[href*="/hoat-chat/"]'
content_selector = 'article'

# Create table if not exists (defensive)
cur.execute('''
CREATE TABLE IF NOT EXISTS public.sources (
    id SERIAL PRIMARY KEY,
    domain TEXT,
    start_url TEXT,
    article_link_selector TEXT,
    content_selector TEXT,
    active BOOLEAN DEFAULT TRUE
);
''')
conn.commit()

# Try upsert by domain
cur.execute("SELECT id FROM sources WHERE domain=%s LIMIT 1", (domain,))
row = cur.fetchone()
if row:
    sid = row[0]
    cur.execute("UPDATE sources SET start_url=%s, article_link_selector=%s, content_selector=%s, active=TRUE WHERE id=%s", (start_url, article_link_selector, content_selector, sid))
    print('Updated existing source id', sid)
else:
    cur.execute("INSERT INTO sources (domain, start_url, article_link_selector, content_selector, active) VALUES (%s,%s,%s,%s,TRUE) RETURNING id", (domain, start_url, article_link_selector, content_selector))
    sid = cur.fetchone()[0]
    print('Inserted source id', sid)

conn.commit()
cur.close()
conn.close()
