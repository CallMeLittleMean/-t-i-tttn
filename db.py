"""db.py

Quản lý kết nối PostgreSQL và hàm chèn dữ liệu.

Sử dụng psycopg2. Nếu không thể kết nối, module sẽ raise lỗi khi gọi init_db
hoặc trả False trong các thao tác chèn để tránh làm vỡ pipeline chính.
"""
from typing import Optional
import os
import psycopg2
from psycopg2.extras import RealDictCursor
import sys

from db_config import DB_NAME, DB_USER, DB_PASS, DB_HOST, DB_PORT, DATABASE_URL


def get_conn():
    """Trả về một connection psycopg2. Caller phải commit/close khi cần."""
    # Dùng DATABASE_URL nếu có, ngược lại dùng từng tham số
    try:
        if DATABASE_URL:
            return psycopg2.connect(DATABASE_URL)
        return psycopg2.connect(dbname=DB_NAME, user=DB_USER, password=DB_PASS, host=DB_HOST, port=DB_PORT)
    except Exception:
        raise


def init_db():
    """Tạo table `articles` nếu chưa tồn tại.

    Trường dữ liệu cơ bản: id, url, domain, filename, depth, status, raw_text, clean_text, created_at
    """
    # If there is a SQL file with DDL, apply it. Otherwise fallback to minimal creation.
    conn = None
    sql_file = None
    try:
        possible = ['sql/create_crawl_schema.sql', 'sql/create_articles_table.sql', 'sql/create_tables.sql']
        for p in possible:
            if os.path.exists(p):
                sql_file = p
                break

        conn = get_conn()
        cur = conn.cursor()

        if sql_file:
            with open(sql_file, 'r', encoding='utf-8') as f:
                sql = f.read()
            # Execute SQL script statement-by-statement. Some statements (CREATE DATABASE / CREATE USER)
            # may require higher privileges — run each statement and continue on errors so that
            # table/alter statements can still be applied when running as an app user.
            statements = [s.strip() for s in sql.split(';') if s.strip()]
            for stmt in statements:
                try:
                    cur.execute(stmt + ';')
                    # commit per-statement so a failing statement doesn't abort subsequent ones
                    conn.commit()
                except Exception as stmt_e:
                    # Rollback this statement and continue; some environments (managed DB) won't allow
                    # CREATE DATABASE/USER and those errors should not prevent applying table DDL.
                    try:
                        conn.rollback()
                    except Exception:
                        pass
                    print(f"[db.init_db] Skipping statement due to error: {stmt.splitlines()[0][:200]} -> {stmt_e}", file=sys.stderr)
        else:
            create_sql = """
            -- GROUP 1: CONFIG
            CREATE TABLE IF NOT EXISTS web_categories (
                id SERIAL PRIMARY KEY,
                category_name VARCHAR(255) UNIQUE NOT NULL,
                description TEXT
            );

            CREATE TABLE IF NOT EXISTS sources (
                id SERIAL PRIMARY KEY,
                name VARCHAR(255) NOT NULL,
                home_url VARCHAR(1024) UNIQUE NOT NULL,
                is_active BOOLEAN DEFAULT TRUE,
                category_id INTEGER REFERENCES web_categories(id),
                article_link_selector TEXT NOT NULL,
                content_selector TEXT
            );

            -- GROUP 2: HISTORY & LOG
            CREATE TABLE IF NOT EXISTS crawl_batches (
                id SERIAL PRIMARY KEY,
                start_time TIMESTAMPTZ DEFAULT NOW(),
                status VARCHAR(50) NOT NULL DEFAULT 'RUNNING',
                notes TEXT
            );

            CREATE TABLE IF NOT EXISTS articles (
                id SERIAL PRIMARY KEY,
                batch_id INTEGER NOT NULL REFERENCES crawl_batches(id) ON DELETE CASCADE,
                source_id INTEGER REFERENCES sources(id),
                article_url VARCHAR(2048) NOT NULL,
                status VARCHAR(50) NOT NULL DEFAULT 'PENDING',
                http_status INTEGER,
                error_message TEXT,
                title TEXT,
                clean_text TEXT,
                text_hash VARCHAR(64),
                crawled_at TIMESTAMPTZ,
                processed_at TIMESTAMPTZ
            );

            -- GROUP 3: KNOWLEDGE BASE
            CREATE TABLE IF NOT EXISTS master_articles (
                id SERIAL PRIMARY KEY,
                article_url VARCHAR(2048) UNIQUE NOT NULL,
                first_seen_batch_id INTEGER REFERENCES crawl_batches(id)
            );

            CREATE TABLE IF NOT EXISTS master_sentences (
                id SERIAL PRIMARY KEY,
                sentence_text TEXT NOT NULL,
                sentence_hash VARCHAR(64) UNIQUE NOT NULL
            );

            CREATE TABLE IF NOT EXISTS master_entities (
                id SERIAL PRIMARY KEY,
                entity_text TEXT NOT NULL,
                entity_type VARCHAR(50) NOT NULL,
                CONSTRAINT unique_entity UNIQUE (entity_text, entity_type)
            );

            CREATE TABLE IF NOT EXISTS knowledge_map (
                id SERIAL PRIMARY KEY,
                article_crawl_id INTEGER NOT NULL REFERENCES articles(id) ON DELETE CASCADE,
                sentence_id INTEGER NOT NULL REFERENCES master_sentences(id),
                entity_id INTEGER NOT NULL REFERENCES master_entities(id),
                CONSTRAINT unique_map_entry UNIQUE (article_crawl_id, sentence_id, entity_id)
            );

            CREATE INDEX IF NOT EXISTS idx_articles_status_processed_at ON articles (status, processed_at)
            WHERE processed_at IS NULL AND status = 'CRAWL_SUCCESS';

            CREATE INDEX IF NOT EXISTS idx_articles_url_batch ON articles (article_url, batch_id);

            CREATE INDEX IF NOT EXISTS idx_knowledge_map_sentence ON knowledge_map (sentence_id);
            CREATE INDEX IF NOT EXISTS idx_knowledge_map_entity ON knowledge_map (entity_id);

            """
            cur.execute(create_sql)
        return False
    finally:
        if conn:
            try:
                conn.close()
            except Exception:
                pass


