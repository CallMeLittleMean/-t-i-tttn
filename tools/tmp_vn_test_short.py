from pathlib import Path
from processor.vncorenlp_extractor import VNCoreNLPExtractor, load_dictionary

def main():
    p = Path('data/sentences/trungtamthuoc.com/Vitamin_và_khoáng_chất_bổ_sung_giúp_tăng_cường_sức_đề_kháng_11_2025.txt')
    if not p.exists():
        print('Sample file not found:', p)
        return
    text = p.read_text(encoding='utf-8')[:2000]
    extr = VNCoreNLPExtractor()
    print('VNCoreNLP annotator active:', extr.annotator is not None)
    drug_dict = load_dictionary('data/dicts/drugs.txt')
    disease_dict = load_dictionary('data/dicts/diseases.txt')
    ents = extr.extract(text, drug_dict=drug_dict, disease_dict=disease_dict)
    print('Found', len(ents), 'entities')
    for e in ents:
        print(e)
    extr.close()

if __name__ == '__main__':
    main()
