import os
import subprocess
import sys
import shutil

DOCS_FOLDER = "documents"
OCR_FOLDER = "documents_ocr"

os.makedirs(OCR_FOLDER, exist_ok=True)

from langchain_community.document_loaders import PyPDFLoader

pdf_files = sorted([f for f in os.listdir(DOCS_FOLDER) if f.endswith(".pdf")])

needs_ocr = []
already_good = []

print("Scanning documents...")
for filename in pdf_files:
    filepath = os.path.join(DOCS_FOLDER, filename)
    try:
        loader = PyPDFLoader(filepath)
        pages = loader.load()
        readable = sum(1 for p in pages if len(p.page_content.strip()) > 50)
        ratio = readable / len(pages) if pages else 0
        if ratio < 0.8:
            needs_ocr.append(filename)
        else:
            already_good.append(filename)
    except Exception as e:
        needs_ocr.append(filename)

print(f"Files already readable: {len(already_good)}")
print(f"Files needing OCR: {len(needs_ocr)}")
print("\nStarting batch OCR...\n")

success = []
failed = []

for i, filename in enumerate(needs_ocr):
    input_path = os.path.join(DOCS_FOLDER, filename)
    output_path = os.path.join(OCR_FOLDER, filename)

    if os.path.exists(output_path):
        print(f"[{i+1}/{len(needs_ocr)}] SKIPPED (already done): {filename}")
        success.append(filename)
        continue

    print(f"[{i+1}/{len(needs_ocr)}] Processing: {filename}")

    try:
        result = subprocess.run(
            [sys.executable, "-m", "ocrmypdf", "--force-ocr", input_path, output_path],
            capture_output=True, text=True, timeout=300
        )
        if result.returncode == 0:
            print(f"  ✅ Done")
            success.append(filename)
        else:
            print(f"  ❌ Failed: {result.stderr[-300:] if result.stderr else 'unknown error'}")
            failed.append(filename)
    except subprocess.TimeoutExpired:
        print(f"  ❌ Timed out - process manually")
        failed.append(filename)
    except Exception as e:
        print(f"  ❌ Error: {e}")
        failed.append(filename)

# Copy already-good files to OCR folder so everything is in one place
print("\nCopying already-readable files to output folder...")
for filename in already_good:
    src = os.path.join(DOCS_FOLDER, filename)
    dst = os.path.join(OCR_FOLDER, filename)
    if not os.path.exists(dst):
        shutil.copy2(src, dst)
        print(f"  Copied: {filename}")

print("\n" + "=" * 60)
print(f"BATCH OCR COMPLETE")
print(f"  Successfully processed: {len(success)}")
print(f"  Failed: {len(failed)}")
if failed:
    print(f"\nFailed files (process manually):")
    for f in failed:
        print(f"  - {f}")
print(f"\nAll ready files are in: {OCR_FOLDER}")
print("=" * 60)
