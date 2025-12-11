import os, sys
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))
import psycopg2
from db_config import DATABASE_URL
conn = psycopg2.connect(DATABASE_URL)
cur = conn.cursor()
cur.execute("SELECT column_name, is_nullable, data_type FROM information_schema.columns WHERE table_name='sources';")
for r in cur.fetchall():
    print(r)
print('\nSAMPLE rows:')
try:
    cur.execute('SELECT * FROM sources LIMIT 10')
    cols = [d[0] for d in cur.description]
    print(cols)
    for row in cur.fetchall():
        print(row)
except Exception as e:
    print('ERR', e)
cur.close()
conn.close()
