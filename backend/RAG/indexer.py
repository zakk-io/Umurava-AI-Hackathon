"""
indexer.py — Main indexing pipeline.

Loads data from MongoDB → chunks → embeds → stores in ChromaDB.

Three entry points:
  index_pending_documents()   → sync all pending CVs (embeddingStatus='pending')
  index_job(user_id, job_id)  → (re-)index everything for one job
  index_document(doc_id)      → index / re-index a single CV + its analysis
  index_shortlist(shortlist_id) → index a single shortlist

Mirrors the add_in_batches pattern from main.py.
"""

import sys
import traceback
from typing import Optional

from config import vector_store
from mongo_loader import (
    get_db,
    load_pending_documents,
    load_documents_for_job,
    load_document_by_id,
    load_analyses_for_documents,
    load_analysis_by_doc_id,
    load_unindexed_analyses,
    load_shortlists_for_job,
    load_unindexed_shortlists,
    load_latest_shortlist_for_job,
    mark_document_embedded,
    mark_document_embedding_failed,
    mark_analysis_indexed,
    mark_shortlist_indexed,
    _str,
)
from chunkers import (
    chunk_cv_document,
    chunk_analysis,
    chunk_shortlist,
)


# ─── Batch uploader (mirrors add_in_batches from main.py) ────────────────────

def _add_in_batches(chunks, batch_size: int = 20, label: str = ""):
    """Embed and upload chunks to Chroma in batches. Returns count uploaded."""
    if not chunks:
        return 0

    # Chroma requires unique IDs for upsert deduplication
    ids = [c.metadata.get("chunk_id", f"chunk_{i}") for i, c in enumerate(chunks)]
    texts     = [c.page_content for c in chunks]
    metadatas = [c.metadata     for c in chunks]

    uploaded = 0
    for i in range(0, len(chunks), batch_size):
        batch_ids   = ids[i:i+batch_size]
        batch_texts = texts[i:i+batch_size]
        batch_metas = metadatas[i:i+batch_size]

        # Use add_texts with IDs for deterministic upsert
        vector_store.add_texts(
            texts=batch_texts,
            metadatas=batch_metas,
            ids=batch_ids,
        )
        count = len(batch_ids)
        uploaded += count
        tag = f" [{label}]" if label else ""
        print(f"  ✅ Uploaded batch {i//batch_size + 1}{tag} ({count} chunks)")

    return uploaded


def _delete_document_chunks(doc_id: str):
    """Remove all existing chunks for a document before re-indexing."""
    try:
        vector_store._collection.delete(
            where={"doc_id": _str(doc_id)}
        )
    except Exception as e:
        print(f"  ⚠️  Could not delete old chunks for doc {doc_id}: {e}")


def _delete_shortlist_chunks(shortlist_id: str):
    try:
        vector_store._collection.delete(
            where={"shortlist_id": _str(shortlist_id)}
        )
    except Exception as e:
        print(f"  ⚠️  Could not delete old shortlist chunks {shortlist_id}: {e}")


# ─── Single Document ──────────────────────────────────────────────────────────

def index_document(doc_id: str, db=None) -> dict:
    """
    Index (or re-index) a single CV document plus its completed analysis.
    Updates embeddingStatus on the MongoDB document.

    Returns { ok, chunks_indexed, error? }
    """
    db = db or get_db()

    doc = load_document_by_id(db, doc_id)
    if not doc:
        return {"ok": False, "error": f"Document {doc_id} not found"}

    analysis = load_analysis_by_doc_id(db, doc_id)
    candidate = (
        (doc.get("talentProfile") or {})
        .get("basicInfo", {})
    )
    name = (
        f"{candidate.get('firstName','')} {candidate.get('lastName','')}".strip()
        or doc.get("originalName", doc_id)
    )
    print(f"\n📄 Indexing CV: {name} (doc_id={doc_id})")

    try:
        # Delete stale chunks before re-indexing
        _delete_document_chunks(doc_id)

        # Build chunks
        from chunkers import chunk_all_for_document
        chunks = chunk_all_for_document(doc, analysis)

        total = _add_in_batches(chunks, label=name)

        # Update MongoDB status
        mark_document_embedded(db, doc_id)
        if analysis:
            mark_analysis_indexed(db, _str(analysis.get("_id")))

        print(f"  ✓ {total} chunks indexed for {name}")
        return {"ok": True, "chunks_indexed": total}

    except Exception as e:
        traceback.print_exc()
        mark_document_embedding_failed(db, doc_id)
        return {"ok": False, "error": str(e)}


