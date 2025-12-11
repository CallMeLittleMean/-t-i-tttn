# main.py
import os
import argparse
import sys
from crawler.crawler import run_crawler
from processor.processor_main import process_all_texts
from processor.split_sentences import main as split_sentences
from processor.normalize_files import main as normalize_files, normalize_folder

# Tagging imports
from processor.vncorenlp_extractor import VNCoreNLPExtractor, load_dictionary, insert_entities, _find_dict_path
from db import get_conn
import glob
from pathlib import Path


def analyze_text_changes(old_text, new_text):
    """Phân tích chi tiết sự thay đổi giữa hai phiên bản văn bản"""
    import difflib
    from collections import Counter
    
    # Tách thành câu để so sánh
    old_sentences = [s.strip() for s in old_text.split('\n') if s.strip()]
    new_sentences = [s.strip() for s in new_text.split('\n') if s.strip()]
    
    # Tạo sequence matcher
    matcher = difflib.SequenceMatcher(None, old_sentences, new_sentences)
    
    changes = {
        'added': [],      # Câu mới thêm vào
        'removed': [],    # Câu bị xóa
        'modified': [],   # Câu bị sửa đổi (old -> new)
    }
    
    # Phân tích các thay đổi
    for tag, i1, i2, j1, j2 in matcher.get_opcodes():
        if tag == 'insert':
            changes['added'].extend(new_sentences[j1:j2])
        elif tag == 'delete':
            changes['removed'].extend(old_sentences[i1:i2])
        elif tag == 'replace':
            for old, new in zip(old_sentences[i1:i2], new_sentences[j1:j2]):
                changes['modified'].append((old, new))
    
    # Thống kê số từ thay đổi
    def count_words(text_list):
        return sum(len(s.split()) for s in text_list)
    
    stats = {
        'added_sentences': len(changes['added']),
        'added_words': count_words(changes['added']),
        'removed_sentences': len(changes['removed']),
        'removed_words': count_words(changes['removed']),
        'modified_sentences': len(changes['modified']),
        'total_sentences_old': len(old_sentences),
        'total_sentences_new': len(new_sentences),
        'total_words_old': count_words(old_sentences),
        'total_words_new': count_words(new_sentences)
    }
    
    return changes, stats

