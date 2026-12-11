
import os
from pathlib import Path

from dotenv import load_dotenv
from pypdf import PdfReader
from google import genai
from google.genai import types
import chromadb


# --------------------------------------------------
# 1. PROJECT CONFIGURATION
# --------------------------------------------------

BASE_DIR = Path(__file__).resolve().parent

DOCUMENTS_DIR = BASE_DIR / "documents"
CHROMA_DIR = BASE_DIR / "chroma_db"

load_dotenv(BASE_DIR / ".env")

GOOGLE_API_KEY = os.getenv("GOOGLE_API_KEY")

if not GOOGLE_API_KEY:
    raise ValueError("GOOGLE_API_KEY is missing from your .env file")


# --------------------------------------------------
# 2. INITIALIZE GEMINI
# --------------------------------------------------

client = genai.Client(api_key=GOOGLE_API_KEY)

LLM_MODEL = "gemini-2.5-flash"
EMBEDDING_MODEL = "gemini-embedding-001"


# --------------------------------------------------
# 3. INITIALIZE CHROMADB
# --------------------------------------------------

chroma_client = chromadb.PersistentClient(
    path=str(CHROMA_DIR)
)

collection = chroma_client.get_or_create_collection(
    name="shopeasy_policies"
)


# --------------------------------------------------
# 4. READ PDF DOCUMENTS
# --------------------------------------------------

def load_documents():

    documents = []

    if not DOCUMENTS_DIR.exists():
        raise FileNotFoundError(
            f"Documents folder not found: {DOCUMENTS_DIR}"
        )

    pdf_files = list(DOCUMENTS_DIR.glob("*.pdf"))

    if not pdf_files:
        raise FileNotFoundError(
            "No PDF files found inside the documents folder."
        )

    for pdf_file in pdf_files:

        reader = PdfReader(str(pdf_file))

        for page_number, page in enumerate(reader.pages):

            text = page.extract_text()

            if text and text.strip():

                documents.append({
                    "text": text,
                    "source": pdf_file.name,
                    "page": page_number + 1
                })

    return documents


# --------------------------------------------------
# 5. SPLIT TEXT INTO CHUNKS
# --------------------------------------------------

def split_text(text, chunk_size=800, overlap=150):

    chunks = []

    start = 0

    while start < len(text):

        end = start + chunk_size

        chunk = text[start:end].strip()

        if chunk:
            chunks.append(chunk)

        start += chunk_size - overlap

    return chunks


# --------------------------------------------------
# 6. GENERATE EMBEDDINGS
# --------------------------------------------------

def generate_embeddings(texts, task_type):

    response = client.models.embed_content(
        model=EMBEDDING_MODEL,
        contents=texts,
        config=types.EmbedContentConfig(
            task_type=task_type
        )
    )

    return [
        item.values
        for item in response.embeddings
    ]


# --------------------------------------------------
# 7. INITIALIZE RAG DATABASE
# --------------------------------------------------

def initialize_rag():

    if collection.count() > 0:
        print("RAG database already initialized.")
        return

    print("Loading PDF documents...")

    documents = load_documents()

    all_chunks = []
    all_ids = []
    all_metadata = []

    for document_index, document in enumerate(documents):

        chunks = split_text(document["text"])

        for chunk_index, chunk in enumerate(chunks):

            all_chunks.append(chunk)

            all_ids.append(
                f"doc_{document_index}_chunk_{chunk_index}"
            )

            all_metadata.append({
                "source": document["source"],
                "page": document["page"]
            })

    if not all_chunks:
        raise ValueError("No readable text found in PDF documents.")

    print(f"Created {len(all_chunks)} chunks.")

    print("Generating embeddings...")

    batch_size = 50

    for start in range(0, len(all_chunks), batch_size):

        end = start + batch_size

        batch_texts = all_chunks[start:end]

        embeddings = generate_embeddings(
            batch_texts,
            "RETRIEVAL_DOCUMENT"
        )

        collection.add(
            ids=all_ids[start:end],
            documents=batch_texts,
            embeddings=embeddings,
            metadatas=all_metadata[start:end]
        )

        print(f"Processed {min(end, len(all_chunks))}/{len(all_chunks)} chunks.")

    print("RAG database initialized successfully!")


# --------------------------------------------------
# 8. RETRIEVE RELEVANT DOCUMENTS
# --------------------------------------------------

def retrieve_documents(question, top_k=4):

    question_embedding = generate_embeddings(
        [question],
        "RETRIEVAL_QUERY"
    )[0]

    results = collection.query(
        query_embeddings=[question_embedding],
        n_results=min(top_k, collection.count())
    )

    retrieved_documents = results["documents"][0]

    retrieved_metadata = results["metadatas"][0]

    retrieved_distances = results["distances"][0]

    context_parts = []

    for document, metadata, distance in zip(
        retrieved_documents,
        retrieved_metadata,
        retrieved_distances
    ):

        if distance <= 0.65:

            context_parts.append(
                f"Source: {metadata['source']}\n"
                f"Page: {metadata['page']}\n"
                f"Content: {document}"
            )

    return "\n\n".join(context_parts)


# --------------------------------------------------
# 9. GENERATE ANSWER USING GEMINI
# --------------------------------------------------

def generate_answer(question, context):

    if not context:
        return (
            "Sorry, I couldn't find relevant information "
            "in the ShopEasy policy documents."
        )

    prompt = f"""
You are ShopEasy's customer support assistant.

Answer the customer's question using ONLY the
information provided in the context.

Instructions:
1. Give clear and simple answers.
2. Do not invent policy details.
3. If the answer is not available in the context,
   say that the information is not available.
4. Be polite and helpful.

Context:
{context}

Customer Question:
{question}

Answer:
"""

    response = client.models.generate_content(
        model=LLM_MODEL,
        contents=prompt
    )

    return response.text


# --------------------------------------------------
# 10. MAIN QUESTION-ANSWER FUNCTION
# --------------------------------------------------

def ask_question(question):

    if not question.strip():
        return "Please enter a question."

    if collection.count() == 0:
        initialize_rag()

    context = retrieve_documents(question)

    answer = generate_answer(question, context)

    return answer
