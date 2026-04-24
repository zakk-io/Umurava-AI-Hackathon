"""
chunkers.py — Chunking strategies for CV Documents, Analyses, and Shortlists.

Design principles:
  - CV Documents   → section-based chunking (identity, skills, per-experience, education,
                      per-project, certifications) + raw-text fallback via
                      RecursiveCharacterTextSplitter for anything the structured
                      extraction missed.
  - Analyses       → insight chunking (overview/sentiment, score breakdown,
                      interview questions) so HR can query scored intelligence.
  - Shortlists     → per-candidate ranking chunks + overall evaluation summary,
                      so HR can ask "who ranked #1?" or "compare top candidates".

Every chunk carries access-control metadata:
  user_id, job_id  → enforced at query time (HR only sees their own data)
  chunk_source     → "document" | "analysis" | "shortlist"
  chunk_type       → fine-grained label (cv_skills, analysis_score, shortlist_candidate …)
  doc_id, candidate_name, … → enable targeted filtering

Chunk IDs are deterministic so re-indexing is idempotent (safe upsert).
"""

import re
from langchain_core.documents import Document
from langchain_text_splitters import RecursiveCharacterTextSplitter
from mongo_loader import _str, _safe_str, _list_to_str


# ─── Raw-text fallback splitter (mirrors chunk_manual from main.py) ───────────
_raw_splitter = RecursiveCharacterTextSplitter(
    chunk_size=600,
    chunk_overlap=150,
    length_function=len,
    is_separator_regex=False,
)


# ══════════════════════════════════════════════════════════════════════════════
# SECTION 1 — CV DOCUMENT CHUNKING
# ══════════════════════════════════════════════════════════════════════════════

