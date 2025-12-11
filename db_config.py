# db_config.py
"""Cấu hình kết nối DB.

Giữ giá trị mặc định nhưng cho phép override bằng biến môi trường
ví dụ: setx DB_USER "postgres" (PowerShell/Windows) hoặc dùng .env
"""
import os

# Nếu file .env tồn tại, load nó (python-dotenv đã có trong requirements)
try:
	from dotenv import load_dotenv

	# load .env ở root project nếu có
	load_dotenv()
except Exception:
	# Nếu python-dotenv không cài hoặc lỗi, tiếp tục dùng env hiện tại
	pass

DB_NAME = os.getenv("DB_NAME", "medical_data")
DB_USER = os.getenv("DB_USER", "your_user")
DB_PASS = os.getenv("DB_PASS", "your_password")
DB_HOST = os.getenv("DB_HOST", "localhost")
DB_PORT = os.getenv("DB_PORT", "5432")

# Connection URL convenience (psycopg2 can use parameters directly)
DATABASE_URL = os.getenv(
	"DATABASE_URL",
	f"postgresql://{DB_USER}:{DB_PASS}@{DB_HOST}:{DB_PORT}/{DB_NAME}",
)