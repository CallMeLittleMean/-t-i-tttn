from vncorenlp import VnCoreNLP
from pathlib import Path
jar=r'D:\chuyên ngành\github\KLTN\models\VnCoreNLP-1.2\VnCoreNLP-1.1.1.jar'
try:
    a=VnCoreNLP(jar, annotators='wseg,pos,ner', max_heap_size='-Xmx1g')
    text=Path('data/clean_text/bachmai.gov.vn/Bệnh_viện_Bạch_Mai_-_Đại_học_Sydney__Hợp_tác_bền_chặt_trong_đào_tạo_và_nghiên_cứ.txt').read_text(encoding='utf-8')[:800]
    ann=a.annotate(text)
    print('TYPE:', type(ann))
    if isinstance(ann, dict):
        print('keys:', list(ann.keys()))
        sents=ann.get('sentences')
        print('sentences type:', type(sents))
        if isinstance(sents, list) and sents:
            print('first sentence type:', type(sents[0]))
            print('first sentence repr (truncated):', repr(sents[0])[:2000])
    elif isinstance(ann, list):
        print('len list:', len(ann))
        print('first element type:', type(ann[0]))
        try:
            print('first element sample (truncated):', repr(ann[0][:5])[:2000])
        except Exception as e:
            print('could not slice first element:', e)
    else:
        print('unknown structure, repr:', repr(ann)[:1000])
    a.close()
except Exception as e:
    print('ERROR', e)
    try:
        a.close()
    except:
        pass
