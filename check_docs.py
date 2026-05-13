import os
from langchain_community.document_loaders import PyPDFLoader

DOCS_FOLDER = "documents"

print("=" * 60)
print("HOA Document Readability Check")
print("=" * 60)

pdf_files = [f for f in os.listdir(DOCS_FOLDER) if f.endswith(".pdf")]
print(f"\nFound {len(pdf_files)} PDF files in '{DOCS_FOLDER}' folder\n")

total_pages = 0
total_chars = 0
needs_ocr = []

for filename in sorted(pdf_files):
    filepath = os.path.join(DOCS_FOLDER, filename)
    try:
        loader = PyPDFLoader(filepath)
        pages = loader.load()

        readable = 0
        empty = 0
        for page in pages:
            text = page.page_content.strip()
            if len(text) > 50:
                readable += 1
            else:
                empty += 1

        chars = sum(len(p.page_content) for p in pages)
        total_pages += len(pages)
        total_chars += chars

        if readable > len(pages) * 0.8:
            status = "✅ GOOD"
        elif readable > 0:
            status = "⚠️  NEEDS OCR"
            needs_ocr.append(filename)
        else:
            status = "❌ NO TEXT - NEEDS OCR"
            needs_ocr.append(filename)

        print(f"{status} | {filename}")
        print(f"         Pages: {len(pages)} total | {readable} readable | {empty} empty")
        print(f"         Characters extracted: {chars:,}")
        print()

    except Exception as e:
        print(f"❌ ERROR | {filename}")
        print(f"         Could not load: {e}")
        needs_ocr.append(filename)
        print()

print("=" * 60)
print(f"TOTAL: {len(pdf_files)} files | {total_pages} pages | {total_chars:,} characters")
print("=" * 60)

if needs_ocr:
    print(f"\n⚠️  {len(needs_ocr)} file(s) require OCR before indexing:")
    for f in needs_ocr:
        print(f"   - {f}")
    print("\n▶  Run batch_ocr.py to process these files automatically.")
    print("   OCR output will be written to the 'documents_ocr' folder.")
    print("   Update DOCS_FOLDER in hoa_ai.py to 'documents_ocr' before building the vector database.")
else:
    print("\n✅ All files are readable. You're ready to build the vector database.")
    print("   Run: python hoa_ai.py")
