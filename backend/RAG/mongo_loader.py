"""
mongo_loader.py — Load Documents, Analyses, and Shortlists from MongoDB.

Replaces the S3DirectoryLoader from main.py with purpose-built MongoDB loaders.
Each loader returns raw dicts (not LangChain Documents yet — chunkers handle that).
"""

from pymongo import MongoClient
from bson import ObjectId
from typing import Optional
import os

from config import MONGODB_URI, MONGODB_DB


def get_db():
    client = MongoClient(MONGODB_URI)
    return client[MONGODB_DB]


# ─── Helpers ──────────────────────────────────────────────────────────────────

def _str(val) -> str:
    """Safely convert ObjectId / None to string for Chroma metadata."""
    if val is None:
        return "none"
    return str(val)


def _safe_str(val, fallback: str = "") -> str:
    if val is None:
        return fallback
    return str(val).strip()


def _list_to_str(lst: list, sep: str = ", ") -> str:
    """Flatten a list of strings to a single string."""
    if not lst:
        return ""
    return sep.join(str(x) for x in lst if x)


# ─── Document (CV) Loader ─────────────────────────────────────────────────────

def load_pending_documents(db, user_id: Optional[str] = None) -> list[dict]:
    """
    Load CV documents whose embeddingStatus is 'pending'.
    When user_id is given, scopes to a single user (used by per-user sync).
    """
    query: dict = {"embeddingStatus": "pending"}
    if user_id:
        query["user"] = ObjectId(user_id)

    docs = list(
        db["documents"].find(query, {
            "_id": 1, "user": 1, "job": 1,
            "originalName": 1, "mimeType": 1, "size": 1,
            "text": 1, "jobDescription": 1,
            "talentProfile": 1, "extractionMeta": 1,
            "createdAt": 1, "updatedAt": 1,
        })
    )
    return docs


def load_documents_for_job(db, user_id: str, job_id: str) -> list[dict]:
    """Load all CV documents linked to a specific job (for re-indexing a job)."""
    return list(
        db["documents"].find(
            {"user": ObjectId(user_id), "job": ObjectId(job_id)},
            {
                "_id": 1, "user": 1, "job": 1,
                "originalName": 1, "text": 1, "jobDescription": 1,
                "talentProfile": 1, "extractionMeta": 1,
                "createdAt": 1, "updatedAt": 1,
            }
        )
    )


def load_document_by_id(db, doc_id: str) -> Optional[dict]:
    return db["documents"].find_one(
        {"_id": ObjectId(doc_id)},
        {
            "_id": 1, "user": 1, "job": 1,
            "originalName": 1, "text": 1, "jobDescription": 1,
            "talentProfile": 1,
        }
    )


# ─── Analysis Loader ──────────────────────────────────────────────────────────

def load_analyses_for_documents(db, doc_ids: list[str]) -> list[dict]:
    """Load completed analyses for a list of document IDs."""
    object_ids = [ObjectId(d) for d in doc_ids]
    return list(
        db["analyses"].find(
            {"document": {"$in": object_ids}, "status": "done"},
            {
                "_id": 1, "document": 1, "job": 1, "status": 1,
                "summary": 1, "keyPoints": 1, "sentiment": 1,
                "keywords": 1, "questions": 1,
                "resumeScore": 1, "matchingSkills": 1,
                "skillGaps": 1, "recommendations": 1,
                "talentProfile": 1,
                "processedAt": 1, "createdAt": 1, "updatedAt": 1,
            }
        )
    )


def load_analysis_by_doc_id(db, doc_id: str) -> Optional[dict]:
    return db["analyses"].find_one(
        {"document": ObjectId(doc_id), "status": "done"},
        {
            "_id": 1, "document": 1, "job": 1,
            "summary": 1, "keyPoints": 1, "sentiment": 1,
            "keywords": 1, "questions": 1,
            "resumeScore": 1, "matchingSkills": 1,
            "skillGaps": 1, "recommendations": 1,
            "talentProfile": 1, "processedAt": 1,
        }
    )


