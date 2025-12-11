import os
import sys
import psycopg2
from psycopg2.extras import RealDictCursor
from db_config import DB_NAME, DB_USER, DB_PASS, DB_HOST, DB_PORT, DATABASE_URL
from db import get_conn


# === Luồng 2: Processing Loop Helpers ===

def get_crawl_success_articles(limit=10, domain=None):
    """Get articles with status='CRAWL_SUCCESS' and processed_at IS NULL (unprocessed)."""
    try:
        conn = get_conn()
        cur = conn.cursor(cursor_factory=RealDictCursor)
        # New schema: articles has `article_url` and no `domain` column
        cur.execute("SELECT id, article_url, clean_text, batch_id FROM articles WHERE status='CRAWL_SUCCESS' AND processed_at IS NULL ORDER BY crawled_at ASC NULLS FIRST LIMIT %s", (limit,))
        rows = cur.fetchall()
        # If domain filter requested, filter in Python
        if domain:
            from urllib.parse import urlparse
            rows = [r for r in rows if urlparse(r.get('article_url') or '').netloc == domain]
        cur.close()
        conn.close()
        return rows
    except Exception as e:
        print(f"[db.get_crawl_success_articles] Lỗi: {e}", file=sys.stderr)
        return []


def insert_sentence(sentence_text, sentence_hash):
    """Insert into master_sentences, return sentence_id or None."""
    # skip empty sentence_text
    if not sentence_text or not sentence_text.strip():
        return None
    sql = """
    INSERT INTO master_sentences (sentence_text, sentence_hash)
    VALUES (%s, %s)
    ON CONFLICT (sentence_hash) DO NOTHING
    RETURNING id;
    """
    conn = None
    try:
        conn = get_conn()
        cur = conn.cursor()
        cur.execute(sql, (sentence_text, sentence_hash))
        result = cur.fetchone()
        if result:
            sentence_id = result[0]
        else:
            # Already exists, fetch it
            cur.execute("SELECT id FROM master_sentences WHERE sentence_hash=%s", (sentence_hash,))
            result = cur.fetchone()
            sentence_id = result[0] if result else None
        conn.commit()
        cur.close()
        return sentence_id
    except Exception as e:
        print(f"[db.insert_sentence] Lỗi: {e}", file=sys.stderr)
        if conn:
            conn.rollback()
        return None
    finally:
        if conn:
            conn.close()


def insert_entity(entity_text, entity_type=None):
    """Insert into master_entities, return entity_id or None."""
    # skip empty entity_text
    if not entity_text or not str(entity_text).strip():
        return None

    sql = """
    INSERT INTO master_entities (entity_text, entity_type)
    VALUES (%s, %s)
    ON CONFLICT (entity_text, entity_type) DO NOTHING
    RETURNING id;
    """
    conn = None
    try:
        conn = get_conn()
        cur = conn.cursor()
        cur.execute(sql, (entity_text, entity_type))
        result = cur.fetchone()
        if result:
            entity_id = result[0]
        else:
            # Already exists, fetch it
            cur.execute("SELECT id FROM master_entities WHERE entity_text=%s", (entity_text,))
            result = cur.fetchone()
            entity_id = result[0] if result else None
        conn.commit()
        cur.close()
        return entity_id
    except Exception as e:
        print(f"[db.insert_entity] Lỗi: {e}", file=sys.stderr)
        if conn:
            conn.rollback()
        return None
    finally:
        if conn:
            conn.close()


def insert_knowledge_map(article_id, sentence_id, entity_id):
    """Insert into knowledge_map, return True on success."""
    # New schema names the FK column `article_crawl_id` to refer to an articles row
    sql = """
    INSERT INTO knowledge_map (article_crawl_id, sentence_id, entity_id)
    VALUES (%s, %s, %s)
    ON CONFLICT DO NOTHING;
    """
    # validate that all ids are present - don't insert rows with null foreign keys
    if not article_id or not sentence_id or not entity_id:
        # nothing meaningful to store
        return False
    conn = None
    try:
        conn = get_conn()
        cur = conn.cursor()
        cur.execute(sql, (article_id, sentence_id, entity_id))
        conn.commit()
        cur.close()
        return True
    except Exception as e:
        print(f"[db.insert_knowledge_map] Lỗi: {e}", file=sys.stderr)
        if conn:
            conn.rollback()
        return False
    finally:
        if conn:
            conn.close()


def update_article_processed(article_id, status='PROCESS_SUCCESS'):
    """Mark article as processed (processed_at = NOW, process_status = status)."""
    sql = """
    UPDATE articles SET processed_at=CURRENT_TIMESTAMP, status=%s WHERE id=%s;
    """
    conn = None
    try:
        conn = get_conn()
        cur = conn.cursor()
        cur.execute(sql, (status, article_id))
        conn.commit()
        cur.close()
        return True
    except Exception as e:
        print(f"[db.update_article_processed] Lỗi: {e}", file=sys.stderr)
        if conn:
            conn.rollback()
        return False
    finally:
        if conn:
            conn.close()
