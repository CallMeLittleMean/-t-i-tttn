import os
import sys
import psycopg2
# Ensure project root is on sys.path so db_config can be imported
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))
from db_config import DATABASE_URL

conn = psycopg2.connect(DATABASE_URL)
cur = conn.cursor()
cur.execute("SELECT column_name, is_nullable, data_type FROM information_schema.columns WHERE table_name='articles';")
for row in cur.fetchall():
    print(row)
cur.execute("SELECT pg_get_constraintdef(c.oid), conname FROM pg_constraint c JOIN pg_class t ON c.conrelid = t.oid WHERE t.relname='articles';")
for row in cur.fetchall():
    print('CONSTRAINT:', row)
cur.close()
conn.close()
print('Done')
