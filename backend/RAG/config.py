"""
config.py — Shared embeddings model and ChromaDB client.
Mirrors the tech stack from main.py (BAAI/bge-small-en-v1.5 + ChromaDB Cloud).
"""

import os
import chromadb
from langchain_huggingface import HuggingFaceEmbeddings
from langchain_chroma import Chroma
from dotenv import load_dotenv

load_dotenv()

# ─── Embedding Model (same as reference main.py) ─────────────────────────────
EMBEDDING_MODEL = "BAAI/bge-small-en-v1.5"

embeddings = HuggingFaceEmbeddings(
    model_name=EMBEDDING_MODEL,
    model_kwargs={"device": "cpu"},
    encode_kwargs={"normalize_embeddings": True},
)

# ─── ChromaDB Cloud Client ────────────────────────────────────────────────────
chroma_client = chromadb.CloudClient(
    api_key=os.getenv("CHROMA_API_KEY"),
    tenant=os.getenv("CHROMA_TENANT"),
    database=os.getenv("CHROMA_DATABASE"),
)

# Single collection for all CV-related chunks.
# Access control is enforced via metadata filters (user_id, job_id).
COLLECTION_NAME = "cv_screening"

vector_store = Chroma(
    client=chroma_client,
    collection_name=COLLECTION_NAME,
    embedding_function=embeddings,
)

# ─── MongoDB ──────────────────────────────────────────────────────────────────
MONGODB_URI = os.getenv("MONGODB_URI", "mongodb://localhost:27017")
MONGODB_DB  = os.getenv("MONGODB_DB", "cv_screening_db")

# ─── Anthropic (for the HR chat layer) ───────────────────────────────────────
ANTHROPIC_API_KEY = os.getenv("ANTHROPIC_API_KEY")
CHAT_MODEL        = "claude-sonnet-4-20250514"

# ─── Retrieval defaults ───────────────────────────────────────────────────────
DEFAULT_TOP_K = 8   # chunks returned per query
MAX_CONTEXT_CHUNKS = 12
