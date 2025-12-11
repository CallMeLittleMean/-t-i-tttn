"""Test normalizer module functionality.

This script contains unit tests for text normalization functions.
Run with: python -m pytest tests/test_normalizer.py
"""

import pytest
from processor.normalizer import (
    remove_extra_whitespace,
    normalize_punctuation,
    normalize_vietnamese,
    normalize_text
)


def test_remove_extra_whitespace():
    test_cases = [
        (
            "  Nhiều    khoảng   trắng  \n\n\tTab và dòng trống  ",
            "Nhiều khoảng trắng\nTab và dòng trống"
        ),
        (
            "Line1\n  Line2  \n\n\n  Line3",
            "Line1\nLine2\nLine3"
        ),
    ]
    
    for input_text, expected in test_cases:
        assert remove_extra_whitespace(input_text) == expected


def test_normalize_punctuation():
    test_cases = [
        (
            "Dấu câu   !  ? Và dấu chấm...",
            "Dấu câu! ? Và dấu chấm..."
        ),
        (
            'Dấu "ngoặc kép" và \'đơn\'',
            'Dấu "ngoặc kép" và \'đơn\''
        ),
        (
            "Giá: 15.000₫,giảm 20%!",
            "Giá: 15.000 đồng, giảm 20%!"
        ),
    ]
    
    for input_text, expected in test_cases:
        assert normalize_punctuation(input_text) == expected


def test_normalize_vietnamese():
    test_cases = [
        ("òa", "oà"),
        ("úy", "uý"),
        ("hoà", "hoà"),  # Already normalized
    ]
    
    for input_text, expected in test_cases:
        assert normalize_vietnamese(input_text) == expected


def test_normalize_text():
    test_cases = [
        (
            "  THUỐC   điều trị... \n\n Với giá: 15.000₫ !",
            "thuốc điều trị...\nvới giá: 15.000 đồng!"
        ),
        (
            "Dùng thuốc Với liều 2² viên/ngày",
            "dùng thuốc với liều 2 viên/ngày"
        ),
    ]
    
    for input_text, expected in test_cases:
        assert normalize_text(input_text) == expected


if __name__ == "__main__":
    pytest.main([__file__])