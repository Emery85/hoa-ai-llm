import os
import json
import gradio as gr
from dotenv import load_dotenv
from langchain_community.document_loaders import PyPDFLoader
from langchain_text_splitters import RecursiveCharacterTextSplitter
from langchain_huggingface import HuggingFaceEmbeddings
from langchain_chroma import Chroma
from langchain_groq import ChatGroq

# Load environment variables from .env file
load_dotenv()

DOCS_FOLDER = "documents"
VECTORDB_FOLDER = "vectordb"
VECTORDB_CONFIG = "vectordb_config.json"

GROQ_API_KEY = os.getenv("GROQ_API_KEY")
GROQ_MODEL = os.getenv("GROQ_MODEL")
EMBEDDING_MODEL = os.getenv("EMBEDDING_MODEL")
CHUNK_SIZE = int(os.getenv("CHUNK_SIZE"))      # Recommended: 1000
CHUNK_OVERLAP = int(os.getenv("CHUNK_OVERLAP")) # Recommended: 200
RETRIEVER_K = int(os.getenv("RETRIEVER_K"))     # Recommended: 12
HOA_DISPLAY_NAME = os.getenv("HOA_DISPLAY_NAME", "HOA Assistant")

if not GROQ_API_KEY:
    raise ValueError("GROQ_API_KEY is not set. Add it to your .env file.")


# --- Load and index documents (only runs once) ---
def build_vectordb():
    if os.path.exists(VECTORDB_FOLDER) and os.listdir(VECTORDB_FOLDER):
        print("Vector database already exists, loading...")
        if os.path.exists(VECTORDB_CONFIG):
            with open(VECTORDB_CONFIG) as f:
                stored = json.load(f)
            stored_model = stored.get("embedding_model")
            if stored_model != EMBEDDING_MODEL:
                raise ValueError(
                    f"Embedding model mismatch!\n"
                    f"  vectordb was built with: {stored_model}\n"
                    f"  .env currently specifies: {EMBEDDING_MODEL}\n"
                    f"  Fix: delete the vectordb/ folder and restart to rebuild with the new model."
                )
        else:
            print(
                "WARNING: vectordb_config.json not found. Cannot verify embedding model compatibility.\n"
                "  If you recently changed EMBEDDING_MODEL in .env, delete vectordb/ and restart to rebuild."
            )
        embeddings = HuggingFaceEmbeddings(model_name=EMBEDDING_MODEL)
        return Chroma(persist_directory=VECTORDB_FOLDER, embedding_function=embeddings)

    print("Building vector database from documents...")
    documents = []
    for filename in os.listdir(DOCS_FOLDER):
        if filename.endswith(".pdf"):
            print(f"  Loading {filename}...")
            loader = PyPDFLoader(os.path.join(DOCS_FOLDER, filename))
            documents.extend(loader.load())

    splitter = RecursiveCharacterTextSplitter(
        chunk_size=CHUNK_SIZE,
        chunk_overlap=CHUNK_OVERLAP
    )
    chunks = splitter.split_documents(documents)
    print(f"  Created {len(chunks)} chunks from {len(documents)} pages")

    embeddings = HuggingFaceEmbeddings(model_name=EMBEDDING_MODEL)
    vectordb = Chroma.from_documents(chunks, embeddings, persist_directory=VECTORDB_FOLDER)
    print("Vector database built and saved.")

    with open(VECTORDB_CONFIG, "w") as f:
        json.dump({"embedding_model": EMBEDDING_MODEL}, f)
    print(f"Saved vectordb config (model: {EMBEDDING_MODEL})")

    return vectordb


# --- Build everything on startup ---
print("Starting HOA AI Assistant...")
vectordb = build_vectordb()
llm = ChatGroq(api_key=GROQ_API_KEY, model=GROQ_MODEL, temperature=0)
retriever = vectordb.as_retriever(search_kwargs={"k": RETRIEVER_K})
print("Ready!")