def combine_text_versions(domain, output_dir="data/combined_text"):
    """Kết hợp các phiên bản văn bản từ các lần crawl khác nhau và phân tích thay đổi"""
    import glob
    from pathlib import Path
    
    # Tạo thư mục output
    out_path = Path(output_dir) / domain
    out_path.mkdir(parents=True, exist_ok=True)
    
    # Thu thập tất cả các phiên bản theo ngày
    versions = {}  # filename -> {date -> content}
    for date_dir in glob.glob(f"data/clean_text/*/"):
        date = os.path.basename(os.path.dirname(date_dir))
        domain_dir = os.path.join(date_dir, domain)
        
        if not os.path.exists(domain_dir):
            continue
            
        for txt_file in glob.glob(f"{domain_dir}/*.txt"):
            filename = os.path.basename(txt_file)
            if filename not in versions:
                versions[filename] = {}
            with open(txt_file, 'r', encoding='utf-8') as f:
                versions[filename][date] = f.read()
                
    # Phân tích và kết hợp các phiên bản
    total_changes = {
        'files_changed': 0,
        'total_added': 0,
        'total_removed': 0,
        'total_modified': 0
    }
    
    for filename, date_contents in versions.items():
        dates = sorted(date_contents.keys())
        if len(dates) > 1:
            print(f"\n📄 File: {filename}")
            print(f"📅 Các phiên bản: {', '.join(dates)}")
            
            # So sánh từng cặp phiên bản liên tiếp
            combined = []
            combined.append(f"=== Phiên bản gốc ({dates[0]}) ===\n")
            combined.append(date_contents[dates[0]])
            
            for i in range(1, len(dates)):
                old_date = dates[i-1]
                new_date = dates[i]
                old_content = date_contents[old_date]
                new_content = date_contents[new_date]
                
                # Phân tích thay đổi
                changes, stats = analyze_text_changes(old_content, new_content)
                
                if changes['added'] or changes['removed'] or changes['modified']:
                    total_changes['files_changed'] += 1
                    total_changes['total_added'] += stats['added_sentences']
                    total_changes['total_removed'] += stats['removed_sentences']
                    total_changes['total_modified'] += stats['modified_sentences']
                    
                    # In thống kê cho file này
                    print(f"\n  📊 Thay đổi từ {old_date} → {new_date}:")
                    print(f"    ➕ Thêm: {stats['added_sentences']} câu ({stats['added_words']} từ)")
                    print(f"    ➖ Xóa: {stats['removed_sentences']} câu ({stats['removed_words']} từ)")
                    print(f"    ✏️ Sửa: {stats['modified_sentences']} câu")
                    
                    # Thêm vào nội dung kết hợp
                    combined.append(f"\n=== Thay đổi trong phiên bản {new_date} ===\n")
                    if changes['added']:
                        combined.append("\n➕ Nội dung mới thêm:\n")
                        combined.extend(changes['added'])
                    if changes['removed']:
                        combined.append("\n➖ Nội dung đã xóa:\n")
                        combined.extend(changes['removed'])
                    if changes['modified']:
                        combined.append("\n✏️ Nội dung được sửa đổi:\n")
                        for old, new in changes['modified']:
                            combined.append(f"- Cũ: {old}")
                            combined.append(f"+ Mới: {new}\n")
            
            # Lưu file kết hợp
            out_file = out_path / f"{filename}"
            out_file.write_text('\n'.join(combined), encoding='utf-8')
            print(f"  ✅ Đã lưu file kết hợp: {out_file}")
    
    # In tổng kết thay đổi
    if total_changes['files_changed'] > 0:
        print(f"\n📊 TỔNG KẾT THAY ĐỔI:")
        print(f"- Số file có thay đổi: {total_changes['files_changed']}")
        print(f"- Tổng số câu thêm mới: {total_changes['total_added']}")
        print(f"- Tổng số câu đã xóa: {total_changes['total_removed']}")
        print(f"- Tổng số câu được sửa: {total_changes['total_modified']}")
    else:
        print("\n✨ Không phát hiện thay đổi nào")

