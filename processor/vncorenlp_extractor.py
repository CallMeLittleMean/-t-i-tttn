"""
processor/vncorenlp_extractor.py

Wrapper to extract entities (DISEASE, DRUG) using VNCoreNLP with a safe
fallback to underthesea + dictionary matching when VNCoreNLP or Java jar is
not available. Also includes helper to insert entities into PostgreSQL using
the project's `db.get_conn()` helper.

Usage:
  - Download VNCoreNLP jar (e.g. VNCoreNLP-1.1.1.jar) and place it under
    project root `models/` (or pass path to the constructor).
  - Ensure Java (JRE) is installed and available on PATH.
  - You can also provide small dictionary files for drugs/diseases to improve
    recall (one term per line, placed in `data/dicts/`).
"""
from typing import List, Dict, Optional, Tuple
import os
import unicodedata
import re
import subprocess
from db import get_conn

# Try to import VNCoreNLP, but be resilient if not available or jar missing.
try:
    from vncorenlp import VnCoreNLP
    _HAS_VNCORE = True
except Exception:
    VnCoreNLP = None
    _HAS_VNCORE = False

# Fallback to underthesea if VNCoreNLP not usable
try:
    from underthesea import ner as ut_ner
    _HAS_UT = True
except Exception:
    ut_ner = None
    _HAS_UT = False


def normalize_text(s: str) -> str:
    s = s.strip()
    s = unicodedata.normalize('NFC', s)
    return s


def load_dictionary(path: str) -> set:
    items = set()
    try:
        with open(path, 'r', encoding='utf-8') as f:
            for line in f:
                t = line.strip()
                if t:
                    items.add(t.lower())
    except FileNotFoundError:
        pass
    return items


def _find_dict_path(preferred: str, fallback: str) -> str:
    """Return preferred path if exists, otherwise fallback."""
    if os.path.exists(preferred):
        return preferred
    return fallback


def regex_find_terms(text: str, term_set: set) -> List[Tuple[int, int, str]]:
    """Naive dictionary scan - returns list of (start, end, matched_text).
    Longer terms are matched first to reduce partial overlaps.
    """
    lower = text.lower()
    found = []
    for term in sorted(term_set, key=len, reverse=True):
        start = 0
        while True:
            idx = lower.find(term, start)
            if idx == -1:
                break
            found.append((idx, idx + len(term), text[idx:idx+len(term)]))
            start = idx + len(term)
    return found


def _clean_entity_text(s: str) -> Optional[str]:
    """Normalize and lightly clean extracted entity text.
    Returns cleaned string or None if it should be discarded.
    """
    if not s:
        return None
    # normalize whitespace and remove surrounding punctuation/quotes
    s = s.strip()
    # remove common surrounding punctuation and quotes
    s = s.strip(' \t\n\r"\'“”‘’«»()[]{}:;,./\\')
    # collapse spaces
    s = re.sub(r'\s+', ' ', s)
    if not s:
        return None
    # drop purely numeric/date tokens like 06/11/2025 or 2025-11-08
    if re.fullmatch(r'[\d\-/:.]+', s):
        return None
    # drop tokens that are only punctuation
    if re.fullmatch(r'[^\w\d]+', s):
        return None
    # require at least two letters (avoid single-letter noise)
    if len(s) < 2:
        return None
    # require at least one Unicode letter
    if not re.search(r'[^\W\d_]', s):
        return None
    return s


