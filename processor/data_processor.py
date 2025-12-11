"""
DataProcessor for Luồng 2 (Processing Loop): Extract sentences, entities, and build knowledge map.
"""
import sys
from datetime import datetime
import hashlib
from processor.keyword_extractor import extract_entities
from processor.db_loop2 import (
    get_crawl_success_articles,
    insert_sentence,
    insert_entity,
    insert_knowledge_map,
    update_article_processed
)


def hash_text(text):
    """Compute SHA256 hash of text."""
    try:
        return hashlib.sha256(text.encode('utf-8')).hexdigest()
    except Exception:
        return None


def split_sentences(text):
    """Split text into sentences (simple split by . ! ?)."""
    if not text:
        return []
    # Simple split by common sentence delimiters
    sentences = []
    current = ""
    for char in text:
        current += char
        if char in '.!?':
            sent = current.strip()
            if sent:
                sentences.append(sent)
            current = ""
    if current.strip():
        sentences.append(current.strip())
    return sentences


class DataProcessor:
    """Process CRAWL_SUCCESS articles: extract sentences, entities, build knowledge map."""
    
    def __init__(self, domain=None):
        self.domain = domain
    
    def process_article(self, article):
        """
        Process a single article.
        article: dict with keys (id, url, domain, clean_text, batch_id)
        Returns: True if successful, False otherwise.
        """
        article_id = article.get('id')
        url = article.get('article_url') or article.get('url')
        # compute domain from article_url for compatibility
        from urllib.parse import urlparse
        try:
            domain = urlparse(url or '').netloc
        except Exception:
            domain = None
        clean_text = article.get('clean_text')
        
        print(f"[DataProcessor] Xử lý article_id={article_id} url={url} domain={domain}")
        
        if not clean_text:
            print(f"  ⚠️ Bài viết rỗng, bỏ qua")
            return update_article_processed(article_id, status='PROCESS_EMPTY')
        
        try:
            # Step 1: Split sentences
            sentences = split_sentences(clean_text)
            print(f"  📝 Tách được {len(sentences)} câu")
            
            sentence_count = 0
            entity_count = 0
            knowledge_count = 0
            
            # Step 2: Process each sentence
            for sent_text in sentences:
                if not sent_text.strip():
                    continue
                
                # Compute sentence hash
                sent_hash = hash_text(sent_text)
                
                # Insert sentence into master_sentences
                sentence_id = insert_sentence(sent_text, sent_hash)
                if not sentence_id:
                    print(f"  ⚠️ Không thể insert sentence: {sent_text[:50]}")
                    continue
                
                sentence_count += 1
                
                # Step 3: Extract entities from sentence
                try:
                    entities = extract_entities(sent_text)
                except Exception as e:
                    print(f"  ⚠️ Lỗi extract entities: {e}")
                    entities = []
                
                # Step 4: Insert entities and knowledge_map
                for entity_text, entity_type in entities:
                    entity_id = insert_entity(entity_text, entity_type=entity_type)
                    if not entity_id:
                        # Try to fetch it (might already exist without entity_type updated)
                        continue
                    
                    entity_count += 1
                    
                    # Insert into knowledge_map
                    ok = insert_knowledge_map(article_id, sentence_id, entity_id)
                    if ok:
                        knowledge_count += 1
            
            print(f"  ✅ Xử lý xong: {sentence_count} câu, {entity_count} entity, {knowledge_count} knowledge_map entry")
            
            # Step 5: Mark article as processed
            return update_article_processed(article_id, status='PROCESS_SUCCESS')
        
        except Exception as e:
            print(f"  ❌ Lỗi xử lý: {e}")
            return update_article_processed(article_id, status='PROCESS_FAILED')
    
    def process_batch(self, limit=5):
        """Process multiple articles in a batch."""
        articles = get_crawl_success_articles(limit=limit, domain=self.domain)
        if not articles:
            print("Không có bài viết CRAWL_SUCCESS chưa xử lý")
            return 0
        
        print(f"Xử lý {len(articles)} bài viết...")
        success = 0
        for article in articles:
            try:
                if self.process_article(article):
                    success += 1
            except Exception as e:
                print(f"[DataProcessor] Lỗi xử lý article: {e}")
        
        print(f"\n✅ Hoàn tất: {success}/{len(articles)} bài viết được xử lý thành công")
        return success
