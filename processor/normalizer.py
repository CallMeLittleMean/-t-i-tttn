"""Normalize Vietnamese text.

This module provides functions to normalize Vietnamese text by:
1. Converting to lowercase
2. Normalizing whitespace
3. Normalizing punctuation marks
4. Other text cleaning operations

Usage:
    from processor.normalizer import normalize_text
    normalized = normalize_text("Input text...")
"""

import re
import unicodedata


def remove_extra_whitespace(text: str) -> str:
    """Remove redundant whitespace, including:
    - Multiple spaces
    - Spaces at start/end of lines
    - Empty lines
    - Convert tabs to spaces
    """
    # Replace tabs with spaces
    text = text.replace("\t", " ")
    
    # Remove multiple spaces
    text = re.sub(r" +", " ", text)
    
    # Remove spaces at start/end of each line
    lines = [line.strip() for line in text.splitlines()]
    
    # Remove empty lines
    lines = [line for line in lines if line]
    
    return "\n".join(lines)


def normalize_punctuation(text: str) -> str:
    """Normalize various punctuation marks:
    - Remove spaces before punctuation
    - Add space after punctuation if followed by word
    - Normalize quotes, dashes
    - Handle Vietnamese-specific cases
    """
    # Replace multiple dots with ellipsis
    text = re.sub(r'\.{3,}', '...', text)
    
    # Remove space before punctuation
    text = re.sub(r'\s+([,.!?:;)])', r'\1', text)
    
    # Add space after comma / colon / ! ? ; when directly followed by a non-space
    text = re.sub(r'([,!?:;])([^\s])', r'\1 \2', text)

    # Add space after a dot only when it's not part of an ellipsis and not followed by a digit
    # This avoids turning 15.000 into 15. 000 and preserves ellipses
    text = re.sub(r'\.(?=[^\s\d\.])', '. ', text)

    # Normalize quotes
    text = re.sub(r'[\"""]', '"', text)
    text = re.sub(r'[\']', "'", text)
    
    # Normalize dashes
    text = re.sub(r'--+', '—', text)
    
    # Handle specific Vietnamese punctuation
    # Remove superscript ² (e.g., '2²' -> '2')
    text = text.replace('²', '')
    text = text.replace('₫', ' đồng')
    
    return text


def normalize_vietnamese(text: str) -> str:
    """Normalize Vietnamese text:
    - Convert to NFC form
    - Handle specific Vietnamese characters
    """
    # Convert to NFC form (standard Vietnamese encoding)
    text = unicodedata.normalize('NFC', text)
    
    # Replace common non-standard Vietnamese characters
    replacements = {
        'òa': 'oà', 'óa': 'oá', 'ỏa': 'oả', 'õa': 'oã', 'ọa': 'oạ',
        'òe': 'oè', 'óe': 'oé', 'ỏe': 'oẻ', 'õe': 'oẽ', 'ọe': 'oẹ',
        'ùy': 'uỳ', 'úy': 'uý', 'ủy': 'uỷ', 'ũy': 'uỹ', 'ụy': 'uỵ',
    }
    for old, new in replacements.items():
        text = text.replace(old, new)
    
    return text


def normalize_text(text: str) -> str:
    """Main function to normalize text by applying all normalizations:
    1. Convert to lowercase
    2. Normalize Vietnamese characters
    3. Remove extra whitespace
    4. Normalize punctuation
    """
    # Convert to lowercase
    text = text.lower()
    
    # Normalize Vietnamese characters
    text = normalize_vietnamese(text)
    
    # Remove extra whitespace
    text = remove_extra_whitespace(text)
    
    # Normalize punctuation
    text = normalize_punctuation(text)
    
    return text


if __name__ == "__main__":
    # Simple test
    test_text = """
    Đây   là một   câu thử  nghiệm...
    
    Với nhiều  khoảng trắng    thừa!!!
    Và chữ HOA, chữ thường.
    """
    
    normalized = normalize_text(test_text)
    print("Original:")
    print(test_text)
    print("\nNormalized:")
    print(normalized)
