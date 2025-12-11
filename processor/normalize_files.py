"""Script to apply text normalization to all files in data/sentences.

Usage:
    python processor/normalize_files.py --input data/sentences --output data/normalized
"""

import os
from pathlib import Path
import argparse
from processor.normalizer import normalize_text


def process_file(input_path: Path, output_path: Path):
    """Read input file, normalize content and write to output file."""
    # Read input
    text = input_path.read_text(encoding='utf-8')
    
    # Normalize each line separately to preserve sentence structure
    normalized_lines = [normalize_text(line) for line in text.splitlines()]
    normalized_text = '\n'.join(line for line in normalized_lines if line)
    
    # Ensure output directory exists
    output_path.parent.mkdir(parents=True, exist_ok=True)
    
    # Write normalized text
    output_path.write_text(normalized_text, encoding='utf-8')


def normalize_folder(input_root: Path, output_root: Path = None, in_place: bool = False):
    """Normalize all .txt files under input_root.

    If in_place is True the normalized text overwrites the original files.
    Otherwise files are written under output_root preserving relative paths.
    """
    if output_root is None and not in_place:
        raise ValueError("output_root must be provided when not doing in_place normalization")

    for input_path in input_root.rglob('*.txt'):
        rel_path = input_path.relative_to(input_root)
        if in_place:
            out_path = input_path
        else:
            out_path = output_root / rel_path
            out_path.parent.mkdir(parents=True, exist_ok=True)

        process_file(input_path, out_path)


def main():
    parser = argparse.ArgumentParser(description='Normalize text files')
    parser.add_argument('--input', '-i', default='data/sentences',
                      help='Input folder containing files to normalize')
    parser.add_argument('--output', '-o', default='data/normalized',
                      help='Output folder for normalized files')
    parser.add_argument('--dry-run', action='store_true',
                      help='Print what would be done without actually doing it')
    args = parser.parse_args()
    
    input_root = Path(args.input)
    output_root = Path(args.output)
    
    if not input_root.exists():
        print(f"Input folder does not exist: {input_root}")
        return
        
    # Process all .txt files, maintaining directory structure
    for input_path in input_root.rglob('*.txt'):
        # Get relative path to maintain structure
        rel_path = input_path.relative_to(input_root)
        output_path = output_root / rel_path
        
        print(f"Processing: {input_path} -> {output_path}")
        
        if not args.dry_run:
            try:
                process_file(input_path, output_path)
            except Exception as e:
                print(f"Error processing {input_path}: {e}")
    
    print("Done!")


if __name__ == '__main__':
    main()