def main():
    parser = argparse.ArgumentParser(description='Crawl, process and tag articles (interactive or batch).')
    parser.add_argument('--url', '-u', help='Base URL to crawl (non-interactive).')
    parser.add_argument('--batch-file', '-b', help='Path to a file with one base URL per line to process in batch.')
    parser.add_argument('--use-existing-index', action='store_true', help='Skip crawling; use existing data/raw_html/*_index.csv to tag only.')
    args = parser.parse_args()

    # If running non-interactive with --url or --batch-file, process accordingly
    if args.batch_file or args.url or args.use_existing_index:
        # helper to process a single base_url
        def process_url(base_url, skip_crawl=False):
            print(f"\n=== Processing domain for: {base_url} ===")
            from urllib.parse import urlparse
            domain = urlparse(base_url).netloc
            if not skip_crawl:
                try:
                    run_crawler(base_url)
                except Exception as e:
                    print(f"[main] Error during crawling {base_url}: {e}")
            # After crawl (or when using existing index), attempt to process pending articles
            try:
                # import the script module which exposes fetch_pending/process_pending
                from scripts import process_pending as pending_mod
                print("\n⏳ Processing pending articles for domain (this may take a while)...")
                max_iters = 10
                for i in range(max_iters):
                    rows = pending_mod.fetch_pending(limit=100, domain=domain)
                    if not rows:
                        print("No more pending articles to process.")
                        break
                    print(f"Processing batch {i+1} of pending articles ({len(rows)} items)")
                    try:
                        pending_mod.process_pending(limit=100, domain=domain)
                    except Exception as e:
                        print(f"[main] Error while processing pending batch: {e}")
                        break
                else:
                    print("Reached max pending processing iterations; there may still be items left.")
            except Exception:
                # If the script cannot be imported or fails, continue silently (we still run later steps)
                pass
            # combine versions if any
            try:
                combine_text_versions(domain)
            except Exception as e:
                print(f"[main] Error combining text versions for {domain}: {e}")
            # tagging and insert
            try:
                print("\n🏷️ Đang gán nhãn entities và lưu vào DB...")
                tag_files_for_domain(domain)
                print(f"✅ Hoàn thành gán nhãn cho domain: {domain}")
            except Exception as e:
                print(f"[main] Lỗi khi gán nhãn cho {domain}: {e}")

        # If use_existing_index: iterate over index CSV files to find domains
        if args.use_existing_index and not args.batch_file and not args.url:
            idx_folder = os.path.join('data', 'raw_html')
            if os.path.isdir(idx_folder):
                for fname in os.listdir(idx_folder):
                    if fname.endswith('_index.csv'):
                        domain = fname.replace('_index.csv', '')
                        # we don't have the base URL scheme, but we can form a base like https://{domain}
                        base_url = f"https://{domain}"
                        process_url(base_url, skip_crawl=True)
            else:
                print(f"[main] Không tìm thấy folder index: {idx_folder}")
            # After batch run, still perform NLP steps
            print("\n=== GIAI ĐOẠN 2: XỬ LÝ NGÔN NGỮ ===")
            print("\n2.1. Tách câu và chuẩn hóa văn bản...")
            old_argv = sys.argv
            try:
                sys.argv = [sys.argv[0]]
                split_sentences()
            finally:
                sys.argv = old_argv
            print("\n2.2. Xử lý ngôn ngữ tự nhiên...")
            process_all_texts(input_folder="data/sentences", output_folder="data/processed_text")
            return

        if args.batch_file:
            bf = args.batch_file
            if not os.path.exists(bf):
                print(f"Batch file not found: {bf}")
                sys.exit(1)
            with open(bf, 'r', encoding='utf-8') as fh:
                for line in fh:
                    url = line.strip()
                    if not url:
                        continue
                    process_url(url, skip_crawl=args.use_existing_index)
            # After batch run, perform NLP steps
            print("\n=== GIAI ĐOẠN 2: XỬ LÝ NGÔN NGỮ ===")
            print("\n2.1. Tách câu và chuẩn hóa văn bản...")
            old_argv = sys.argv
            try:
                sys.argv = [sys.argv[0]]
                split_sentences()
            finally:
                sys.argv = old_argv
            print("\n2.2. Xử lý ngôn ngữ tự nhiên...")
            process_all_texts(input_folder="data/sentences", output_folder="data/processed_text")
            return

        if args.url:
            process_url(args.url, skip_crawl=args.use_existing_index)
            # perform NLP steps after single run
            print("\n=== GIAI ĐOẠN 2: XỬ LÝ NGÔN NGỮ ===")
            print("\n2.1. Tách câu và chuẩn hóa văn bản...")
            old_argv = sys.argv
            try:
                sys.argv = [sys.argv[0]]
                split_sentences()
            finally:
                sys.argv = old_argv
            print("\n2.2. Xử lý ngôn ngữ tự nhiên...")
            process_all_texts(input_folder="data/sentences", output_folder="data/processed_text")
            return

    # Interactive path remains as before
    print("=== GIAI ĐOẠN 1: CRAWL WEBSITE ===")
    base_url = input("🌐 Nhập URL: ").strip()
    
    # Kiểm tra lịch sử crawl
    from urllib.parse import urlparse
    domain = urlparse(base_url).netloc
    crawl_index = f"data/raw_html/{domain}_index.csv"
    
    if os.path.exists(crawl_index):
        print(f"\n� Lịch sử crawl cho {domain}:")
        import csv
        urls = []
        with open(crawl_index, 'r', encoding='utf-8') as f:
            reader = csv.DictReader(f)
            for row in reader:
                # robustly handle different header names
                url = row.get('URL') or row.get('Url') or row.get('url') or row.get('Link') or row.get('link') or row.get('ArticleURL') or row.get('article_url')
                if not url:
                    # warn and skip rows that don't contain a recognizable URL column
                    try:
                        print(f"[main] Warning: index row missing URL field; available columns: {list(row.keys())}")
                    except Exception:
                        pass
                    continue
                urls.append(url)
        
        print(f"- Số URL đã crawl: {len(urls)}")
            
        choice = input("\nChọn hành động:\n"
                      "1. Crawl lại và so sánh với phiên bản cũ\n"
                      "2. Xem thay đổi giữa các phiên bản\n"
                      "3. Bỏ qua crawl, xử lý dữ liệu hiện có\n"
                      "Lựa chọn của bạn (1-3): ").strip()
                      
        if choice == "1":
            run_crawler(base_url)  # Crawl với ngày hiện tại
            print("\n🔄 Đang phân tích thay đổi...")
            combine_text_versions(domain)
            # After crawling and combining texts, run tagging for this domain
            try:
                print("\n🏷️ Đang gán nhãn entities và lưu vào DB...")
                tag_files_for_domain(domain)
                print("✅ Hoàn thành gán nhãn cho domain:", domain)
            except Exception as e:
                print(f"[main] Lỗi khi gán nhãn: {e}")
        elif choice == "2":
            print("\n🔍 Đang phân tích các phiên bản...")
            combine_text_versions(domain)
            # Optionally tag existing files for domain
            try:
                print("\n🏷️ Đang gán nhãn entities (hiện tại):")
                tag_files_for_domain(domain)
            except Exception as e:
                print(f"[main] Lỗi khi gán nhãn: {e}")
        else:
            print("\n⏭️ Bỏ qua giai đoạn crawl...")
            # If skipping crawl but processing existing data, still tag existing files
            try:
                print("\n�️ Gán nhãn các file hiện có cho domain nếu có...")
                tag_files_for_domain(domain)
            except Exception:
                pass
    else:
        print("\n�🆕 Đây là lần crawl đầu tiên cho domain này")
        run_crawler(base_url)
        # For first-time crawl, run tagging as well
        try:
            print("\n🏷️ Đang gán nhãn entities (lần crawl đầu) và lưu vào DB...")
            tag_files_for_domain(domain)
        except Exception as e:
            print(f"[main] Lỗi khi gán nhãn: {e}")

    print("\n=== GIAI ĐOẠN 2: XỬ LÝ NGÔN NGỮ ===")
    
    print("\n2.1. Tách câu và chuẩn hóa văn bản...")
    old_argv = sys.argv
    try:
        sys.argv = [sys.argv[0]]
        split_sentences()
    finally:
        sys.argv = old_argv
    
    print("\n2.2. Xử lý ngôn ngữ tự nhiên...")
    process_all_texts(input_folder="data/sentences", output_folder="data/processed_text")