def chunk_cv_document(doc: dict) -> list[Document]:
    """
    Produce all LangChain Document chunks for a single MongoDB Document (CV).

    Strategy:
      1. Structured section chunks from talentProfile (high signal, dense context).
      2. Raw-text fallback chunks from doc.text (catches info missed by extraction).

    Returns a flat list of LangChain Documents ready for embedding.
    """
    chunks: list[Document] = []

    doc_id     = _str(doc.get("_id"))
    user_id    = _str(doc.get("user"))
    job_id     = _str(doc.get("job"))
    file_name  = _safe_str(doc.get("originalName"), "unknown.pdf")

    # ── Shared base metadata (access control + provenance) ────────────────────
    base_meta = {
        "user_id":      user_id,
        "job_id":       job_id,
        "doc_id":       doc_id,
        "chunk_source": "document",
        "file_name":    file_name,
    }

    tp = doc.get("talentProfile") or {}
    basic = tp.get("basicInfo") or {}

    # Derive candidate name once — used across all chunks for this CV
    first     = _safe_str(basic.get("firstName"))
    last      = _safe_str(basic.get("lastName"))
    candidate = f"{first} {last}".strip() or file_name

    # ── 1a. Identity chunk ────────────────────────────────────────────────────
    #  Name, headline, location, availability — the "who is this person" chunk.
    avail    = tp.get("availability") or {}
    socials  = tp.get("socialLinks")  or {}
    links_str = ", ".join(
        f"{k}: {v}" for k, v in socials.items() if v
    )

    identity_parts = [
        f"Candidate: {candidate}",
        f"Email: {_safe_str(basic.get('email'))}",
        f"Location: {_safe_str(basic.get('location'))}",
        f"Headline: {_safe_str(basic.get('headline'))}",
        f"Bio: {_safe_str(basic.get('bio'))}",
        f"Availability: {_safe_str(avail.get('status'))} | "
        f"{_safe_str(avail.get('type'))}",
    ]
    if links_str:
        identity_parts.append(f"Social links: {links_str}")

    chunks.append(Document(
        page_content="\n".join(p for p in identity_parts if p.split(": ", 1)[-1]),
        metadata={
            **base_meta,
            "chunk_type":     "cv_identity",
            "candidate_name": candidate,
            "chunk_id":       f"doc_{doc_id}_identity",
        },
    ))

    # ── 1b. Skills & Languages chunk ─────────────────────────────────────────
    #  All skills with level + years, all languages — powers skill-match queries.
    skills_list = tp.get("skills") or []
    langs_list  = tp.get("languages") or []

    if skills_list or langs_list:
        skill_lines = [
            f"- {s.get('name', '')} ({s.get('level', 'Intermediate')}, "
            f"{s.get('yearsOfExperience', 0)} yrs)"
            for s in skills_list if s.get("name")
        ]
        lang_lines = [
            f"- {l.get('name', '')} ({l.get('proficiency', 'Conversational')})"
            for l in langs_list if l.get("name")
        ]

        content = f"Candidate: {candidate}\n\nSkills:\n"
        if skill_lines:
            content += "\n".join(skill_lines)
        if lang_lines:
            content += f"\n\nLanguages:\n" + "\n".join(lang_lines)

        chunks.append(Document(
            page_content=content,
            metadata={
                **base_meta,
                "chunk_type":     "cv_skills",
                "candidate_name": candidate,
                "chunk_id":       f"doc_{doc_id}_skills",
            },
        ))

    # ── 1c. Work Experience chunks (one per role) ─────────────────────────────
    #  Each job entry is a separate chunk so "React experience at Acme" retrieves
    #  the right role without noise from other employers.
    for i, exp in enumerate(tp.get("experience") or []):
        company  = _safe_str(exp.get("company"))
        role     = _safe_str(exp.get("role"))
        start    = _safe_str(exp.get("startDate"))
        end      = _safe_str(exp.get("endDate"), "Present" if exp.get("isCurrent") else "")
        desc     = _safe_str(exp.get("description"))
        techs    = _list_to_str(exp.get("technologies") or [])
        period   = f"{start} – {end}".strip(" –")

        if not (company or role):
            continue

        content = (
            f"Candidate: {candidate}\n"
            f"Work Experience #{i+1}\n"
            f"Role: {role} at {company}\n"
            f"Period: {period}\n"
            f"Technologies: {techs}\n"
            f"Description: {desc}"
        )
        chunks.append(Document(
            page_content=content,
            metadata={
                **base_meta,
                "chunk_type":     "cv_experience",
                "candidate_name": candidate,
                "company":        company,
                "role":           role,
                "chunk_id":       f"doc_{doc_id}_exp_{i}",
            },
        ))

    # ── 1d. Education chunk ───────────────────────────────────────────────────
    edu_list = tp.get("education") or []
    if edu_list:
        edu_lines = []
        for e in edu_list:
            inst   = _safe_str(e.get("institution"))
            degree = _safe_str(e.get("degree"))
            field  = _safe_str(e.get("fieldOfStudy"))
            years  = f"{e.get('startYear', '')}–{e.get('endYear', '')}".strip("–")
            edu_lines.append(f"- {degree} in {field}, {inst} ({years})")

        chunks.append(Document(
            page_content=f"Candidate: {candidate}\n\nEducation:\n" + "\n".join(edu_lines),
            metadata={
                **base_meta,
                "chunk_type":     "cv_education",
                "candidate_name": candidate,
                "chunk_id":       f"doc_{doc_id}_education",
            },
        ))

    # ── 1e. Project chunks (one per project) ──────────────────────────────────
    for i, proj in enumerate(tp.get("projects") or []):
        name  = _safe_str(proj.get("name"))
        desc  = _safe_str(proj.get("description"))
        techs = _list_to_str(proj.get("technologies") or [])
        role  = _safe_str(proj.get("role"))
        link  = _safe_str(proj.get("link"))

        if not name:
            continue

        content = (
            f"Candidate: {candidate}\n"
            f"Project: {name}\n"
            f"Role: {role}\n"
            f"Technologies: {techs}\n"
            f"Description: {desc}"
        )
        if link:
            content += f"\nLink: {link}"

        chunks.append(Document(
            page_content=content,
            metadata={
                **base_meta,
                "chunk_type":     "cv_project",
                "candidate_name": candidate,
                "project_name":   name,
                "chunk_id":       f"doc_{doc_id}_project_{i}",
            },
        ))

    # ── 1f. Certifications chunk ──────────────────────────────────────────────
    certs_list = tp.get("certifications") or []
    if certs_list:
        cert_lines = [
            f"- {c.get('name', '')} by {c.get('issuer', '')} ({c.get('issueDate', '')})"
            for c in certs_list if c.get("name")
        ]
        chunks.append(Document(
            page_content=(
                f"Candidate: {candidate}\n\nCertifications:\n"
                + "\n".join(cert_lines)
            ),
            metadata={
                **base_meta,
                "chunk_type":     "cv_certifications",
                "candidate_name": candidate,
                "chunk_id":       f"doc_{doc_id}_certifications",
            },
        ))

    # ── 1g. Raw-text fallback (RecursiveCharacterTextSplitter) ───────────────
    #  Handles information the structured extraction might have missed:
    #  volunteer work, hobbies, custom sections, unusual formatting.
    raw_text = _safe_str(doc.get("text"))
    if raw_text and len(raw_text) > 100:
        raw_chunks = _raw_splitter.split_text(raw_text)
        for i, chunk_text in enumerate(raw_chunks):
            chunks.append(Document(
                page_content=f"CV raw text — {candidate}:\n{chunk_text}",
                metadata={
                    **base_meta,
                    "chunk_type":     "cv_raw_text",
                    "candidate_name": candidate,
                    "chunk_id":       f"doc_{doc_id}_raw_{i}",
                },
            ))

    return chunks