class VNCoreNLPExtractor:
    def __init__(self, jar_path: Optional[str] = None, max_heap_size: str = "-Xmx1g"):
        """Try to initialize VNCoreNLP annotator. If not possible, annotator is None
        and extractor will use fallbacks.

        jar_path: path to VNCoreNLP jar. Default: 'models/VnCoreNLP.jar'
        """
        self.annotator = None
        # If jar_path not provided, try to discover a VnCoreNLP jar under models/
        if jar_path is None:
            models_dir = os.path.join(os.getcwd(), 'models')
            jar_path = None
            if os.path.isdir(models_dir):
                # search for jar files named VnCoreNLP*.jar or any .jar under models
                for root, _, files in os.walk(models_dir):
                    for fname in files:
                        if fname.lower().endswith('.jar') and 'vncorenlp' in fname.lower():
                            jar_path = os.path.join(root, fname)
                            break
                    if jar_path:
                        break
                # fallback: pick first .jar if no vncorenlp-named jar found
                if jar_path is None:
                    for root, _, files in os.walk(models_dir):
                        for fname in files:
                            if fname.lower().endswith('.jar'):
                                jar_path = os.path.join(root, fname)
                                break
                        if jar_path:
                            break
        self.jar_path = jar_path
        # quick Java availability check to show helpful message early
        self.java_ok = False
        try:
            p = subprocess.run(["java", "-version"], capture_output=True, text=True)
            # java -version prints to stderr usually
            if p.returncode == 0 or p.stderr:
                self.java_ok = True
                print(f"[VNCoreNLPExtractor] java -version: {p.stderr.splitlines()[0] if p.stderr else p.stdout.splitlines()[0]}")
        except FileNotFoundError:
            print("[VNCoreNLPExtractor] Java not found on PATH. VNCoreNLP will not be available.")
        except Exception as ex:
            print(f"[VNCoreNLPExtractor] Error checking java version: {ex}")

        # Attempt to start the annotator. Try a few heap sizes and, if available, try other jars
        tried = []
        if _HAS_VNCORE and jar_path and os.path.exists(jar_path) and self.java_ok:
            heap_choices = ["-Xmx2g", max_heap_size or "-Xmx1g"]
            # prefer provided jar first, but search for alternatives in models/ as well
            jar_candidates = [jar_path]
            models_dir = os.path.join(os.getcwd(), 'models')
            if os.path.isdir(models_dir):
                for root, _, files in os.walk(models_dir):
                    for fname in files:
                        if fname.lower().endswith('.jar') and os.path.join(root, fname) not in jar_candidates:
                            jar_candidates.append(os.path.join(root, fname))

            for jpath in jar_candidates:
                for heap in heap_choices:
                    if not os.path.exists(jpath):
                        continue
                    try:
                        print(f"[VNCoreNLPExtractor] Trying to start VNCoreNLP jar={jpath} heap={heap}")
                        self.annotator = VnCoreNLP(jpath, annotators="wseg,pos,ner", max_heap_size=heap)
                        print(f"[VNCoreNLPExtractor] VNCoreNLP annotator started with jar={jpath} heap={heap}")
                        self.jar_path = jpath
                        tried.append((jpath, heap, 'ok'))
                        break
                    except Exception as e:
                        # print richer diagnostic information to help debugging
                        tried.append((jpath, heap, repr(e)))
                        print(f"[VNCoreNLPExtractor] Failed to start with jar={jpath} heap={heap}: {repr(e)}")
                        # continue to next heap/jar
                if self.annotator:
                    break
            if not self.annotator:
                print("[VNCoreNLPExtractor] All attempts to start VNCoreNLP failed. Tried:")
                for t in tried:
                    print(f"  jar={t[0]} heap={t[1]} result={t[2]}")
                self.annotator = None
        else:
            if not _HAS_VNCORE:
                print("[VNCoreNLPExtractor] vncorenlp Python package is not installed.")
            elif not jar_path or not os.path.exists(jar_path):
                print(f"[VNCoreNLPExtractor] VNCoreNLP jar not found at: {jar_path}")
            elif not self.java_ok:
                print("[VNCoreNLPExtractor] Java unavailable; cannot start VNCoreNLP.")
        # If annotator is None, we'll avoid calling underthesea on very large texts to prevent hangs
        self._underthesea_max_len = 5000  # characters threshold to allow underthesea

    def close(self):
        try:
            if self.annotator:
                self.annotator.close()
        except Exception:
            pass

    def extract(self, text: str, drug_dict: Optional[set] = None, disease_dict: Optional[set] = None) -> List[Dict]:
        """Return list of entity dicts: entity_text, entity_type, start_char, end_char,
        normalized_text, source_model, confidence
        """
        text = normalize_text(text)
        ents: List[Dict] = []

        # 1) VNCoreNLP path
        if self.annotator:
            try:
                # The python wrapper provides annotate() which returns nested lists.
                ann = self.annotator.annotate(text)
                # ann: a structure of sentences; each sentence token has 'form' and 'ner' keys in JSON-like dicts
                # We'll attempt to parse common shapes robustly.
                # If ann is a dict with 'sentences', iterate those.
                tokens_with_tags = []
                if isinstance(ann, dict) and 'sentences' in ann:
                    for sent in ann['sentences']:
                        for tok in sent.get('tokens', []) or []:
                            # tok may be a dict or a list/tuple depending on wrapper/version
                            if isinstance(tok, (list, tuple)):
                                form = tok[0] if len(tok) > 0 else None
                                ner = tok[1] if len(tok) > 1 else None
                            elif isinstance(tok, dict):
                                form = tok.get('form') or tok.get('word') or tok.get('text')
                                ner = tok.get('ner')
                            else:
                                # unknown token shape
                                continue
                            tokens_with_tags.append((form, ner))
                elif isinstance(ann, list):
                    # some wrappers return list[list[tuple]] or list[list[dict]]
                    for sent in ann:
                        for item in sent:
                            if isinstance(item, tuple) and len(item) >= 2:
                                tokens_with_tags.append((item[0], item[1]))
                            elif isinstance(item, dict):
                                form = item.get('word') or item.get('form') or item.get('text')
                                ner = item.get('ner')
                                tokens_with_tags.append((form, ner))

                # merge consecutive tokens with same non-O tag
                merged = []
                cur_tokens = []
                cur_tag = None
                for tok, tag in tokens_with_tags:
                    if not tag or tag == 'O':
                        if cur_tokens:
                            merged.append((' '.join(cur_tokens), cur_tag))
                            cur_tokens = []
                            cur_tag = None
                        continue
                    if cur_tag is None or tag == cur_tag:
                        cur_tokens.append(tok)
                        cur_tag = tag
                    else:
                        merged.append((' '.join(cur_tokens), cur_tag))
                        cur_tokens = [tok]
                        cur_tag = tag
                if cur_tokens:
                    merged.append((' '.join(cur_tokens), cur_tag))

                # Map common VNCoreNLP tags to our target types (DRUG, DISEASE).
                for ent_text, tag in merged:
                    ent_type = None
                    if tag is None:
                        ent_type = None
                    else:
                        t = tag.upper()
                        if t in ('DRUG', 'MED', 'CHEMICAL') or 'DRUG' in t or 'MED' in t or 'CHEM' in t:
                            ent_type = 'DRUG'
                        elif 'DISEASE' in t or 'SYMPTOM' in t or 'BỆNH' in t:
                            ent_type = 'DISEASE'
                        else:
                            ent_type = None

                    # Only keep DRUG or DISEASE from VNCoreNLP outputs (avoid POS-level noise)
                    if ent_type is None:
                        continue
                    cleaned = _clean_entity_text(ent_text)
                    if not cleaned:
                        continue
                    ents.append({
                        'entity_text': cleaned,
                        'entity_type': ent_type,
                        'start_char': None,
                        'end_char': None,
                        'normalized_text': cleaned.lower(),
                        'source_model': 'vncorenlp',
                        'confidence': None
                    })
            except Exception as e:
                print(f"[VNCoreNLPExtractor] error during VNCoreNLP extraction: {e}")

        # 2) Fallback: underthesea NER if VNCoreNLP not available OR previous steps produced nothing.
        # To avoid heavy computation on long texts, only use underthesea for shorter texts.
        if (not ents) and _HAS_UT and ut_ner is not None:
            if len(text) > self._underthesea_max_len:
                # skip underthesea on very long texts to avoid performance issues
                print(f"[VNCoreNLPExtractor] Skipping underthesea for long text (len={len(text)}) to avoid slowdown")
                ut_output = []
            else:
                try:
                    ut_output = ut_ner(text)
                except Exception as e:
                    print(f"[VNCoreNLPExtractor] underthesea fallback error: {e}")
                    ut_output = []

            # parse ut_output if any
            if ut_output:
                try:
                    merged = []
                    cur_tokens = []
                    cur_tag = None
                    for item in ut_output:
                        # underthesea may return (token, tag) or a slightly different format
                        if isinstance(item, (list, tuple)) and len(item) >= 2:
                            token, tag = item[0], item[1]
                        elif isinstance(item, dict):
                            token = item.get('word') or item.get('text')
                            tag = item.get('tag') or item.get('ner')
                        else:
                            # unknown format
                            continue

                        if tag == 'O':
                            if cur_tokens:
                                merged.append((' '.join(cur_tokens), cur_tag))
                                cur_tokens = []
                                cur_tag = None
                            continue
                        if cur_tag is None or tag == cur_tag:
                            cur_tokens.append(token)
                            cur_tag = tag
                        else:
                            merged.append((' '.join(cur_tokens), cur_tag))
                            cur_tokens = [token]
                            cur_tag = tag
                    if cur_tokens:
                        merged.append((' '.join(cur_tokens), cur_tag))

                    for ent_text, tag in merged:
                        # Accept only tags that clearly indicate DRUG or DISEASE to avoid POS noise
                        ent_type = None
                        if tag:
                            tt = tag.upper()
                            if tt in ('DRUG', 'MED') or 'DRUG' in tt or 'MED' in tt or 'CHEM' in tt:
                                ent_type = 'DRUG'
                            elif tt in ('DISEASE', 'SYMPTOM') or 'DISEASE' in tt or 'SYMPTOM' in tt:
                                ent_type = 'DISEASE'
                        if ent_type is None:
                            # skip noisy POS tags like N, V, NP, CH, etc.
                            continue
                        cleaned = _clean_entity_text(ent_text)
                        if not cleaned:
                            continue
                        ents.append({
                            'entity_text': cleaned,
                            'entity_type': ent_type,
                            'start_char': None,
                            'end_char': None,
                            'normalized_text': cleaned.lower(),
                            'source_model': 'underthesea',
                            'confidence': None
                        })
                except Exception as e:
                    print(f"[VNCoreNLPExtractor] Error parsing underthesea output: {e}")

        # 3) Dictionary/regex matching to boost DRUG/DISEASE hits
        if drug_dict:
            for s, e, found in regex_find_terms(text, drug_dict):
                ents.append({
                    'entity_text': found,
                    'entity_type': 'DRUG',
                    'start_char': s,
                    'end_char': e,
                    'normalized_text': found.lower(),
                    'source_model': 'dict_match',
                    'confidence': 1.0
                })

        if disease_dict:
            for s, e, found in regex_find_terms(text, disease_dict):
                ents.append({
                    'entity_text': found,
                    'entity_type': 'DISEASE',
                    'start_char': s,
                    'end_char': e,
                    'normalized_text': found.lower(),
                    'source_model': 'dict_match',
                    'confidence': 1.0
                })

        # de-duplicate by (normalized_text, type)
        seen = set()
        uniq = []
        for e in ents:
            key = (e['normalized_text'], e['entity_type'])
            if key in seen:
                continue
            seen.add(key)
            uniq.append(e)
        return uniq