def tag_files_for_domain(domain: str, base_folder: str = "data/clean_text"):
    """Tìm tất cả file txt cho domain dưới base_folder (mọi ngày),
    chạy extractor và chèn entities vào DB. article_id được cố gắng lấy từ
    bảng articles theo filename nếu có, nếu không sẽ chèn NULL.
    """
    # load small dicts if present - prefer top-level `dicts/` if available
    drug_path = _find_dict_path(os.path.join('dicts', 'drugs.txt'), os.path.join('data', 'dicts', 'drugs.txt'))
    disease_path = _find_dict_path(os.path.join('dicts', 'diseases.txt'), os.path.join('data', 'dicts', 'diseases.txt'))
    drug_dict = load_dictionary(drug_path)
    disease_dict = load_dictionary(disease_path)

    # find all txt files under data/clean_text/**/<domain>/*.txt (support both date subfolders and direct domain folder)
    pattern = os.path.join(base_folder, '**', domain, '*.txt')
    txt_files = glob.glob(pattern, recursive=True)
    print(f"[tag_files_for_domain] Pattern (recursive): {pattern}")
    print(f"[tag_files_for_domain] Found {len(txt_files)} txt files for domain {domain} (searching recursively under {base_folder})")
    if not txt_files:
        print(f"[tag_files_for_domain] Không tìm thấy file cho domain {domain} under {base_folder}")
        return

    # prefer VNCoreNLP jar if available; try to discover jar under models/ and pass it explicitly
    jar_path = None
    models_dir = os.path.join(os.getcwd(), 'models')
    if os.path.isdir(models_dir):
        # search for vncorenlp jars first
        for root, _, jar_files in os.walk(models_dir):
            for fname in jar_files:
                if fname.lower().endswith('.jar') and 'vncorenlp' in fname.lower():
                    jar_path = os.path.join(root, fname)
                    break
            if jar_path:
                break
        if jar_path is None:
            # pick any jar as fallback
            for root, _, jar_files in os.walk(models_dir):
                for fname in jar_files:
                    if fname.lower().endswith('.jar'):
                        jar_path = os.path.join(root, fname)
                        break
                if jar_path:
                    break

    extr = VNCoreNLPExtractor(jar_path=jar_path)
    # Build mapping from FileName -> URL by scanning index CSVs under data/raw_html
    filename_to_url = {}
    try:
        idx_folder = os.path.join('data', 'raw_html')
        if os.path.isdir(idx_folder):
            import csv
            for fname in os.listdir(idx_folder):
                if not fname.endswith('.csv'):
                    continue
                path = os.path.join(idx_folder, fname)
                try:
                    with open(path, 'r', encoding='utf-8') as fh:
                        rd = csv.DictReader(fh)
                        for row in rd:
                            fn = row.get('FileName') or row.get('File') or ''
                            url = row.get('URL') or row.get('Url') or ''
                            if fn and url:
                                filename_to_url[fn] = url
                except Exception:
                    continue
    except Exception:
        filename_to_url = {}
    try:
        for f in txt_files:
            try:
                text = Path(f).read_text(encoding='utf-8')
            except Exception:
                continue
            ents = extr.extract(text, drug_dict=drug_dict, disease_dict=disease_dict)

            # try to find article id by filename -> url mapping, then lookup by article_url
            article_id = None
            filename = os.path.basename(f)
            # 1) find URL from index CSVs
            mapped_url = filename_to_url.get(filename)
            if mapped_url:
                try:
                    conn = get_conn()
                    cur = conn.cursor()
                    cur.execute("SELECT id FROM articles WHERE article_url = %s LIMIT 1", (mapped_url,))
                    row = cur.fetchone()
                    if row:
                        article_id = row[0]
                    cur.close()
                    conn.close()
                except Exception:
                    article_id = None
            # 2) fallback: try to lookup by title matching filename (older schema compatibility)
            if not article_id:
                try:
                    conn = get_conn()
                    cur = conn.cursor()
                    cur.execute("SELECT id FROM articles WHERE title = %s LIMIT 1", (filename,))
                    row = cur.fetchone()
                    if row:
                        article_id = row[0]
                    cur.close()
                    conn.close()
                except Exception:
                    article_id = None

            if ents:
                print(f"[tag_files_for_domain] {len(ents)} entities extracted from {filename}; inserting into DB (article_id={article_id})")
                ok = insert_entities(article_id, ents)
                print(f"[tag_files_for_domain] insert_entities returned: {ok}")
            else:
                print(f"[tag_files_for_domain] No entities found in {filename}")
    finally:
        extr.close()


if __name__ == "__main__":
    main()
