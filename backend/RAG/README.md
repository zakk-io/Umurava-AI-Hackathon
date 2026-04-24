# CV Screening RAG System

An intelligent, AI-powered Retrieval-Augmented Generation (RAG) system designed to assist HR professionals in screening candidates. This system indexes candidate CVs, AI-generated analyses, and job shortlists into a vector database, allowing for context-rich, access-controlled chat interactions to extract deep insights from candidate data.

## 🚀 Overview

This project solves the challenge of manually reviewing hundreds of CVs by providing an intelligent assistant that doesn't just search for keywords, but understands the **structure** and **context** of a candidate's background. By combining raw CV data with AI-driven scoring and human rankings, it provides a holistic view of the talent pool.

## 🏗️ Architecture

The system follows a classic RAG architecture with specialized enhancements for HR data:

### 1. Data Ingestion (Indexing)
- **Source**: Candidate documents, AI analyses, and shortlist evaluations are stored in **MongoDB**.
- **Processing**: The `indexer.py` coordinates the flow. Data is fetched via `mongo_loader.py` and processed by `chunkers.py`.
- **Vector Storage**: Processed chunks are embedded using HuggingFace's `BAAI/bge-small-en-v1.5` and stored in **ChromaDB Cloud**.
- **Idempotency**: Deterministic IDs ensure that re-indexing the same data doesn't create duplicates.

### 2. Retrieval & Chat
- **Multi-Tenancy**: Strict metadata filtering (using `user_id` and `job_id`) ensures that users only access data they are authorized to see.
- **Smart Retrieval**: `retriever.py` uses keyword-based intent detection to prioritize different context sources (e.g., looking for skills vs. looking for rankings).
- **Generation**: `chat.py` leverages **Google Gemini API** to generate responses based on the retrieved context, supporting both single-turn and multi-turn conversations.

## 🛠️ Core Components

| Module | Description |
| :--- | :--- |
| `api.py` | FastAPI entry point defining REST endpoints for indexing and chat. |
| `chat.py` | Core RAG conversation logic, prompt engineering, and Gemini integration. |
| `chunkers.py` | **Section-aware chunking** logic that isolates CV parts (Skills, Experience, etc.) for higher precision. |
| `indexer.py` | Pipeline coordinator for syncing MongoDB data to ChromaDB. |
| `retriever.py` | Secure, metadata-filtered semantic search implementation. |
| `mongo_loader.py` | Data access layer for retrieving structured HR data from MongoDB. |
| `config.py` | Centralized configuration for embeddings, database clients, and environment settings. |

## ✨ Key Features

- **Section-Aware Chunking**: Instead of arbitrary character splits, the system understands CV sections, ensuring that "Python" in the "Skills" section is treated differently than "Python" in a "Project" description.
- **Multi-Source Context**: Integrates raw CV text with AI-generated analyses and shortlist rankings for a 360-degree candidate view.
- **Deterministic Upserting**: Efficiently updates the vector store without data duplication.
- **Secure Retrieval**: Built-in access control via metadata filtering at the database level.

## 🚦 Getting Started

### Prerequisites
- Python 3.12+
- MongoDB instance
- ChromaDB Cloud account
- Google Gemini API Key

### Installation

1. Clone the repository:
   ```bash
   git clone <repository-url>
   cd RAG
   ```

2. Create and activate a virtual environment:
   ```bash
   python -m venv venv
   source venv/bin/activate  # On Windows: venv\Scripts\activate
   ```

3. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```

4. Configure environment variables in a `.env` file:
   ```env
   GEMINI_API_KEY=your_gemini_key
   CHROMA_API_KEY=your_chroma_cloud_key
   CHROMA_TENANT=your_tenant
   CHROMA_DATABASE=your_database
   MONGODB_URI=your_mongodb_uri
   ```

### Running the System

**Start the API Server:**
```bash
uvicorn api:app --host 0.0.0.0 --port 8001
```

**Index Data Manually:**
```bash
python indexer.py --job <user_id> <job_id>
```

## 📡 API Endpoints

- `POST /index/job`: Trigger indexing for all pending documents in a specific job.
- `POST /index/document`: Index a single specific document.
- `POST /chat`: Single-turn RAG chat.
- `POST /chat/session`: Multi-turn session-based chat.

---
*Developed for the Umurava AI Hackathon*