def ensure_entities_table(conn):
    sql = open(os.path.join(os.path.dirname(__file__), '..', 'sql', 'create_entities.sql')).read()
    cur = conn.cursor()
    cur.execute(sql)
    conn.commit()
    cur.close()


def insert_entities(article_id: int, entities: List[Dict]) -> bool:
    insert_sql = """
    INSERT INTO entities (article_id, entity_type, entity_text, start_char, end_char, normalized_text, source_model, confidence)
    VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
    """
    conn = None
    try:
        conn = get_conn()
        ensure_entities_table(conn)
        cur = conn.cursor()
        # If article_id is missing, skip inserting entities (avoid rows with only article_id NULL)
        if not article_id:
            return False

        for e in entities:
            # basic validation: must have entity_text or normalized_text
            ent_text = e.get('entity_text') or e.get('normalized_text')
            if not ent_text or not str(ent_text).strip():
                # skip meaningless entity
                continue
            cur.execute(insert_sql, (
                article_id,
                e.get('entity_type'),
                e.get('entity_text'),
                e.get('start_char'),
                e.get('end_char'),
                e.get('normalized_text'),
                e.get('source_model'),
                e.get('confidence')
            ))
        conn.commit()
        cur.close()
        return True
    except Exception as ex:
        if conn:
            conn.rollback()
        print(f"[insert_entities] Error: {ex}")
        return False
    finally:
        if conn:
            conn.close()
