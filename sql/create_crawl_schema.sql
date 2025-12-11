-- create_crawl_schema.sql
-- Additional schema to support crawl batching and discovery flow
BEGIN;

CREATE TABLE IF NOT EXISTS public.crawl_batches (
    id SERIAL PRIMARY KEY,
    domain TEXT,
    started_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    params JSONB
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

-- Ensure articles table has extra fields needed by the crawl flow
ALTER TABLE IF EXISTS public.articles
    ADD COLUMN IF NOT EXISTS batch_id INTEGER;

ALTER TABLE IF EXISTS public.articles
    ADD COLUMN IF NOT EXISTS http_status INTEGER;

ALTER TABLE IF EXISTS public.articles
    ADD COLUMN IF NOT EXISTS error_message TEXT;

ALTER TABLE IF EXISTS public.articles
    ADD COLUMN IF NOT EXISTS text_hash TEXT;

COMMIT;

-- End of file