# ══════════════════════════════════════════════════════════════════════════════
# SECTION 2 — ANALYSIS CHUNKING
# ══════════════════════════════════════════════════════════════════════════════

def chunk_analysis(analysis: dict, doc: dict) -> list[Document]:
    """
    Chunk an AI Analysis record into retrievable insights.

    Three chunks per analysis:
      overview   → summary + key points + sentiment + keywords
      score      → resumeScore + matchingSkills + skillGaps + recommendations
      questions  → suggested interview questions (HR reference)

    The doc argument provides candidate name, user_id, job_id for metadata.
    """
    chunks: list[Document] = []

    analysis_id = _str(analysis.get("_id"))
    doc_id      = _str(doc.get("_id") if doc else analysis.get("document"))
    user_id     = _str(doc.get("user") if doc else "none")
    job_id      = _str(analysis.get("job") or (doc.get("job") if doc else None))

    tp      = analysis.get("talentProfile") or {}
    basic   = tp.get("basicInfo") or {}
    first   = _safe_str(basic.get("firstName"))
    last    = _safe_str(basic.get("lastName"))
    candidate = (
        f"{first} {last}".strip()
        or _safe_str(doc.get("originalName") if doc else "", "Unknown")
    )

    base_meta = {
        "user_id":        user_id,
        "job_id":         job_id,
        "doc_id":         doc_id,
        "analysis_id":    analysis_id,
        "chunk_source":   "analysis",
        "candidate_name": candidate,
    }

    # ── 2a. Overview chunk ────────────────────────────────────────────────────
    #  The "summary card" — used when HR asks "tell me about this candidate".
    sentiment      = analysis.get("sentiment") or {}
    sentiment_str  = (
        f"{_safe_str(sentiment.get('label'))} "
        f"(score: {sentiment.get('score', '')})"
    ).strip()
    keywords_str   = _list_to_str(analysis.get("keywords") or [])
    key_points_str = "\n".join(
        f"- {p}" for p in (analysis.get("keyPoints") or []) if p
    )

    overview_content = (
        f"Candidate: {candidate}\n"
        f"AI Analysis Overview\n\n"
        f"Summary: {_safe_str(analysis.get('summary'))}\n\n"
        f"Key Points:\n{key_points_str}\n\n"
        f"Sentiment: {sentiment_str}\n"
        f"Keywords: {keywords_str}"
    )
    chunks.append(Document(
        page_content=overview_content,
        metadata={
            **base_meta,
            "chunk_type": "analysis_overview",
            "chunk_id":   f"analysis_{analysis_id}_overview",
        },
    ))

    # ── 2b. Score & Fit chunk ─────────────────────────────────────────────────
    #  Quantitative assessment — used when HR asks "what score did X get?"
    #  or "who has Python in matching skills?".
    score             = analysis.get("resumeScore")
    matching_skills   = _list_to_str(analysis.get("matchingSkills") or [])
    skill_gaps        = _list_to_str(analysis.get("skillGaps")       or [])
    recommendations   = "\n".join(
        f"- {r}" for r in (analysis.get("recommendations") or []) if r
    )

    score_content = (
        f"Candidate: {candidate}\n"
        f"AI Scoring & Fit Assessment\n\n"
        f"Resume Score: {score}/100\n"
        f"Matching Skills: {matching_skills}\n"
        f"Skill Gaps: {skill_gaps}\n\n"
        f"Recommendations:\n{recommendations}"
    )
    chunks.append(Document(
        page_content=score_content,
        metadata={
            **base_meta,
            "chunk_type":   "analysis_score",
            "resume_score": int(score) if score is not None else -1,
            "chunk_id":     f"analysis_{analysis_id}_score",
        },
    ))

    # ── 2c. Interview Questions chunk ─────────────────────────────────────────
    questions = analysis.get("questions") or []
    if questions:
        q_lines = "\n".join(f"{i+1}. {q}" for i, q in enumerate(questions) if q)
        chunks.append(Document(
            page_content=(
                f"Candidate: {candidate}\n"
                f"Suggested Interview Questions\n\n"
                f"{q_lines}"
            ),
            metadata={
                **base_meta,
                "chunk_type": "analysis_questions",
                "chunk_id":   f"analysis_{analysis_id}_questions",
            },
        ))

    return chunks


# ══════════════════════════════════════════════════════════════════════════════
# SECTION 3 — SHORTLIST CHUNKING
# ══════════════════════════════════════════════════════════════════════════════

