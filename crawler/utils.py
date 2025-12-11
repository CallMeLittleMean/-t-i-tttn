# crawler/utils.py

import re
import hashlib
import chardet
from urllib.parse import urlparse
import unicodedata


def detect_encoding(content_bytes):
    result = chardet.detect(content_bytes)
    return result["encoding"] or "utf-8"


def is_medical_link(url, medical_keywords):
    return any(keyword in url.lower() for keyword in medical_keywords)


def is_same_domain(url, base_domain):
    return urlparse(url).netloc == base_domain


def sanitize_filename(name):
    """
    Giữ nguyên chữ cái tiếng Việt có dấu, loại bỏ ký tự không hợp lệ trong tên file.
    """
    # Chuẩn hóa Unicode dạng NFC để tránh lỗi khi lưu tiếng Việt
    name = unicodedata.normalize("NFC", name)

    # Xóa hoặc thay thế các ký tự không hợp lệ trong tên file
    name = re.sub(r'[<>:"/\\|?*]', "_", name)

    # Xóa khoảng trắng ở đầu/cuối và thay khoảng trắng giữa bằng dấu gạch dưới
    name = name.strip().replace(" ", "_")

    # Giới hạn độ dài tên file (100 ký tự)
    if len(name) > 100:
        name = name[:100]

    return name + ".html"


def hash_content(text):
    return hashlib.sha256(text.encode("utf-8", errors="ignore")).hexdigest()
