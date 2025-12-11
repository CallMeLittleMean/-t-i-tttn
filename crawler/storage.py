# crawler/storage.py
import os
import csv
from typing import Optional

saved_files = 0


def save_all(content, clean_html, clean_text, domain, filename, url, depth, csv_writer, status, batch_id: int = None, save_to_db: Optional[bool] = True):
    """
    Lưu văn bản sạch (.txt) vào thư mục data/clean_text/<domain>/.
    Không lưu HTML.
    """
    global saved_files

    # Tạo thư mục clean_text/<domain>
    folder_clean_text = os.path.join("data", "clean_text", domain)
    os.makedirs(folder_clean_text, exist_ok=True)

    # Đặt tên file .txt
    txt_filename = filename.replace(".html", ".txt")
    file_path = os.path.join(folder_clean_text, txt_filename)

    # Lưu file nếu là dữ liệu hợp lệ
    if status == "saved":
        with open(file_path, "w", encoding="utf-8") as f:
            f.write(clean_text)
        saved_files += 1
        print(f"💾 Đã lưu file TXT: {file_path}")
    else:
        print(f"⚠️ Bỏ qua ({status}): {filename}")

    # Compute text_hash if possible (optional) and write CSV
    text_hash = None
    try:
        from crawler.utils import hash_content
        text_hash = hash_content(clean_text or "")
    except Exception:
        text_hash = ''

    csv_writer.writerow({
        'URL': url,
        'FileName': txt_filename,
        'Depth': depth,
        'Status': status,
        'ContentHash': text_hash or ''  # Optional field
    })

    # Thử lưu vào PostgreSQL nếu có cấu hình và yêu cầu
    if save_to_db:
        try:
            # Import động để tránh lỗi khi dependency chưa cài
            from db import update_article_result
            # Ensure we pass title and non-null clean_text/text_hash to avoid NULLs in DB
            try:
                title = None
                # derive title from filename fallback if possible
                if txt_filename:
                    title = txt_filename.replace('.txt', '')
                # pass empty string rather than None for clean_text to avoid NULL
                safe_clean_text = (clean_text or "")
                ok = update_article_result(batch_id=batch_id, url=url, status=('CRAWL_SUCCESS' if status == 'saved' else status), http_status=(200 if status == 'saved' else None), raw_html=(content or None), clean_text=safe_clean_text, text_hash=(text_hash or None), error_message=(None), title=title)
            except Exception:
                ok = False
            if ok:
                print(f"💾 Đã lưu meta vào PostgreSQL: {url}")
            else:
                print(f"⚠️ Không thể lưu meta vào PostgreSQL cho: {url}")
        except Exception as e:
            # In traceback chi tiết để debug (không raise để pipeline crawl không bị dừng)
            try:
                import traceback
                traceback.print_exc()
            except Exception:
                pass
            print(f"⚠️ Bỏ qua lưu vào DB (không khả dụng): {e}")
