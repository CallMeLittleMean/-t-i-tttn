import psycopg2
from db_config import DATABASE_URL

conn = psycopg2.connect(DATABASE_URL)
cur = conn.cursor()
cur.execute("SELECT url, domain, filename, status FROM articles WHERE url=%s", ('http://example',))
print(cur.fetchone())
cur.close()
conn.close()