# ─── Pending Documents (main sync entry point) ───────────────────────────────

def index_pending_documents(user_id: Optional[str] = None) -> dict:
    """
    Find all documents with embeddingStatus='pending' and index them.
    Called at startup and by a scheduled job / webhook trigger.

    Returns summary stats.
    """
    db = get_db()
    docs = load_pending_documents(db, user_id)

    if not docs:
        print("✓ No pending documents to index.")
        return {"ok": True, "indexed": 0, "failed": 0}

    print(f"\n🔄 Indexing {len(docs)} pending document(s)…")
    indexed, failed = 0, 0

    for doc in docs:
        result = index_document(_str(doc["_id"]), db)
        if result["ok"]:
            indexed += 1
        else:
            failed += 1
            print(f"  ✗ Failed: {doc.get('originalName')} — {result.get('error')}")

    # Also pick up completed analyses that aren't indexed yet
    _sync_unindexed_analyses(db, user_id)

    print(f"\n✓ Done. Indexed: {indexed}  Failed: {failed}")
    return {"ok": True, "indexed": indexed, "failed": failed}


# ─── Unindexed Analyses (analyses completed after doc was indexed) ────────────

def _sync_unindexed_analyses(db, user_id: Optional[str] = None):
    """
    Pick up any Analysis records whose embeddingIndexed flag is not True.
    This handles cases where analysis completed after the document was embedded.
    """
    analyses = load_unindexed_analyses(db, user_id)
    if not analyses:
        return

    doc_ids = [_str(a.get("document")) for a in analyses]
    docs_by_id = {
        _str(d["_id"]): d
        for d in db["documents"].find(
            {"_id": {"$in": [a.get("document") for a in analyses]}}
        )
    }

    print(f"\n🔄 Syncing {len(analyses)} unindexed analysis record(s)…")
    for analysis in analyses:
        doc_id = _str(analysis.get("document"))
        doc    = docs_by_id.get(doc_id)
        if not doc:
            continue

        try:
            chunks = chunk_analysis(analysis, doc)
            _add_in_batches(chunks, label=f"analysis_{_str(analysis['_id'])}")
            mark_analysis_indexed(db, _str(analysis["_id"]))
        except Exception as e:
            print(f"  ✗ Analysis sync failed for doc {doc_id}: {e}")


# ─── Full Job (Re-)Index ──────────────────────────────────────────────────────

