import os
import re
from processor.tokenizer import tokenize_text
from processor.keyword_extractor import extract_keywords

class TextCleaner:
    """
    Lớp chịu trách nhiệm làm sạch văn bản, tách từ, trích xuất từ khóa
    và lưu kết quả vào thư mục đầu ra.
    """

    def __init__(self, input_folder, output_folder):
        self.input_folder = input_folder
        self.output_folder = output_folder
        os.makedirs(self.output_folder, exist_ok=True)

    def clean_text(self, text: str) -> str:
        """Làm sạch văn bản: bỏ HTML tag, ký tự đặc biệt, khoảng trắng thừa"""
        text = re.sub(r"<[^>]+>", " ", text)               # Xóa thẻ HTML còn sót
        text = re.sub(r"http\S+", "", text)                # Xóa URL
        text = re.sub(r"[^0-9a-zA-ZÀ-ỹ\s.,!?-]", " ", text)  # Giữ lại ký tự tiếng Việt và dấu cơ bản
        text = re.sub(r"\s+", " ", text).strip()           # Gom khoảng trắng
        return text

    def process_file(self, input_path: str, output_path: str):
        """Xử lý 1 file duy nhất"""
        with open(input_path, "r", encoding="utf-8") as f:
            raw_text = f.read()

        clean = self.clean_text(raw_text)
        tokens = tokenize_text(clean)
        keywords = extract_keywords(clean)

        with open(output_path, "w", encoding="utf-8") as f:
            f.write("=== CLEAN TEXT ===\n")
            f.write(clean + "\n\n")

            f.write("=== TOKENS ===\n")
            f.write(" ".join(tokens) + "\n\n")

            f.write("=== KEYWORDS ===\n")
            f.write(", ".join(keywords) + "\n")

        print(f"✅ Xử lý xong: {os.path.basename(input_path)}")

    def process_all(self):
        """Xử lý tất cả các file trong input_folder, kể cả trong thư mục con (tên domain)"""
        for root, _, files in os.walk(self.input_folder):
            # Giữ lại cấu trúc thư mục domain
            relative_path = os.path.relpath(root, self.input_folder)
            output_subfolder = os.path.join(self.output_folder, relative_path)
            os.makedirs(output_subfolder, exist_ok=True)

            for filename in files:
                if not filename.endswith(".txt"):
                    continue
                input_path = os.path.join(root, filename)
                output_path = os.path.join(output_subfolder, filename.replace(".txt", "_processed.txt"))
                self.process_file(input_path, output_path)
