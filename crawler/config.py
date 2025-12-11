# crawler/config.py

MEDICAL_KEYWORDS = [
    "thuoc", "benh", "trieu-chung", "dieu-tri",
    "hoat-chat", "duoc", "y-te", "suc-khoe"
]

MAX_DEPTH = 2
MAX_PAGES = 80
SIMILARITY_THRESHOLD = 0.9

BASE_SAVE_FOLDER = "Data/html_raw"
CLEAN_SAVE_FOLDER = "Data/clean_text"
TEXT_SAVE_FOLDER = "Data/text_raw"