def insert_article(url: str, domain: str, filename: str, raw_text: str, clean_text: str, depth: int, status: str) -> bool:
    """Chèn một bản ghi bài viết. Trả về True nếu thành công, False nếu có lỗi.
    Nếu URL đã tồn tại (unique), ta sẽ thực hiện UPDATE để tránh duplicate.
    """
    # Map legacy insert to new schema: store URL into article_url and filename -> title
    # Set processed_at when status indicates crawl completed (not 'PENDING')
    upsert_sql = """
    INSERT INTO articles (article_url, title, status, clean_text, crawled_at, processed_at)
    VALUES (%s, %s, %s, %s, CURRENT_TIMESTAMP, CASE WHEN %s <> 'PENDING' THEN CURRENT_TIMESTAMP ELSE NULL END)
    RETURNING id;
    """
    conn = None
    try:
        conn = get_conn()
        cur = conn.cursor()
        cur.execute(upsert_sql, (url, filename, status, clean_text, status))
        conn.commit()
        cur.close()
        return True
    except Exception as e:
        print(f"[db.insert_article] Lỗi chèn vào DB: {e}", file=sys.stderr)
        if conn:
            conn.rollback()
        return False
    finally:
        if conn:
            conn.close()


def create_crawl_batch(domain: str, params: dict = None) -> int | None:
    """Insert a new crawl batch and return the batch id. Returns None on error."""
    # New schema uses (start_time,status,notes). Keep compatibility by trying new columns first
    import json
    conn = None
    try:
        conn = get_conn()
        cur = conn.cursor()
        try:
            # Try new schema: insert status and notes (store domain+params in notes)
            notes = None
            if params is not None:
                notes = json.dumps(params)
            elif domain is not None:
                notes = str(domain)
            cur.execute("INSERT INTO crawl_batches (status, notes) VALUES (%s, %s) RETURNING id", ('RUNNING', notes))
        except Exception:
            # If the first execute failed the transaction may be aborted; rollback before retrying.
            try:
                conn.rollback()
            except Exception:
                pass
            # Fallback to older schema that had domain and params
            cur.execute("INSERT INTO crawl_batches (domain, params) VALUES (%s, %s) RETURNING id", (domain, json.dumps(params) if params is not None else None))
        batch_id = cur.fetchone()[0]
        conn.commit()
        cur.close()
        return batch_id
    except Exception as e:
        print(f"[db.create_crawl_batch] Lỗi: {e}", file=sys.stderr)
        if conn:
            conn.rollback()
        return None
    finally:
        if conn:
            conn.close()


