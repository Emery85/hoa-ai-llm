# Security Policy

This document describes the security model for the HOA AI Assistant, including what data stays off version control, how credentials are managed, and considerations specific to handling private HOA governing documents and their derived embeddings.

---

## What Is and Is Not in This Repository

| Asset | In Repo | Reason |
|---|---|---|
| Application code | ✅ Yes | No sensitive content |
| `.env.example` | ✅ Yes | Placeholder values only |
| `.gitignore` | ✅ Yes | Defines the security boundary |
| `README.md`, `SECURITY.md` | ✅ Yes | Documentation only |
| `.env` (actual secrets) | ❌ Never | Contains live API key |
| `documents/` | ❌ Never | Confidential HOA governing documents |
| `documents_ocr/` | ❌ Never | Derived from confidential documents |
| `vectordb/` | ❌ Never | Embeddings derived from confidential documents (see below) |
| `venv/` | ❌ Never | Local Python environment |

---

## Credentials

### Groq API Key

The Groq API key is the only external credential this application uses. It is managed as follows:

- Stored exclusively in the local `.env` file
- `.env` is blocked by `.gitignore` and will never be committed
- The application reads the key at runtime via `python-dotenv` — it is never hardcoded in source
- `.env.example` contains a placeholder value and is safe to commit

**Rotation procedure:** If the Groq API key is compromised or needs rotation, generate a new key at [https://console.groq.com](https://console.groq.com), replace the value in `.env`, and restart the application. The old key should be revoked immediately in the Groq console.

---

## Governing Documents

HOA governing documents (CC&Rs, bylaws, rules and regulations) are the confidential property of the association. They may contain:

- Member obligations and restrictions that are not intended for public distribution
- Enforcement procedures and fine schedules
- References to specific properties or situations that could identify members

These documents are stored in `documents/` and `documents_ocr/` on the local machine only. Both folders are blocked by `.gitignore`. **Under no circumstances should these files be committed, uploaded, or shared outside the association.**

---

## Pre-Ingestion Due Diligence — Required for All Deployers

> ⚠️ **This section applies to anyone deploying this project for their own HOA or organization.**

Because this application sends retrieved document excerpts to Groq's API for LLM inference, **any content ingested into the vector database is a candidate for external transmission.** While the retrieval system is designed to surface governance-relevant content, it cannot guarantee that sensitive non-governance content will never be retrieved in response to a user query. Chunking boundaries, broad queries, and semantic overlap between document sections mean that retrieval results are not fully predictable.

**Before ingesting any documents, you are responsible for reviewing and sanitizing your document set.** This is not optional — it is a precondition for responsible deployment.

Content that should be removed or redacted before ingestion includes, but is not limited to:

- **Signature pages** — board member and officer names, dates, and notarization details appear on adoption and amendment pages and carry no governance query value
- **Member PII** — names, addresses, lot numbers, account numbers, or any information that identifies individual members
- **Financial records** — assessment histories, delinquency records, budget documents, or bank account references if bundled with governing documents
- **Legal correspondence** — attorney communications, dispute records, litigation summaries, or settlement terms
- **Personnel information** — vendor contracts with individual contact names, employee or contractor records
- **Internal board communications** — meeting minutes with attribution, executive session summaries, or informal board correspondence included in document packets

**The right question to ask for each document or section before ingesting it:**

> *"If this exact text were sent to a third-party API as part of a query response, would that be acceptable to my HOA and its members?"*

If the answer is no or uncertain, redact or exclude that content before building the vector database.

**Recommended approach:** Treat your `documents/` folder as a curated governance-only corpus, not a raw dump of everything the HOA has ever produced. The system works best — and most safely — when the ingested documents contain only the content you would be comfortable answering questions from.

---

## Vector Embeddings Are Sensitive Data

This is the most important HOA-specific security consideration in this project.

The `vectordb/` folder contains ChromaDB vector embeddings generated from the governing documents. **Embeddings are not abstract or anonymized — they encode the semantic content of the source documents and can be used to reconstruct approximate source text.** Committing the vector database to a public repository is functionally equivalent to publishing the governing documents themselves.

The `vectordb/` folder is blocked by `.gitignore` for this reason.

If the governing documents change or are updated:
1. Delete the `vectordb/` folder
2. Replace or update files in `documents/`
3. Rerun `check_docs.py` and `batch_ocr.py` as needed
4. Restart `hoa_ai.py` to rebuild the database

---

## Data Flow and External Services

This application is primarily local, with one external data path:

**Groq API (remote inference):**
- When a user submits a question, the application retrieves relevant document chunks from the local ChromaDB database
- Those chunks — which contain excerpts from the governing documents — are included in the prompt sent to Groq's API for LLM inference
- This means **retrieved excerpts from HOA governing documents are transmitted to Groq's servers** as part of the inference request
- Groq's data handling policies apply to this content; review [Groq's privacy policy](https://groq.com/privacy-policy/) if this is a concern for your association
- For deployments requiring fully air-gapped operation, the Groq backend can be replaced with a locally-hosted Ollama model

**HuggingFace Embeddings (local):**
- The `all-MiniLM-L6-v2` embedding model runs entirely locally via the `sentence-transformers` library
- No document content is transmitted during the embedding or retrieval process

---

## Query History

The current implementation does not persist query logs. However:

- Terminal output during a session may include document chunk content printed for debugging
- If logging is added in future versions, log files must be added to `.gitignore` and treated as sensitive — member queries may reveal personal situations, disputes, or other private information

---

## Member Privacy

If HOA governing documents contain member names, addresses, lot numbers, or account information, that content will be ingested into the vector database along with governance text. Access to the running application should be limited to authorized HOA members or administrators. This application is not designed for public internet exposure and should not be deployed on a publicly accessible host without additional access controls.

---

## Reporting a Security Issue

This is a personal portfolio project. If you identify a security concern, please open a GitHub Issue or contact the repository owner directly.