def index_job(user_id: str, job_id: str) -> dict:
    """
    (Re-)index all CVs, analyses, and the latest shortlist for a job.

    Use when:
      - A new job is created and CVs uploaded
      - Job description changes (affects shortlist context)
      - Manual re-index requested by HR

    Returns summary stats.
    """
    db   = get_db()
    docs = load_documents_for_job(db, user_id, job_id)

    if not docs:
        return {"ok": False, "error": "No documents found for this job"}

    doc_ids   = [_str(d["_id"]) for d in docs]
    analyses  = load_analyses_for_documents(db, doc_ids)
    analysis_by_doc = {_str(a["document"]): a for a in analyses}

    print(f"\n🗂️  Indexing job {job_id}: {len(docs)} CVs, {len(analyses)} analyses")
    indexed, failed = 0, 0

    for doc in docs:
        doc_id   = _str(doc["_id"])
        analysis = analysis_by_doc.get(doc_id)

        try:
            _delete_document_chunks(doc_id)
            from chunkers import chunk_all_for_document
            chunks = chunk_all_for_document(doc, analysis)
            _add_in_batches(chunks, label=doc.get("originalName", doc_id))

            mark_document_embedded(db, doc_id)
            if analysis:
                mark_analysis_indexed(db, _str(analysis["_id"]))
            indexed += 1
        except Exception as e:
            mark_document_embedding_failed(db, doc_id)
            failed += 1
            print(f"  ✗ Failed: {doc.get('originalName')} — {e}")

    # Index the latest shortlist
    shortlist = load_latest_shortlist_for_job(db, user_id, job_id)
    shortlist_chunks = 0
    if shortlist:
        try:
            _delete_shortlist_chunks(_str(shortlist["_id"]))
            sl_chunks = chunk_shortlist(shortlist)
            shortlist_chunks = _add_in_batches(sl_chunks, label="shortlist")
            mark_shortlist_indexed(db, _str(shortlist["_id"]))
        except Exception as e:
            print(f"  ✗ Shortlist indexing failed: {e}")

    print(
        f"\n✓ Job {job_id} indexed: {indexed} CVs, "
        f"{shortlist_chunks} shortlist chunks. Failed: {failed}"
    )
    return {
        "ok": True,
        "cvs_indexed": indexed,
        "cvs_failed": failed,
        "shortlist_chunks": shortlist_chunks,
    }


# ─── Single Shortlist ─────────────────────────────────────────────────────────

def index_shortlist(shortlist_id: str, db=None) -> dict:
    """
    Index a shortlist after bulk analysis completes.
    Call this from your Node.js backend via a webhook / HTTP call after
    Shortlist.create() returns.
    """
    db = db or get_db()
    from bson import ObjectId

    shortlist = db["shortlists"].find_one({"_id": ObjectId(shortlist_id)})
    if not shortlist:
        return {"ok": False, "error": f"Shortlist {shortlist_id} not found"}

    try:
        _delete_shortlist_chunks(shortlist_id)
        chunks = chunk_shortlist(shortlist)
        total  = _add_in_batches(chunks, label=f"shortlist_{shortlist_id}")
        mark_shortlist_indexed(db, shortlist_id)
        return {"ok": True, "chunks_indexed": total}
    except Exception as e:
        traceback.print_exc()
        return {"ok": False, "error": str(e)}


# ─── Unindexed Shortlists sync ────────────────────────────────────────────────

def sync_unindexed_shortlists(user_id: Optional[str] = None) -> dict:
    db         = get_db()
    shortlists = load_unindexed_shortlists(db, user_id)

    if not shortlists:
        print("✓ No unindexed shortlists.")
        return {"ok": True, "indexed": 0}

    indexed = 0
    for sl in shortlists:
        result = index_shortlist(_str(sl["_id"]), db)
        if result["ok"]:
            indexed += 1

    return {"ok": True, "indexed": indexed}


# ─── CLI entry point ──────────────────────────────────────────────────────────

if __name__ == "__main__":
    """
    Usage:
      python indexer.py                        # sync all pending docs
      python indexer.py --user <user_id>       # sync for one user
      python indexer.py --job <user_id> <job_id>  # full job re-index
      python indexer.py --doc <doc_id>         # index a single doc
      python indexer.py --shortlist <sl_id>    # index a shortlist
    """
    args = sys.argv[1:]

    if not args:
        index_pending_documents()
        sync_unindexed_shortlists()

    elif args[0] == "--user" and len(args) >= 2:
        index_pending_documents(user_id=args[1])
        sync_unindexed_shortlists(user_id=args[1])

    elif args[0] == "--job" and len(args) >= 3:
        index_job(user_id=args[1], job_id=args[2])

    elif args[0] == "--doc" and len(args) >= 2:
        index_document(doc_id=args[1])

    elif args[0] == "--shortlist" and len(args) >= 2:
        index_shortlist(shortlist_id=args[1])

    else:
        print("Unknown arguments. See docstring for usage.")
        sys.exit(1)
