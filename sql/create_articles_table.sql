-- create_articles_table.sql
-- SQL DDL to create the `articles` table used by the project.
-- Usage (on the machine with PostgreSQL access):
-- psql "postgresql://user:password@host:5432/database" -f create_articles_table.sql
-- or connect with psql and run: \i create_articles_table.sql
CREATE USER kltn_user WITH PASSWORD 'secure_password';
CREATE DATABASE medical_data OWNER kltn_user;
GRANT ALL PRIVILEGES ON DATABASE medical_data TO kltn_user;


BEGIN;

CREATE TABLE IF NOT EXISTS public.articles (
    id SERIAL PRIMARY KEY,
    url TEXT NOT NULL UNIQUE,
    domain TEXT,
    filename TEXT,
    depth INTEGER,
    status TEXT,
    raw_text TEXT,
    clean_text TEXT,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);

-- Useful indexes
CREATE INDEX IF NOT EXISTS idx_articles_domain ON public.articles(domain);
CREATE INDEX IF NOT EXISTS idx_articles_created_at ON public.articles(created_at);

COMMIT;

-- Optional: grant limited privileges to an application role (uncomment and edit role name)
-- GRANT SELECT, INSERT, UPDATE ON TABLE public.articles TO your_app_role;

-- End of file

-- Additional tables for crawl batch workflow
BEGIN;

CREATE TABLE IF NOT EXISTS public.crawl_batches (
    id SERIAL PRIMARY KEY,
    domain TEXT,
    params JSONB,
    started_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS public.sources (
    id SERIAL PRIMARY KEY,
    domain TEXT,
    start_url TEXT,
    article_link_selector TEXT,
    content_selector TEXT,
    active BOOLEAN DEFAULT TRUE
);

CREATE TABLE IF NOT EXISTS public.master_articles (
    url TEXT PRIMARY KEY,
    domain TEXT,
    discovered_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    source_id INTEGER
);

-- Add columns to articles to support batch tracking and crawl metadata
ALTER TABLE IF EXISTS public.articles
    ADD COLUMN IF NOT EXISTS batch_id INTEGER,
    ADD COLUMN IF NOT EXISTS http_status INTEGER,
    ADD COLUMN IF NOT EXISTS error_message TEXT,
    ADD COLUMN IF NOT EXISTS text_hash TEXT,
    ADD COLUMN IF NOT EXISTS raw_html TEXT;

COMMIT;

-- Tables for processing loop (Luồng 2)
BEGIN;

CREATE TABLE IF NOT EXISTS public.master_sentences (
    id SERIAL PRIMARY KEY,
    sentence_text TEXT NOT NULL,
    sentence_hash TEXT UNIQUE,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_master_sentences_hash ON public.master_sentences(sentence_hash);

CREATE TABLE IF NOT EXISTS public.master_entities (
    id SERIAL PRIMARY KEY,
    entity_text TEXT NOT NULL UNIQUE,
    entity_type TEXT,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_master_entities_type ON public.master_entities(entity_type);

CREATE TABLE IF NOT EXISTS public.knowledge_map (
    id SERIAL PRIMARY KEY,
    article_id INTEGER,
    sentence_id INTEGER,
    entity_id INTEGER,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(article_id, sentence_id, entity_id)
);

CREATE INDEX IF NOT EXISTS idx_knowledge_map_article ON public.knowledge_map(article_id);
CREATE INDEX IF NOT EXISTS idx_knowledge_map_sentence ON public.knowledge_map(sentence_id);
CREATE INDEX IF NOT EXISTS idx_knowledge_map_entity ON public.knowledge_map(entity_id);

-- Add columns to articles for processing status
ALTER TABLE IF EXISTS public.articles
    ADD COLUMN IF NOT EXISTS processed_at TIMESTAMP WITH TIME ZONE,
    ADD COLUMN IF NOT EXISTS process_status TEXT;

COMMIT;
