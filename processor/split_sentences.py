"""Split long paragraphs into sentences for text files under data/clean_text.

Outputs are written to data/sentences/<domain>/<same_filename>. Each sentence is on its own line.

Usage:
    python processor/split_sentences.py --input data/clean_text --output data/sentences

If underthesea is not available, the script will fallback to a simple regex splitter.
"""
import os
import argparse
from pathlib import Path


import unicodedata
import re

def normalize_sentence(text: str) -> str:
    """Normalize a sentence for comparison:
    - Convert to NFD then NFC form
    - Remove punctuation
    - Convert to lowercase
    - Remove extra whitespace
    - Strip accents
    """
    # Normalize unicode form
    text = unicodedata.normalize('NFC', unicodedata.normalize('NFD', text))
    # Remove punctuation (keep Vietnamese diacritics)
    text = re.sub(r'[^\w\s]|_', ' ', text)
    # Convert to lowercase
    text = text.lower()
    # Replace multiple spaces with single space and strip
    text = ' '.join(text.split())
    return text

def regex_sentence_split(text: str):
    # Very simple fallback splitter: split on ., ?, ! followed by space/newline and capitalize next
    import re
    parts = re.split(r'(?<=[\.\?!])\s+', text)
    parts = [p.strip() for p in parts if p and not p.isspace()]
    return parts


def split_file(path: Path, out_path: Path, use_underthesea=True, overwrite=False):
    # Skip if output exists and overwrite=False
    if out_path.exists() and not overwrite:
        print(f"⏭️ Bỏ qua (đã tồn tại): {out_path}")
        return

    text = path.read_text(encoding="utf-8")
    sentences = None
    if use_underthesea:
        try:
            from underthesea import sent_tokenize

            sentences = sent_tokenize(text)
        except Exception:
            sentences = None
    if sentences is None:
        sentences = regex_sentence_split(text)

    # Ensure output dir exists
    out_path.parent.mkdir(parents=True, exist_ok=True)

    # Process sentences: strip empty and normalize for deduplication
    cleaned = [s.strip() for s in sentences if s and not s.isspace()]
    
    # Keep track of normalized forms to detect duplicates
    seen_normalized = set()
    unique_sentences = []
    
    for sentence in cleaned:
        # Normalize for comparison
        norm = normalize_sentence(sentence)
        if norm in seen_normalized:
            continue
            
        # If unique, keep original form but lowercase it
        seen_normalized.add(norm)
        unique_sentences.append(sentence.lower())

    # Write unique sentences to file
    out_path.write_text("\n".join(unique_sentences), encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description="Split .txt files into sentences (Vietnamese-aware using underthesea if available)")
    parser.add_argument("--input", "-i", default="data/clean_text", help="Input folder containing domain subfolders with .txt files")
    parser.add_argument("--output", "-o", default="data/sentences", help="Output folder to place sentence-split files")
    parser.add_argument("--dry-run", action="store_true", help="Do not write files; just print what would be processed")
    args = parser.parse_args()

    in_root = Path(args.input)
    out_root = Path(args.output)

    if not in_root.exists():
        print(f"Input folder does not exist: {in_root}")
        return

    files_processed = 0
    files_skipped = 0
    
    for domain_dir in in_root.iterdir():
        if not domain_dir.is_dir():
            continue
        for txt in domain_dir.glob("*.txt"):
            rel = txt.relative_to(in_root)
            out_file = out_root / rel
            
            if out_file.exists() and not args.dry_run:
                files_skipped += 1
                print(f"⏭️ Bỏ qua (đã tồn tại): {out_file}")
                continue
                
            files_processed += 1
            print(f"🔄 Đang xử lý: {txt} -> {out_file}")
            if not args.dry_run:
                try:
                    split_file(txt, out_file)
                except Exception as e:
                    print(f"❌ Lỗi xử lý {txt}: {e}")
                    continue
                print(f"✅ Xử lý xong: {out_file.name}")

    print(f"\n📊 Tổng kết:")
    print(f"- Số file đã xử lý: {files_processed}")
    print(f"- Số file bỏ qua: {files_skipped}")
    if files_processed + files_skipped == 0:
        print("⚠️ Không tìm thấy file nào để xử lý")


if __name__ == "__main__":
    main()