def get_active_sources():
    """Return a list of source rows (dict) from sources table. Returns empty list on error."""
    conn = None
    cur = None
    try:
        conn = get_conn()
        cur = conn.cursor(cursor_factory=RealDictCursor)
        # Try a few possible column-name variants to be robust across schema versions
        select_variants = [
            "SELECT id, name, home_url, is_active, category_id, article_link_selector, content_selector FROM sources WHERE is_active IS TRUE;",
            "SELECT id, source_name AS name, home_url, is_active, category_id, article_link_selector, content_selector FROM sources WHERE is_active IS TRUE;",
            "SELECT id, title AS name, home_url, is_active, category_id, article_link_selector, content_selector FROM sources WHERE is_active IS TRUE;",
            # last-resort: select all columns and map expected keys using dict.get
            "SELECT * FROM sources WHERE COALESCE(is_active, active, TRUE) IS TRUE;",
        ]

        rows = None
        for q in select_variants:
            try:
                cur.execute(q)
                rows = cur.fetchall()
                # if we got rows without error, stop trying alternatives
                break
            except Exception:
                try:
                    conn.rollback()
                except Exception:
                    pass
                # continue to next variant
                continue

        if rows is None:
            raise Exception('No SELECT variant succeeded for sources table')

        # Compute domain key to remain compatible with existing code that filters by domain
        from urllib.parse import urlparse
        for r in rows:
            try:
                # r is a RealDictRow — use .get safely
                r['domain'] = urlparse(r.get('home_url') or '').netloc
            except Exception:
                r['domain'] = None

        try:
            cur.close()
        except Exception:
            pass
        try:
            conn.close()
        except Exception:
            pass
        return rows
    except Exception as e:
        print(f"[db.get_active_sources] Lỗi: {e}", file=sys.stderr)
        try:
            if cur:
                cur.close()
        except Exception:
            pass
        try:
            if conn:
                conn.rollback()
                conn.close()
        except Exception:
            pass
        return []


def insert_master_article(url: str, domain: str = None, source_id: int = None, first_seen_batch_id: int = None) -> bool:
    """Insert into master_articles (ON CONFLICT DO NOTHING).
    Backwards compatible signature: old callers passed (url, domain, source_id).
    We map to new columns: article_url, first_seen_batch_id.
    """
    sql = """
    INSERT INTO master_articles (article_url, first_seen_batch_id)
    VALUES (%s, %s)
    ON CONFLICT (article_url) DO NOTHING;
    """
    conn = None
    try:
        conn = get_conn()
        cur = conn.cursor()
        cur.execute(sql, (url, first_seen_batch_id))
        conn.commit()
        cur.close()
        return True
    except Exception as e:
        print(f"[db.insert_master_article] Lỗi: {e}", file=sys.stderr)
        if conn:
            conn.rollback()
        return False
    finally:
        if conn:
            conn.close()


