import os
from processor.text_cleaner import TextCleaner


def process_all_texts(input_folder="data/clean_text", output_folder="data/processed_text", overwrite=False):
    """Main text processing function that handles all files under input_folder.
    
    Args:
        input_folder: Path to folder containing input text files
        output_folder: Path to save processed outputs
        overwrite: If True, process files even if output exists
    """
    os.makedirs(output_folder, exist_ok=True)

    total_files = 0
    success_count = 0
    fail_count = 0
    skipped_count = 0
    failed_files = []

    print("🚀 Bắt đầu giai đoạn 2: Xử lý ngôn ngữ...\n")

    cleaner = TextCleaner(input_folder, output_folder)

    # Duyệt toàn bộ thư mục domain và file .txt bên trong
    for root, dirs, files in os.walk(input_folder):
        for filename in files:
            if not filename.endswith(".txt"):
                continue

            total_files += 1
            input_path = os.path.join(root, filename)

            # Giữ lại cấu trúc domain (vd: data/clean_text/benhvien.vn)
            relative_path = os.path.relpath(root, input_folder)
            output_domain_folder = os.path.join(output_folder, relative_path)
            os.makedirs(output_domain_folder, exist_ok=True)

            output_path = os.path.join(
                output_domain_folder,
                filename.replace(".txt", "_processed.txt")
            )

            # Skip if output exists and not overwriting
            if os.path.exists(output_path) and not overwrite:
                print(f"⏭️ Bỏ qua (đã tồn tại): {output_path}")
                skipped_count += 1
                continue

            try:
                print(f"🔧 Đang xử lý: {input_path}")
                cleaner.process_file(input_path, output_path)
                print(f"✅ Xử lý xong: {filename}")
                success_count += 1
            except Exception as e:
                print(f"❌ Lỗi khi xử lý {filename}: {e}")
                fail_count += 1
                failed_files.append(filename)

    # ----- Tổng kết -----
    print("\n📊 TỔNG KẾT GIAI ĐOẠN 2:")
    print(f"🗂 Tổng số file quét được: {total_files}")
    print(f"✅ Thành công: {success_count}")
    print(f"⏭️ Bỏ qua: {skipped_count}")
    print(f"⚠️ Thất bại: {fail_count}")

    if fail_count > 0:
        print("\nDanh sách file lỗi:")
        for f in failed_files:
            print(f" - {f}")

    print("\n🎯 Hoàn tất giai đoạn 2: Xử lý ngôn ngữ.\n")
