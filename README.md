# Umurava AI Recruitment Platform

An end-to-end, AI-driven recruitment ecosystem designed to automate candidate screening, talent profile extraction, and context-rich candidate interactions. This platform empowers HR professionals to handle high volumes of applications with precision through automated scoring and a Retrieval-Augmented Generation (RAG) assistant.

## 🚀 Overview

The Umurava AI Recruitment Platform transforms traditional hiring workflows into an intelligent, data-driven process. It combines a robust recruitment management system with advanced AI analysis and a specialized RAG-powered chat assistant.

- **Automated Screening**: Instantly evaluate hundreds of CVs against job descriptions.
- **Deep Insights**: Extract "Talent Profiles" including strengths, gaps, and match scores (0-100%).
- **Contextual Chat**: Ask deep questions about candidates using a RAG system that understands the structure of CVs and previous AI evaluations.

## 📺 Demo

[![Umurava AI Recruitment Platform Demo](screenshots/cover.png)](https://youtu.be/Ey9xC_gyWHg)
*Click the image above to watch the project walkthrough.*

## 🏗️ System Architecture

The project is divided into three main components:

### 1. Backend Platform (Node.js/Express)
The core management layer handling authentication, job postings, document uploads, and asynchronous AI screening tasks.
- **Tech Stack**: Node.js, Express, MongoDB (Mongoose), Socket.io.
- **AI Providers**: Multi-provider support (OpenAI, Anthropic, Google Gemini).
- **Key Features**: JWT Auth, Background workers for AI tasks, Real-time status updates via WebSockets.

### 2. RAG System (Python/FastAPI)
A specialized service for intelligent candidate querying and retrieval.
- **Tech Stack**: Python 3.12, FastAPI, ChromaDB Cloud, Google Gemini API.
- **Vector Intelligence**: Section-aware chunking of CVs, BGE embeddings, and metadata-filtered retrieval for secure, multi-tenant access.
- **Key Features**: Holistic candidate views (CV + AI Analysis + Shortlist rankings), multi-turn chat sessions.

### 3. Frontend (Vue.js)
A modern, responsive dashboard for recruiters to manage the entire hiring lifecycle.
- **Tech Stack**: Vue 3, Vite, Vue Router, Axios.
- **Key Features**: Job management, bulk CV uploads, interactive screening results, and an integrated AI chat interface.

## 📂 Project Structure

```text
.
├── backend/
│   ├── platform/       # Node.js Express API (Management & AI Screening)
│   └── RAG/            # Python FastAPI RAG Service (Search & Chat)
├── frontend/           # Vue.js 3 Web Application

```

## 🚦 Getting Started

### Prerequisites
- Node.js (v18+)
- Python (v3.12+)
- MongoDB instance (Local or Atlas)
- ChromaDB Cloud account
- API Keys: Google Gemini (required for RAG), OpenAI/Anthropic (optional for Platform).

### 🔧 Installation & Setup

#### 1. Backend Platform
```bash
cd backend/platform
npm install
# Create a .env file and configure:
# PORT=7000
# MONGO_URI=your_mongodb_uri
# JWT_SECRET=your_super_secret_key
# OPENAI_API_KEY, ANTHROPIC_API_KEY, or GEMINI_API_KEY
npm run dev
```

#### 2. RAG System
```bash
cd backend/RAG
python -m venv venv
source venv/bin/activate
pip install -r requirements.txt
# Create a .env file and configure:
# GEMINI_API_KEY, CHROMA_API_KEY, CHROMA_TENANT, CHROMA_DATABASE, MONGODB_URI
uvicorn api:app --port 8001
```

#### 3. Frontend
```bash
cd frontend
npm install
npm run dev
```

## ✨ Key Features

- **🔐 Robust Access Control**: Secure authentication and metadata-level filtering in the vector database ensures data privacy.
- **📄 Document Intelligence**: Automatic text extraction from PDFs and section-aware processing for higher AI accuracy.
- **🤖 Multi-Model AI**: Choose between GPT-4, Claude, or Gemini for candidate analysis.
- **⏱️ Async Workers**: Heavy AI processing is handled in the background with real-time progress notifications.
- **💬 RAG-Powered Chat**: Move beyond keyword search with an assistant that understands candidate context and rankings.

---
*Developed for the Umurava AI Hackathon*