def insert_article_pending(batch_id: int, url: str, domain: str = None, depth: int = 0, source_id: int = None) -> bool:
    """Insert an articles row for a pending crawl.
    If `source_id` is not provided, try to resolve it by matching `domain` against `sources` table
    (checks `home_url`, `start_url`, or `domain` columns when present).
    """
    # New schema: articles stores article_url and allows multiple versions per URL.
    sql = """
    INSERT INTO articles (batch_id, source_id, article_url, status)
    VALUES (%s, %s, %s, %s);
    """
    conn = None
    try:
        # try to resolve source_id if not provided
        resolved_source_id = source_id
        # derive domain from url if needed
        from urllib.parse import urlparse
        try:
            inferred_domain = urlparse(url or '').netloc or domain
        except Exception:
            inferred_domain = domain

        if resolved_source_id is None and inferred_domain:
            try:
                conn_lookup = get_conn()
                cur_lookup = conn_lookup.cursor()
                # fetch several candidate columns to be robust across schema versions
                cur_lookup.execute("SELECT id, COALESCE(home_url::text, start_url::text, domain::text) FROM sources WHERE COALESCE(is_active, active, TRUE) IS TRUE")
                rows = cur_lookup.fetchall()
                for r in rows:
                    sid, candidate = r[0], r[1]
                    if not candidate:
                        continue
                    try:
                        cand_dom = urlparse(candidate).netloc or candidate
                    except Exception:
                        cand_dom = candidate
                    if cand_dom and inferred_domain and (cand_dom == inferred_domain or inferred_domain in cand_dom or cand_dom in inferred_domain):
                        resolved_source_id = sid
                        break
                try:
                    cur_lookup.close()
                    conn_lookup.close()
                except Exception:
                    pass
            except Exception:
                resolved_source_id = None

        # If still not found, try to create a minimal sources entry so articles.source_id can be NOT NULL
        if resolved_source_id is None:
            candidate_home = None
            try:
                parsed = urlparse(url or '')
                candidate_home = parsed.scheme + '://' + (parsed.netloc or inferred_domain or '')
            except Exception:
                candidate_home = inferred_domain
            try:
                conn_ins = get_conn()
                cur_ins = conn_ins.cursor()
                # Try to insert with the common schema
                try:
                    cur_ins.execute(
                        "INSERT INTO sources (name, home_url, is_active, article_link_selector) VALUES (%s, %s, %s, %s) RETURNING id",
                        (inferred_domain or candidate_home, candidate_home, True, 'a[href]')
                    )
                    resolved_source_id = cur_ins.fetchone()[0]
                    conn_ins.commit()
                except Exception:
                    conn_ins.rollback()
                    # try alternative column names
                    try:
                        cur_ins.execute(
                            "INSERT INTO sources (name, home_url, active, article_link_selector) VALUES (%s, %s, %s, %s) RETURNING id",
                            (inferred_domain or candidate_home, candidate_home, True, 'a[href]')
                        )
                        resolved_source_id = cur_ins.fetchone()[0]
                        conn_ins.commit()
                    except Exception:
                        conn_ins.rollback()
                        # as a last resort, try minimal insert
                        try:
                            cur_ins.execute("INSERT INTO sources (name, home_url) VALUES (%s, %s) RETURNING id", (inferred_domain or candidate_home, candidate_home))
                            resolved_source_id = cur_ins.fetchone()[0]
                            conn_ins.commit()
                        except Exception:
                            try:
                                conn_ins.rollback()
                            except Exception:
                                pass
                            # If insert failed (likely unique constraint), try to find existing row
                            try:
                                cur_ins.execute("SELECT id FROM sources WHERE home_url LIKE %s OR name=%s LIMIT 1", (f"%{inferred_domain}%", inferred_domain))
                                row = cur_ins.fetchone()
                                if row:
                                    resolved_source_id = row[0]
                            except Exception:
                                pass
                try:
                    cur_ins.close()
                    conn_ins.close()
                except Exception:
                    pass
            except Exception:
                resolved_source_id = None

        conn = get_conn()
        cur = conn.cursor()
        try:
            cur.execute(sql, (batch_id, resolved_source_id, url, 'PENDING'))
            conn.commit()
            cur.close()
            return True
        except Exception:
            # Rollback and close the failed connection to clear the aborted transaction
            try:
                conn.rollback()
            except Exception:
                pass
            try:
                cur.close()
            except Exception:
                pass
            try:
                conn.close()
            except Exception:
                pass

            # If insert failed (e.g. source_id NOT NULL), try to create a minimal source and retry once using a fresh connection
            try:
                candidate_home = None
                try:
                    parsed = urlparse(url or '')
                    candidate_home = parsed.scheme + '://' + (parsed.netloc or inferred_domain or '')
                except Exception:
                    candidate_home = inferred_domain

                # attempt create minimal source
                conn_tmp = get_conn()
                cur_tmp = conn_tmp.cursor()
                try:
                    cur_tmp.execute("INSERT INTO sources (name, home_url, is_active, article_link_selector) VALUES (%s, %s, %s, %s) RETURNING id", (inferred_domain or candidate_home, candidate_home, True, 'a[href]'))
                    resolved_source_id = cur_tmp.fetchone()[0]
                    conn_tmp.commit()
                except Exception:
                    try:
                        conn_tmp.rollback()
                        cur_tmp.execute("INSERT INTO sources (name, home_url, active, article_link_selector) VALUES (%s, %s, %s, %s) RETURNING id", (inferred_domain or candidate_home, candidate_home, True, 'a[href]'))
                        resolved_source_id = cur_tmp.fetchone()[0]
                        conn_tmp.commit()
                    except Exception:
                        try:
                            conn_tmp.rollback()
                            cur_tmp.execute("INSERT INTO sources (name, home_url) VALUES (%s, %s) RETURNING id", (inferred_domain or candidate_home, candidate_home))
                            resolved_source_id = cur_tmp.fetchone()[0]
                            conn_tmp.commit()
                        except Exception:
                            try:
                                conn_tmp.rollback()
                            except Exception:
                                pass
                            # If insert failed (unique), try to lookup existing source
                            try:
                                cur_tmp.execute("SELECT id FROM sources WHERE home_url LIKE %s OR name=%s LIMIT 1", (f"%{inferred_domain}%", inferred_domain))
                                rr = cur_tmp.fetchone()
                                if rr:
                                    resolved_source_id = rr[0]
                            except Exception:
                                pass
                try:
                    cur_tmp.close()
                    conn_tmp.close()
                except Exception:
                    pass
            except Exception:
                resolved_source_id = None

            # retry the articles insert on a fresh connection
            try:
                conn2 = get_conn()
                cur2 = conn2.cursor()
                cur2.execute(sql, (batch_id, resolved_source_id, url, 'PENDING'))
                conn2.commit()
                cur2.close()
                conn2.close()
                return True
            except Exception as e2:
                try:
                    conn2.rollback()
                except Exception:
                    pass
                try:
                    cur2.close()
                except Exception:
                    pass
                try:
                    conn2.close()
                except Exception:
                    pass
                raise
    except Exception as e:
        print(f"[db.insert_article_pending] Lỗi: {e}", file=sys.stderr)
        if conn:
            conn.rollback()
        return False
    finally:
        if conn:
            conn.close()


