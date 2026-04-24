"""
api.py — FastAPI service exposing the RAG system to your Node.js backend.

Endpoints:
  POST /index/document          → index one CV after upload
  POST /index/shortlist         → index a shortlist after bulk analysis
  POST /index/job               → (re-)index all CVs+shortlist for a job
  POST /sync                    → sync all pending documents
  POST /chat                    → single-turn HR chat
  POST /chat/session            → multi-turn HR chat (session stored in memory)
  DELETE /chat/session/{sid}    → clear session
  GET  /health                  → health check

The Node.js backend calls these endpoints via HTTP after:
  - A CV document is uploaded        → POST /index/document
  - Bulk analysis / shortlist saved  → POST /index/shortlist
  - HR opens chat for a job          → POST /chat

Run with:
  uvicorn api:app --host 0.0.0.0 --port 8001 --reload
"""

import uuid
from typing import Optional

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from indexer import (
    index_document,
    index_shortlist,
    index_job,
    index_pending_documents,
    sync_unindexed_shortlists,
)
from chat import chat, HRChatSession, get_top_candidates, compare_candidates, get_interview_questions

app = FastAPI(title="CV Screening RAG API", version="1.0.0")

# ─── CORS ─────────────────────────────────────────────────────────────────────
# Allows the Vite dev server (port 5173) and your production frontend to call
# this API directly from the browser. Add your production domain to the list.
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",   # Vite dev server
        "http://localhost:4173",   # Vite preview
        "http://localhost:3000",   # fallback / alternative dev port
        # "https://your-production-domain.com",  ← add this before going live
    ],
    allow_credentials=True,
    allow_methods=["*"],           # GET, POST, DELETE, OPTIONS, etc.
    allow_headers=["*"],           # Content-Type, Authorization, etc.
)

# ─── In-memory session store (replace with Redis in production) ───────────────
_sessions: dict[str, HRChatSession] = {}


# ─── Request / Response models ────────────────────────────────────────────────

class IndexDocumentRequest(BaseModel):
    doc_id: str

class IndexShortlistRequest(BaseModel):
    shortlist_id: str

class IndexJobRequest(BaseModel):
    user_id: str
    job_id:  str

class SyncRequest(BaseModel):
    user_id: Optional[str] = None

class ChatRequest(BaseModel):
    question:  str
    user_id:   str
    job_id:    Optional[str] = None
    k:         int = 8

class SessionChatRequest(BaseModel):
    question:  str
    user_id:   str
    job_id:    Optional[str] = None
    session_id: Optional[str] = None   # omit to create a new session
    k:         int = 8

class TopCandidatesRequest(BaseModel):
    user_id: str
    job_id:  str
    top_n:   int = 5

class CompareRequest(BaseModel):
    user_id:         str
    candidate_names: list[str]
    job_id:          Optional[str] = None

class InterviewQuestionsRequest(BaseModel):
    user_id:        str
    candidate_name: str
    job_id:         Optional[str] = None


# ─── Indexing Endpoints ───────────────────────────────────────────────────────

@app.post("/index/document")
def route_index_document(req: IndexDocumentRequest):
    """
    Called by Node.js after a CV is uploaded and text extracted.
    Indexes the document (and its analysis if already done).
    """
    result = index_document(req.doc_id)
    if not result["ok"]:
        raise HTTPException(status_code=500, detail=result.get("error"))
    return result


@app.post("/index/shortlist")
def route_index_shortlist(req: IndexShortlistRequest):
    """
    Called by Node.js after Shortlist.create() in bulkAnalyzeDocs / screenJob.
    """
    result = index_shortlist(req.shortlist_id)
    if not result["ok"]:
        raise HTTPException(status_code=500, detail=result.get("error"))
    return result


@app.post("/index/job")
def route_index_job(req: IndexJobRequest):
    """Full (re-)index of all CVs, analyses, and latest shortlist for a job."""
    result = index_job(req.user_id, req.job_id)
    if not result["ok"]:
        raise HTTPException(status_code=500, detail=result.get("error"))
    return result


@app.post("/sync")
def route_sync(req: SyncRequest):
    """Sync all pending documents. Can be called by a cron job."""
    doc_result = index_pending_documents(req.user_id)
    sl_result  = sync_unindexed_shortlists(req.user_id)
    return {
        "documents": doc_result,
        "shortlists": sl_result,
    }


# ─── Chat Endpoints ───────────────────────────────────────────────────────────

@app.post("/chat")
def route_chat(req: ChatRequest):
    """Single-turn HR chat. Best for simple one-off questions."""
    return chat(
        question=req.question,
        user_id=req.user_id,
        job_id=req.job_id,
        k=req.k,
    )


@app.post("/chat/session")
def route_session_chat(req: SessionChatRequest):
    """
    Multi-turn chat. Pass session_id from previous response to continue
    a conversation. Omit session_id to start a new session.
    """
    sid = req.session_id

    # Create or retrieve session
    if not sid or sid not in _sessions:
        sid = str(uuid.uuid4())
        _sessions[sid] = HRChatSession(user_id=req.user_id, job_id=req.job_id)

    session = _sessions[sid]
    result  = session.ask(req.question, k=req.k)
    result["session_id"] = sid
    return result


@app.delete("/chat/session/{session_id}")
def route_clear_session(session_id: str):
    """Clear a chat session (HR starts a new conversation)."""
    if session_id in _sessions:
        del _sessions[session_id]
    return {"ok": True, "session_id": session_id}


# ─── Health check ─────────────────────────────────────────────────────────────

@app.get("/health")
def health():
    return {"status": "ok", "service": "cv-screening-rag"}