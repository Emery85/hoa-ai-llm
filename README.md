# 🏘️ HOA AI Assistant

A Retrieval-Augmented Generation (RAG) system that allows HOA members to query their community's governing documents and receive cited, referenced answers. Document storage, embeddings, and retrieval run locally — governing documents and their derived vector embeddings never leave the host. LLM inference is handled by the Groq API, which receives retrieved document excerpts as part of each query. See [Security](SECURITY.md) for full data flow details.

---

## Overview

HOA governing documents (CC&Rs, bylaws, rules and regulations) are dense, cross-referenced, and difficult to navigate. This assistant ingests those documents into a local vector database and allows natural-language queries against them, with answers grounded exclusively in the source material and accompanied by document and page citations.

**Key design decisions:**
- Governing documents and vector embeddings remain local only — never committed to version control or transmitted to external services
- LLM inference is handled by Groq's API (queries are sent to Groq; see [Security](#security) for data flow details)
- All configuration — including model selection and retrieval tuning — is externalized to a `.env` file for easy maintenance as models are updated

---

## Architecture

```
documents/          ← Local only. HOA PDFs (CC&Rs, bylaws, rules)
      │
      ▼
check_docs.py       ← Validates PDF readability before indexing
batch_ocr.py        ← Runs OCR on scanned/image-only PDFs via ocrmypdf
      │
      ▼
documents_ocr/      ← Local only. OCR-processed PDFs ready for indexing
      │
      ▼
hoa_ai.py           ← Ingests documents → ChromaDB, serves Gradio UI
      │
      ├── vectordb/         ← Local only. ChromaDB embeddings
      ├── HuggingFace       ← Local embeddings (all-MiniLM-L6-v2)
      └── Groq API          ← Remote LLM inference (llama-3.3-70b-versatile)
```

**Query flow:** User question → 4 phrasing variants generated locally → ChromaDB retrieval → deduplicated context chunks → Groq LLM → cited answer displayed in Gradio UI.

---

## Prerequisites

- Python 3.10+
- A [Groq API key](https://console.groq.com)
- **For OCR only** (`batch_ocr.py`) — two dependencies are required:
  - [Tesseract OCR](https://github.com/tesseract-ocr/tesseract) — system-level install, must be available on PATH. Windows installer available [here](https://github.com/UB-Mannheim/tesseract/wiki); macOS: `brew install tesseract`
  - `ocrmypdf` Python package — installed via `requirements.txt`, but will fail at runtime if Tesseract is not present on the system

---

## Setup

### 1. Clone the repository

```bash
git clone https://github.com/Emery85/hoa-ai-llm.git
cd hoa-ai-llm
```

### 2. Create and activate a virtual environment

**Windows (PowerShell):**
```powershell
python -m venv venv
venv\Scripts\Activate.ps1
```

**macOS / Linux:**
```bash
python -m venv venv
source venv/bin/activate
```

### 3. Install dependencies

```bash
pip install -r requirements.txt
```

### 4. Configure environment variables

```bash
cp .env.example .env
```

Open `.env` and set your `GROQ_API_KEY`. Review the other values — defaults are pre-tuned and suitable for most deployments, but see `.env.example` for descriptions of each variable.

### 5. Add governing documents

Place HOA PDF documents in the `documents/` folder. This folder is blocked by `.gitignore` and will never be committed.

### 6. Check document readability (recommended)

```bash
python check_docs.py
```

This scans all PDFs and reports which are machine-readable and which require OCR. Files flagged as needing OCR should be processed before indexing.

### 7. Run OCR if needed

```bash
python batch_ocr.py
```

Processed files are written to `documents_ocr/`. If you run OCR, update `DOCS_FOLDER` in `hoa_ai.py` to point to `documents_ocr` before building the vector database.

### 8. Launch the assistant

```bash
python hoa_ai.py
```

The vector database is built automatically on first run. Subsequent launches load the existing database. The Gradio interface opens in your browser automatically.

**To stop the application:** `Ctrl+C` in the terminal.

---

## Rebuilding the Vector Database

If you add new documents or change the `EMBEDDING_MODEL` in `.env`, delete the `vectordb/` folder before restarting — the application will rebuild it from scratch:

```bash
rm -rf vectordb/   # macOS/Linux
rmdir /s vectordb  # Windows
python hoa_ai.py
```

> ⚠️ Changing `EMBEDDING_MODEL` without rebuilding the database will produce incorrect retrieval results. Always rebuild after changing the embedding model.

---

## Security

See [SECURITY.md](SECURITY.md) for full details on secret management, data handling, and what stays off version control.

---

## Roadmap

- [ ] Vector database model mismatch detection — warn on startup if `EMBEDDING_MODEL` differs from the model used to build the existing database
- [ ] `requirements.txt` with pinned dependencies
- [ ] Support for additional document formats beyond PDF

---

## License

This project is provided for personal and portfolio use. Governing documents ingested by this system remain the property of the respective HOA and are not included in this repository.
