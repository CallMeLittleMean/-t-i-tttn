import psycopg2
from db_config import DATABASE_URL

conn = psycopg2.connect(DATABASE_URL)
cur = conn.cursor()
cur.execute("SELECT article_url, title, status FROM articles WHERE article_url=%s", ('http://example',))
print(cur.fetchone())
cur.close()
conn.close()
