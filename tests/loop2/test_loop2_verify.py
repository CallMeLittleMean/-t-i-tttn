from db import get_conn

conn = get_conn()
cur = conn.cursor()

# Check master_sentences
cur.execute("SELECT count(*) FROM master_sentences;")
print('master_sentences count:', cur.fetchone()[0])
cur.execute("SELECT id, SUBSTRING(sentence_text, 1, 80) as sample FROM master_sentences LIMIT 3;")
for row in cur.fetchall():
    print(f"  id={row[0]} text={row[1]}")

# Check master_entities
cur.execute("SELECT count(*) FROM master_entities;")
print('\nmaster_entities count:', cur.fetchone()[0])
cur.execute("SELECT id, entity_text, entity_type FROM master_entities LIMIT 5;")
for row in cur.fetchall():
    print(f"  id={row[0]} text={row[1]} type={row[2]}")

# Check knowledge_map
cur.execute("SELECT count(*) FROM knowledge_map;")
print('\nknowledge_map count:', cur.fetchone()[0])
cur.execute("SELECT article_id, sentence_id, entity_id FROM knowledge_map LIMIT 5;")
for row in cur.fetchall():
    print(f"  article_id={row[0]} sentence_id={row[1]} entity_id={row[2]}")

# Check articles processed_at
cur.execute("SELECT id, url, process_status, processed_at FROM articles WHERE process_status IS NOT NULL LIMIT 5;")
for row in cur.fetchall():
    print(f"  article_id={row[0]} url={row[1]} status={row[2]} processed_at={row[3]}")

cur.close()
conn.close()