def chunk_shortlist(shortlist: dict) -> list[Document]:
    """
    Chunk a Shortlist record into:
      summary           → overall evaluation summary for the job
      candidate_N       → one chunk per ranked candidate (rank, score, breakdown,
                          strengths, gaps, reasoning, recommendation)

    HR can then ask:
      "Who are the top 3 candidates for this job?"
      "Why was Alice ranked #2?"
      "Which candidates were Strongly Recommended?"
    """
    chunks: list[Document] = []

    shortlist_id = _str(shortlist.get("_id"))
    user_id      = _str(shortlist.get("user"))
    job_id       = _str(shortlist.get("job"))

    base_meta = {
        "user_id":      user_id,
        "job_id":       job_id,
        "shortlist_id": shortlist_id,
        "chunk_source": "shortlist",
    }

    # ── 3a. Evaluation Summary chunk ──────────────────────────────────────────
    summary_content = (
        f"Job Shortlist Summary\n\n"
        f"Evaluation Summary: {_safe_str(shortlist.get('evaluationSummary'))}\n"
        f"Total Candidates Evaluated: {shortlist.get('totalCandidates', 'N/A')}\n"
        f"Top N Requested: {shortlist.get('topN', 'N/A')}\n"
        f"Evaluated At: {shortlist.get('evaluatedAt', '')}\n\n"
        f"Job Description (excerpt): "
        f"{_safe_str(shortlist.get('jobDescription', ''))[:500]}"
    )
    chunks.append(Document(
        page_content=summary_content,
        metadata={
            **base_meta,
            "chunk_type": "shortlist_summary",
            "chunk_id":   f"shortlist_{shortlist_id}_summary",
        },
    ))

    # ── 3b. Per-candidate ranking chunks ─────────────────────────────────────
    for entry in (shortlist.get("shortlist") or []):
        rank       = entry.get("rank", "?")
        name       = _safe_str(entry.get("candidateName"), "Unknown")
        score      = entry.get("matchScore", "N/A")
        doc_id     = _str(entry.get("docId"))
        analysis_id = _str(entry.get("analysisId"))

        breakdown  = entry.get("scoreBreakdown") or {}
        bd_str = (
            f"  Skills Match:   {breakdown.get('skillsMatch', 'N/A')}/35\n"
            f"  Experience:     {breakdown.get('experience', 'N/A')}/25\n"
            f"  Education:      {breakdown.get('education', 'N/A')}/15\n"
            f"  Role Relevance: {breakdown.get('roleRelevance', 'N/A')}/15\n"
            f"  Communication:  {breakdown.get('communication', 'N/A')}/10"
        )

        strengths = "\n".join(
            f"  + {s}" for s in (entry.get("strengths") or []) if s
        )
        gaps = "\n".join(
            f"  - {g}" for g in (entry.get("gaps") or []) if g
        )
        recs = "\n".join(
            f"  • {r}" for r in (entry.get("recommendations") or []) if r
        )

        content = (
            f"Shortlist Entry — Rank #{rank}\n"
            f"Candidate: {name}\n"
            f"Match Score: {score}/100\n"
            f"Final Recommendation: {_safe_str(entry.get('finalRecommendation'))}\n\n"
            f"Score Breakdown:\n{bd_str}\n\n"
            f"Strengths:\n{strengths or '  None listed'}\n\n"
            f"Gaps:\n{gaps or '  None listed'}\n\n"
            f"Reasoning: {_safe_str(entry.get('reasoning'))}\n\n"
            f"HR Recommendations:\n{recs or '  None listed'}"
        )
        chunks.append(Document(
            page_content=content,
            metadata={
                **base_meta,
                "chunk_type":        "shortlist_candidate",
                "candidate_name":    name,
                "candidate_rank":    int(rank) if str(rank).isdigit() else 99,
                "match_score":       float(score) if isinstance(score, (int, float)) else -1.0,
                "final_rec":         _safe_str(entry.get("finalRecommendation")),
                "doc_id":            doc_id,
                "analysis_id":       analysis_id,
                "chunk_id":          f"shortlist_{shortlist_id}_candidate_{rank}",
            },
        ))

    return chunks


# ══════════════════════════════════════════════════════════════════════════════
# SECTION 4 — DISPATCH HELPERS
# ══════════════════════════════════════════════════════════════════════════════

def chunk_all_for_document(doc: dict, analysis: dict = None) -> list[Document]:
    """
    Convenience: chunk a CV document + its analysis in one call.
    Returns all chunks ready for embedding.
    """
    chunks = chunk_cv_document(doc)
    if analysis:
        chunks.extend(chunk_analysis(analysis, doc))
    return chunks
