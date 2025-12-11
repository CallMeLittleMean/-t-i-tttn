"""
Run extraction on the sample file using VNCoreNLP extractor with dictionary fallback,
then attempt to insert found entities into the DB (article_id=NULL).
"""
import sys, json
sys.path.insert(0, r'd:/chuyên ngành/github/KLTN')
from processor.vncorenlp_extractor import VNCoreNLPExtractor, load_dictionary, insert_entities
from pathlib import Path

p = Path(r'd:/chuyên ngành/github/KLTN/data/sentences/trungtamthuoc.com/Vitamin_và_khoáng_chất_bổ_sung_giúp_tăng_cường_sức_đề_kháng_11_2025.txt')
if not p.exists():
    print('Sample not found:', p)
    raise SystemExit(1)

text = p.read_text(encoding='utf-8')
print('Loaded sample, len=', len(text))
drug_dict = load_dictionary(r'd:/chuyên ngành/github/KLTN/data/dicts/drugs.txt')
print('Loaded drug dict, items=', len(drug_dict))

extr = VNCoreNLPExtractor()
try:
    ents = extr.extract(text, drug_dict=drug_dict, disease_dict=set())
    print('Found', len(ents), 'entities')
    print(json.dumps(ents[:200], ensure_ascii=False, indent=2))

    # Try to insert into DB with article_id = NULL
    try:
        ok = insert_entities(None, ents)
        print('DB insert returned:', ok)
    except Exception as e:
        print('DB insert raised exception:', repr(e))
finally:
    extr.close()
