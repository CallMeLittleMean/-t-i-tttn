# processor/keyword_extractor.py
from sklearn.feature_extraction.text import TfidfVectorizer
import re

def extract_keywords(text, top_k=10):
    vectorizer = TfidfVectorizer(stop_words=None)
    tfidf = vectorizer.fit_transform([text])
    scores = tfidf.toarray()[0]
    words = vectorizer.get_feature_names_out()
    top_indices = scores.argsort()[-top_k:][::-1]
    return [words[i] for i in top_indices]


def extract_entities(text):
    """
    Extract drug and disease entities from text using keyword patterns.
    Returns: list of (entity_text, entity_type) tuples.
    """
    entities = []
    
    # Simple keyword-based extraction
    try:
        keywords = extract_keywords(text, top_k=20)
        for kw in keywords:
            if len(kw) >= 3:  # Filter short terms
                if any(pattern in kw.lower() for pattern in ['amide', 'amine', 'ate', 'ine', 'ol', 'ose']):
                    entities.append((kw, 'DRUG'))
                elif any(word in kw.lower() for word in ['bệnh', 'viêm', 'chứng', 'suy', 'rối loạn']):
                    entities.append((kw, 'DISEASE'))
    except Exception:
        pass
    
    # Regex-based extraction for diseases
    disease_keywords = ['bệnh', 'viêm', 'chứng', 'suy', 'rối loạn', 'tiểu đường', 'huyết áp', 'hen', 'lao', 'gout']
    for keyword in disease_keywords:
        pattern = r'\b' + keyword + r'\s*\w*'
        matches = re.finditer(pattern, text, re.IGNORECASE)
        for match in matches:
            entity = match.group().strip()
            if len(entity) >= 3 and entity not in [e[0] for e in entities]:
                entities.append((entity, 'DISEASE'))
    
    # Remove duplicates and limit to reasonable number
    seen = set()
    unique_entities = []
    for entity_text, entity_type in entities:
        key = (entity_text.lower(), entity_type)
        if key not in seen:
            seen.add(key)
            unique_entities.append((entity_text, entity_type))
    
    return unique_entities[:20]  # Limit to 20 entities per sentence

