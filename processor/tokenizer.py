# processor/tokenizer.py

from underthesea import sent_tokenize, word_tokenize


def tokenize_text(text):
    sentences = sent_tokenize(text)
    tokens = []
    for sentence in sentences:
        words = word_tokenize(sentence)
        tokens.extend(words)
    return tokens