def load_unindexed_analyses(db, user_id: Optional[str] = None) -> list[dict]:
    """
    Load analyses that have no corresponding embedding yet.
    We track this via a custom flag 'embeddingStatus' on the analysis collection.
    (You can add this field to Analysis schema — or we just re-index on processedAt delta.)
    """
    query: dict = {"status": "done", "embeddingIndexed": {"$ne": True}}
    if user_id:
        # Join via document to scope by user — use aggregation
        pipeline = [
            {"$match": {"status": "done", "embeddingIndexed": {"$ne": True}}},
            {
                "$lookup": {
                    "from": "documents",
                    "localField": "document",
                    "foreignField": "_id",
                    "as": "doc",
                }
            },
            {"$unwind": "$doc"},
            {"$match": {"doc.user": ObjectId(user_id)}},
            {
                "$project": {
                    "_id": 1, "document": 1, "job": 1, "summary": 1,
                    "keyPoints": 1, "sentiment": 1, "keywords": 1,
                    "questions": 1, "resumeScore": 1, "matchingSkills": 1,
                    "skillGaps": 1, "recommendations": 1, "talentProfile": 1,
                    "processedAt": 1, "doc.user": 1,
                }
            },
        ]
        return list(db["analyses"].aggregate(pipeline))
    return list(db["analyses"].find(query))


# ─── Shortlist Loader ─────────────────────────────────────────────────────────

def load_shortlists_for_job(db, user_id: str, job_id: str) -> list[dict]:
    """Load all shortlists for a job (usually just the latest matters)."""
    return list(
        db["shortlists"].find(
            {"user": ObjectId(user_id), "job": ObjectId(job_id)},
            {
                "_id": 1, "user": 1, "job": 1,
                "jobDescription": 1, "topN": 1, "totalCandidates": 1,
                "evaluationSummary": 1, "shortlist": 1,
                "evaluatedAt": 1, "createdAt": 1,
            }
        ).sort("createdAt", -1)
    )


def load_latest_shortlist_for_job(db, user_id: str, job_id: str) -> Optional[dict]:
    return db["shortlists"].find_one(
        {"user": ObjectId(user_id), "job": ObjectId(job_id)},
        sort=[("createdAt", -1)]
    )


def load_unindexed_shortlists(db, user_id: Optional[str] = None) -> list[dict]:
    query: dict = {"embeddingIndexed": {"$ne": True}}
    if user_id:
        query["user"] = ObjectId(user_id)
    return list(db["shortlists"].find(query))


# ─── Job Loader (metadata enrichment) ────────────────────────────────────────

def load_job(db, job_id: str) -> Optional[dict]:
    return db["jobs"].find_one(
        {"_id": ObjectId(job_id)},
        {"_id": 1, "user": 1, "title": 1, "description": 1, "status": 1,
         "requiredSkills": 1, "preferredSkills": 1, "seniority": 1}
    )


# ─── Status Updates ───────────────────────────────────────────────────────────

def mark_document_embedded(db, doc_id: str):
    """Update embeddingStatus → 'ready' on the Document after successful indexing."""
    db["documents"].update_one(
        {"_id": ObjectId(doc_id)},
        {"$set": {"embeddingStatus": "ready"}}
    )


def mark_document_embedding_failed(db, doc_id: str):
    db["documents"].update_one(
        {"_id": ObjectId(doc_id)},
        {"$set": {"embeddingStatus": "failed"}}
    )


def mark_analysis_indexed(db, analysis_id: str):
    db["analyses"].update_one(
        {"_id": ObjectId(analysis_id)},
        {"$set": {"embeddingIndexed": True}}
    )


def mark_shortlist_indexed(db, shortlist_id: str):
    db["shortlists"].update_one(
        {"_id": ObjectId(shortlist_id)},
        {"$set": {"embeddingIndexed": True}}
    )
