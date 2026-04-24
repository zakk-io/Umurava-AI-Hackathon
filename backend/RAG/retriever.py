"""
retriever.py — Access-controlled retrieval from ChromaDB.

Every query is scoped to a user_id and optionally a job_id.
This ensures HR can only retrieve data from their own jobs.

Query modes:
  retrieve()          → general semantic search (any chunk type)
  retrieve_for_job()  → scoped to a single job
  retrieve_candidate()→ scoped to a specific candidate name
  retrieve_by_type()  → filter by chunk_type (cv_skills, analysis_score, etc.)
  retrieve_shortlist()→ only shortlist chunks for a job

All modes use ChromaDB where-filter metadata — no post-hoc filtering needed.
"""

from typing import Optional
from langchain_core.documents import Document
from config import vector_store, DEFAULT_TOP_K


# ─── Filter builders ──────────────────────────────────────────────────────────

def _user_filter(user_id: str) -> dict:
    return {"user_id": str(user_id)}


def _job_filter(user_id: str, job_id: str) -> dict:
    return {
        "$and": [
            {"user_id": str(user_id)},
            {"job_id":  str(job_id)},
        ]
    }


def _candidate_filter(user_id: str, candidate_name: str, job_id: Optional[str] = None) -> dict:
    conditions = [
        {"user_id":        str(user_id)},
        {"candidate_name": str(candidate_name)},
    ]
    if job_id:
        conditions.append({"job_id": str(job_id)})
    return {"$and": conditions}


def _type_filter(user_id: str, chunk_type: str, job_id: Optional[str] = None) -> dict:
    conditions = [
        {"user_id":    str(user_id)},
        {"chunk_type": str(chunk_type)},
    ]
    if job_id:
        conditions.append({"job_id": str(job_id)})
    return {"$and": conditions}


def _source_filter(user_id: str, chunk_source: str, job_id: Optional[str] = None) -> dict:
    conditions = [
        {"user_id":      str(user_id)},
        {"chunk_source": str(chunk_source)},
    ]
    if job_id:
        conditions.append({"job_id": str(job_id)})
    return {"$and": conditions}


# ─── Core retrieval ───────────────────────────────────────────────────────────

def retrieve(
    query: str,
    user_id: str,
    job_id: Optional[str] = None,
    k: int = DEFAULT_TOP_K,
) -> list[Document]:
    """
    General-purpose retrieval. Scoped to user_id, optionally narrowed by job_id.
    Returns up to k most relevant chunks.
    """
    where = _job_filter(user_id, job_id) if job_id else _user_filter(user_id)
    return vector_store.similarity_search(query, k=k, filter=where)


def retrieve_for_job(
    query: str,
    user_id: str,
    job_id: str,
    k: int = DEFAULT_TOP_K,
) -> list[Document]:
    """Retrieve chunks scoped strictly to one job."""
    return vector_store.similarity_search(
        query, k=k, filter=_job_filter(user_id, job_id)
    )


def retrieve_candidate(
    query: str,
    user_id: str,
    candidate_name: str,
    job_id: Optional[str] = None,
    k: int = DEFAULT_TOP_K,
) -> list[Document]:
    """
    Retrieve chunks for a specific candidate.
    Useful for deep-dives: "Tell me more about Alice's projects".
    """
    where = _candidate_filter(user_id, candidate_name, job_id)
    return vector_store.similarity_search(query, k=k, filter=where)


def retrieve_by_type(
    query: str,
    user_id: str,
    chunk_type: str,
    job_id: Optional[str] = None,
    k: int = DEFAULT_TOP_K,
) -> list[Document]:
    """
    Filter by a specific chunk_type.

    Useful chunk_type values:
      cv_identity, cv_skills, cv_experience, cv_education,
      cv_project, cv_certifications, cv_raw_text,
      analysis_overview, analysis_score, analysis_questions,
      shortlist_summary, shortlist_candidate
    """
    where = _type_filter(user_id, chunk_type, job_id)
    return vector_store.similarity_search(query, k=k, filter=where)