def update_article_result(batch_id: int, url: str, status: str, http_status: int = None, raw_html: str = None, clean_text: str = None, text_hash: str = None, error_message: str = None, title: str = None) -> bool:
    """Update an existing articles row for given batch_id and article_url.
    If no matching row exists, insert a new one. This follows the v3 schema.
    """
    conn = None
    try:
        conn = get_conn()
        cur = conn.cursor()
        # Try update first (there should be a PENDING row created earlier)
        # Update processed_at when status moves out of PENDING
        upd_sql = """
        UPDATE articles SET status=%s, http_status=%s, clean_text=%s, text_hash=%s, error_message=%s, title=%s, crawled_at=CURRENT_TIMESTAMP,
        processed_at = CASE WHEN %s <> 'PENDING' THEN CURRENT_TIMESTAMP ELSE processed_at END
        WHERE batch_id=%s AND article_url=%s
        RETURNING id;
        """
        # pass `status` twice: once for the status column and once for the processed_at CASE check
        cur.execute(upd_sql, (status, http_status, clean_text, text_hash, error_message, title, status, batch_id, url))
        res = cur.fetchone()
        if not res:
            # Insert a new history row for this crawl
            # When inserting a new history row, set processed_at if status is not PENDING
            ins_sql = """
            INSERT INTO articles (batch_id, source_id, article_url, status, http_status, clean_text, text_hash, error_message, title, crawled_at, processed_at)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, CURRENT_TIMESTAMP, CASE WHEN %s <> 'PENDING' THEN CURRENT_TIMESTAMP ELSE NULL END)
            RETURNING id;
            """
            # Resolve or create a source_id to avoid NOT NULL constraint violations
            from urllib.parse import urlparse
            try:
                inferred_domain = urlparse(url or '').netloc
            except Exception:
                inferred_domain = None

            resolved_source_id = None
            if inferred_domain:
                try:
                    cur.execute("SELECT id FROM sources WHERE home_url IS NOT NULL AND home_url LIKE %s LIMIT 1", (f"%{inferred_domain}%",))
                    row = cur.fetchone()
                    if row:
                        resolved_source_id = row[0]
                except Exception:
                    resolved_source_id = None

            if resolved_source_id is None and inferred_domain:
                # try to create a minimal source entry
                try:
                    cur_ins = get_conn().cursor()
                    try:
                        cur_ins.execute("INSERT INTO sources (name, home_url, is_active, article_link_selector) VALUES (%s, %s, %s, %s) RETURNING id", (inferred_domain, f"https://{inferred_domain}", True, 'a[href]'))
                        resolved_source_id = cur_ins.fetchone()[0]
                        cur_ins.connection.commit()
                    except Exception:
                        try:
                            cur_ins.connection.rollback()
                        except Exception:
                            pass
                        try:
                            cur_ins.execute("INSERT INTO sources (name, home_url) VALUES (%s, %s) RETURNING id", (inferred_domain, f"https://{inferred_domain}"))
                            resolved_source_id = cur_ins.fetchone()[0]
                            cur_ins.connection.commit()
                        except Exception:
                            try:
                                cur_ins.connection.rollback()
                            except Exception:
                                pass
                            # lookup existing source if insert failed due to unique constraint
                            try:
                                cur_ins.execute("SELECT id FROM sources WHERE home_url LIKE %s OR name=%s LIMIT 1", (f"%{inferred_domain}%", inferred_domain))
                                rr = cur_ins.fetchone()
                                if rr:
                                    resolved_source_id = rr[0]
                            except Exception:
                                pass
                    try:
                        cur_ins.close()
                    except Exception:
                        pass
                except Exception:
                    resolved_source_id = None

            cur.execute(ins_sql, (batch_id, resolved_source_id, url, status, http_status, clean_text, text_hash, error_message, title, status))
        conn.commit()
        cur.close()
        return True
    except Exception as e:
        print(f"[db.update_article_result] Lỗi: {e}", file=sys.stderr)
        if conn:
            conn.rollback()
        return False
    finally:
        if conn:
            conn.close()
