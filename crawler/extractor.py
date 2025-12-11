# crawler/extractor.py
from bs4 import BeautifulSoup
from crawler.utils import hash_content

def get_page_title(html):
    soup = BeautifulSoup(html, "html.parser")
    title = soup.title.string if soup.title else None
    return title.strip()[:80] if title else None

def extract_main_content(soup):
    # Xoá các thành phần không cần thiết
    for tag in soup(["script", "style", "iframe", "noscript", "form", "input", "svg", "link"]):
        tag.decompose()
    for tag in soup.find_all(["header", "footer", "nav", "aside"]):
        tag.decompose()
    for div in soup.find_all("div", class_="ads|advert|banner|popup|cookie|footer|subscribe|comment|social"):
        div.decompose()

    # Ưu tiên <article>
    article = soup.find("article")
    if article:
        text = article.get_text(separator="\n", strip=True)
        if len(text) > 200:
            return text

    # Tìm div có nhiều <p> nhất
    candidate_div = None
    max_p = 0
    for div in soup.find_all("div"):
        p_count = len(div.find_all("p"))
        if p_count > max_p:
            max_p = p_count
            candidate_div = div
    if candidate_div and max_p > 2:
        text = candidate_div.get_text(separator="\n", strip=True)
        if len(text) > 200:
            return text

    # Fallback: nối tất cả <p>
    paragraphs = soup.find_all("p")
    text = "\n".join(p.get_text(strip=True) for p in paragraphs if len(p.get_text(strip=True)) > 30)
    return text.strip()

def clean_and_extract(html):
    soup = BeautifulSoup(html, "html.parser")
    title = get_page_title(html) or "No Title"
    main_text = extract_main_content(soup)

    clean_html = f"""
    <html lang="vi">
        <head><meta charset="utf-8"/><title>{title}</title></head>
        <body>
            <h1>{title}</h1>
            <article>{main_text.replace('\n', '<br/>')}</article>
        </body>
    </html>
    """

    clean_text = f"{title}\n\n{main_text.strip()}"
    return clean_html, clean_text, main_text, title
