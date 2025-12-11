import sys
from pathlib import Path
REPO_ROOT = str(Path(__file__).resolve().parents[1])
if REPO_ROOT not in sys.path:
    sys.path.insert(0, REPO_ROOT)
from processor.vncorenlp_extractor import VNCoreNLPExtractor, load_dictionary
import glob

domain = 'bachmai.gov.vn'
pattern = f"data/clean_text/**/{domain}/*.txt"
files = glob.glob(pattern, recursive=True)
if not files:
    print('No files found for', domain)
    exit(0)
fn = files[0]
print('Using file:', fn)
text = Path(fn).read_text(encoding='utf-8')
short = text[:2000]
print('Text length:', len(text), 'Using sample length:', len(short))

drug_dict = load_dictionary('data/dicts/drugs.txt')
disease_dict = load_dictionary('data/dicts/diseases.txt')

extr = VNCoreNLPExtractor()
ents = extr.extract(short, drug_dict=drug_dict, disease_dict=disease_dict)
print('Entities found:', len(ents))
for e in ents:
    print(e)
extr.close()