# --- Ask a question ---
def ask_question(question, history):
    if not question.strip():
        return "", history

    # Generate alternative phrasings to cast a wider retrieval net
    alt_questions = [
        question,
        f"HOA rules regulations requirements restrictions: {question}",
        f"HOA enforcement violations penalties procedures rights: {question}",
        f"HOA board authority owner obligations exceptions conditions: {question}",
    ]

    # Retrieve chunks for each phrasing and deduplicate
    seen_content = {}
    for q in alt_questions:
        for doc in retriever.invoke(q):
            if doc.page_content not in seen_content:
                seen_content[doc.page_content] = doc
    docs = list(seen_content.values())

    # Build context string
    docs = docs[:RETRIEVER_K]
    context = "\n\n".join([
        f"[Source: {os.path.basename(doc.metadata.get('source', 'Unknown'))}, Page {int(doc.metadata.get('page', 0))+1}]\n{doc.page_content}"
        for doc in docs
    ])

    # Build prompt
    prompt = f"""You are an assistant for a Home Owner's Association (HOA).
Answer the question using ONLY the context provided below from the HOA governing documents and state/county law.
When answering, distinguish between what the HOA governing documents require and what state/county law requires, noting where they interact or where state law sets limits on HOA authority.
If the answer is not found in the context, respond with:
"I could not find an answer to that particular question in the HOA governing documents with that phrasing."

When answering:
- Look carefully for conditional rules that vary by property type (single family, townhome, villa, etc.)
- Look for exceptions and special circumstances and include them in your answer
- If rules differ by property type, list them separately for each property type
- Always read ALL retrieved context fully before answering, not just the first relevant section
- If multiple documents address the question from different angles, include ALL of them in your answer
- For questions about HOA authority or access, explicitly check for and include any enforcement, violation, or grass/maintenance related access rights found in the context
- Do not stop at the first answer you find — look for additional conditions, exceptions, and scenarios across all retrieved documents
- For every single bullet point or fact you state, you MUST include a citation in this exact format: (Document: filename.pdf, Section X.X, Page N)
- Never reference a section number alone like "Section 7.1" without also naming the exact document filename it comes from
- You MUST only cite documents that appear verbatim in the context below — do not invent or guess document names
- If you are unsure which document a fact came from, say "per the governing documents" rather than guessing a filename
- Example of correct citation: "The maximum fine is $500 (Document: Declaration.pdf, Section 7.1, Page 76)"
- Example of incorrect citation: "The maximum fine is $500 (Section 7.1)" — this is missing the document name and is not acceptable

Context:
{context}

Question: {question}

Answer:"""

    # Call the LLM
    response = llm.invoke(prompt)
    answer = response.content

    # Build citation list
    seen = set()
    citations = []
    for doc in docs:
        source = doc.metadata.get("source", "Unknown")
        page = doc.metadata.get("page", "?")
        filename = os.path.basename(source)
        key = f"{filename} p.{page}"
        if key not in seen:
            seen.add(key)
            citations.append(f"📄 {filename}, Page {int(page)+1}")

    if citations:
        answer += "\n\n**Sources consulted:**\n" + "\n".join(citations)

    history.append({"role": "user", "content": question})
    history.append({"role": "assistant", "content": answer})
    return "", history


# --- Gradio UI ---
with gr.Blocks(title=HOA_DISPLAY_NAME) as app:
    gr.Markdown(f"# 🏘️ {HOA_DISPLAY_NAME}")
    gr.Markdown("Ask any question about the HOA governing documents. Answers are based solely on official HOA documents.")

    chatbot = gr.Chatbot(height=500)
    msg = gr.Textbox(placeholder="Ask a question about the HOA...", label="Your Question")
    clear = gr.Button("Clear")

    msg.submit(ask_question, [msg, chatbot], [msg, chatbot])
    clear.click(lambda: [], None, chatbot)

app.launch(inbrowser=True)