def retrieve_shortlist(
    query: str,
    user_id: str,
    job_id: str,
    k: int = DEFAULT_TOP_K,
) -> list[Document]:
    """Retrieve only shortlist chunks for a job (rankings, scores, reasoning)."""
    where = _source_filter(user_id, "shortlist", job_id)
    return vector_store.similarity_search(query, k=k, filter=where)


def retrieve_cv_sections(
    query: str,
    user_id: str,
    job_id: Optional[str] = None,
    k: int = DEFAULT_TOP_K,
) -> list[Document]:
    """Retrieve only raw CV section chunks (excludes analysis and shortlist)."""
    where = _source_filter(user_id, "document", job_id)
    return vector_store.similarity_search(query, k=k, filter=where)


def retrieve_analyses(
    query: str,
    user_id: str,
    job_id: Optional[str] = None,
    k: int = DEFAULT_TOP_K,
) -> list[Document]:
    """Retrieve only AI analysis chunks (scores, fit assessments, questions)."""
    where = _source_filter(user_id, "analysis", job_id)
    return vector_store.similarity_search(query, k=k, filter=where)


# ─── Smart multi-source retrieval for chat ────────────────────────────────────

def retrieve_for_chat(
    query: str,
    user_id: str,
    job_id: Optional[str] = None,
    k: int = DEFAULT_TOP_K,
) -> list[Document]:
    """
    Intelligent multi-source retrieval for the chat interface.

    Strategy:
    - If the query mentions ranking/shortlist keywords → also fetch shortlist chunks
    - If it mentions scoring/skills/gaps → also fetch analysis chunks
    - Always include CV section chunks for factual grounding
    - Deduplicate by chunk_id before returning

    This gives the LLM a rich, balanced context window.
    """
    SHORTLIST_KEYWORDS  = {"rank", "ranked", "shortlist", "top", "best", "recommend", "score"}
    ANALYSIS_KEYWORDS   = {"score", "skill", "gap", "match", "assessment", "fit", "strength",
                           "weakness", "recommendation", "interview", "question"}
    CANDIDATE_KEYWORDS  = {"candidate", "applicant", "resume", "cv", "experience",
                           "education", "project", "certification", "language"}

    q_lower = query.lower()
    has_shortlist = any(w in q_lower for w in SHORTLIST_KEYWORDS)
    has_analysis  = any(w in q_lower for w in ANALYSIS_KEYWORDS)

    chunks_per_source = max(k // 2, 4)
    seen_ids: set     = set()
    results: list     = []

    def _add(docs):
        for d in docs:
            cid = d.metadata.get("chunk_id", "")
            if cid not in seen_ids:
                seen_ids.add(cid)
                results.append(d)

    # Always search general (CV + analysis + shortlist)
    _add(retrieve(query, user_id, job_id, k=k))

    # Targeted top-up passes
    if has_shortlist:
        _add(retrieve_shortlist(query, user_id, job_id or "", k=chunks_per_source))

    if has_analysis:
        _add(retrieve_analyses(query, user_id, job_id, k=chunks_per_source))

    # Return capped at MAX_CONTEXT_CHUNKS
    from config import MAX_CONTEXT_CHUNKS
    return results[:MAX_CONTEXT_CHUNKS]


# ─── Debug helper ─────────────────────────────────────────────────────────────

def explain_chunks(chunks: list[Document]) -> None:
    """Pretty-print retrieved chunks (useful during development)."""
    print(f"\n{'─'*60}")
    print(f"  {len(chunks)} chunks retrieved")
    print(f"{'─'*60}")
    for i, c in enumerate(chunks):
        m = c.metadata
        print(
            f"\n[{i+1}] type={m.get('chunk_type','?')} | "
            f"candidate={m.get('candidate_name','?')} | "
            f"source={m.get('chunk_source','?')} | "
            f"job={m.get('job_id','?')}"
        )
        print(c.page_content[:200] + ("…" if len(c.page_content) > 200 else ""))
    print(f"\n{'─'*60}\n")