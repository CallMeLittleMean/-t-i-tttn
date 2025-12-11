"""
tools/run_vncorenlp_test.py

Run a quick VNCoreNLP extractor test against the sample file in
`data/sentences/trungtamthuoc.com/` and print results.

This script is safe: if VNCoreNLP jar or Java is missing it will fall back to
underthesea + dictionary matching.
"""
from processor.vncorenlp_extractor import VNCoreNLPExtractor, load_dictionary
from pathlib import Path
import json


def main():
    jar_path = None  # None => default models/VnCoreNLP.jar
    extr = VNCoreNLPExtractor(jar_path=jar_path)

    drug_dict = load_dictionary('data/dicts/drugs.txt')
    disease_dict = load_dictionary('data/dicts/diseases.txt')

    sample = Path('data/sentences/trungtamthuoc.com/Vitamin_và_khoáng_chất_bổ_sung_giúp_tăng_cường_sức_đề_kháng_11_2025.txt')
    if not sample.exists():
        print('Sample file not found:', sample)
        return

    text = sample.read_text(encoding='utf-8')
    ents = extr.extract(text, drug_dict=drug_dict, disease_dict=disease_dict)

    out = {
        'found': len(ents),
        'entities': ents[:200]
    }
    print(json.dumps(out, ensure_ascii=False, indent=2))

    extr.close()


if __name__ == '__main__':
    main()
