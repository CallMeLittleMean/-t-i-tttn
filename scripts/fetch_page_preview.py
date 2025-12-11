import requests
from bs4 import BeautifulSoup

url = 'https://trungtamthuoc.com/hoat-chat/acetazolamide'
print('Fetching', url)
resp = requests.get(url, timeout=15)
resp.encoding = resp.apparent_encoding
html = resp.text
soup = BeautifulSoup(html, 'html.parser')

# Print title
print('\nTitle:', soup.title.string if soup.title else 'N/A')

# Print top-level container ids/classes frequencies
candidates = {}
for tag in soup.find_all(['div','article','main','section']):
    cls = tag.get('class')
    idn = tag.get('id')
    key = None
    if idn:
        key = f"#{idn}"
    elif cls:
        key = '.' + '.'.join(cls)
    if key:
        candidates[key] = candidates.get(key, 0) + 1

print('\nTop candidate containers (id/class) with counts:')
for k,v in sorted(candidates.items(), key=lambda x: -x[1])[:20]:
    print(k, v)

# Show a few typical article selectors content sample
possible = ['article', 'div.content', 'div.post-content', 'div.entry-content', 'div#main', 'div.container']
print('\nChecking sample selectors:')
for sel in possible:
    node = soup.select_one(sel)
    print(sel, '->', 'FOUND' if node else 'not found')
    if node and sel in ['article','div.content','div.post-content','div.entry-content']:
        text = node.get_text(separator=' ', strip=True)[:200]
        print('  sample:', text)

# Print some link patterns
links = [a.get('href') for a in soup.find_all('a', href=True)]
print('\nTotal links on page:', len(links))
# show some unique path prefixes
paths = {}
from urllib.parse import urlparse
for href in links[:200]:
    try:
        p = urlparse(href)
        path = p.path
        if path:
            prefix = '/'.join(path.split('/')[:3])
            paths[prefix] = paths.get(prefix, 0) + 1
    except Exception:
        pass
print('\nTop path prefixes:')
for k,v in sorted(paths.items(), key=lambda x:-x[1])[:20]:
    print(k, v)
