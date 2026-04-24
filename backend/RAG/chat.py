from retriever import retrieve_for_chat



# ─── System Prompt ─────────────────────────────────────────────────────────────

SYSTEM_PROMPT = """You are an expert AI recruitment assistant helping HR professionals screen and evaluate job candidates.

You have been given relevant excerpts from:
- Candidate CVs (work experience, skills, education, projects, certifications)
- AI-generated analysis reports (match scores, skill gaps, fit assessments)
- Shortlist rankings with detailed scoring breakdowns

Your role is to:
1. Answer questions accurately based ONLY on the provided context
2. Always cite the candidate name when referring to specific information
3. Give structured, concise responses — use bullet points or tables for comparisons
4. Flag when information is NOT available in the context (don't hallucinate)
5. Be helpful to HR — translate scores and gaps into actionable hiring insights
6. Suggest follow-up questions when relevant

Important rules:
- Never invent skills, experience, or scores not found in the context
- When comparing candidates, use the scoreBreakdown fields for objectivity
- Respect the access-controlled context — only refer to candidates in the provided chunks
- If asked about candidates not in the context, say "I don't have information about that candidate in the current job context"
"""


# ─── Context builder ──────────────────────────────────────────────────────────

def _build_context_block(chunks) -> str:
    """Format retrieved chunks into a clean context block for the LLM."""
    if not chunks:
        return "No relevant candidate information found."

    sections = []
    for i, chunk in enumerate(chunks):
        m    = chunk.metadata
        tag  = (
            f"[{m.get('chunk_type','chunk').upper()} | "
            f"Candidate: {m.get('candidate_name','?')} | "
            f"Job: {m.get('job_id','?')}]"
        )
        sections.append(f"--- Context {i+1} {tag}\n{chunk.page_content}")

    return "\n\n".join(sections)


# ─── Single-turn chat ─────────────────────────────────────────────────────────

from google import genai
from typing import Optional

# Initialize Gemini client (uses GEMINI_API_KEY env var)
client = genai.Client()

CHAT_MODEL = "gemini-3-flash-preview"  # or gemini-1.5-pro if you want higher quality

def chat(
    question: str,
    user_id: str,
    job_id: Optional[str] = None,
    k: int = 8,
) -> dict:
    """
    Single-turn RAG chat. Returns the answer and source metadata.
    """

    # 1. Retrieve relevant chunks (access-controlled)
    chunks = retrieve_for_chat(question, user_id, job_id, k=k)

    # 2. Build context
    context = _build_context_block(chunks)

    # 3. Compose prompt (Gemini doesn't use role-based messages like Claude)
    prompt = (
        f"{SYSTEM_PROMPT}\n\n"
        f"Context from candidate CVs and AI analyses:\n\n"
        f"{context}\n\n"
        f"---\n\n"
        f"HR Question: {question}"
    )

    # 4. Call Gemini
    response = client.models.generate_content(
        model=CHAT_MODEL,
        contents=prompt,
    )

    # Gemini returns text directly
    answer = response.text if hasattr(response, "text") else str(response)

    # 5. Build source references for UI attribution
    sources = []
    seen_candidates = set()

    for c in chunks:
        m = c.metadata
        name = m.get("candidate_name", "?")
        ctype = m.get("chunk_type", "?")
        key = f"{name}:{ctype}"

        if key not in seen_candidates:
            seen_candidates.add(key)
            sources.append({
                "candidate_name": name,
                "chunk_type": ctype,
                "chunk_source": m.get("chunk_source", "?"),
                "doc_id": m.get("doc_id", ""),
                "analysis_id": m.get("analysis_id", ""),
            })

    return {
        "answer": answer,
        "sources": sources,
        "chunks_used": len(chunks),
    }

# ─── Multi-turn conversation ──────────────────────────────────────────────────

class HRChatSession:
    """
    Stateful multi-turn chat session for an HR user (Gemini version).
    """

    def __init__(self, user_id: str, job_id: Optional[str] = None):
        self.user_id = user_id
        self.job_id  = job_id
        self.history: list[dict] = []   # keep same structure

    def _format_history(self) -> str:
        """
        Convert structured history into a readable conversation string.
        """
        formatted = []
        for msg in self.history:
            role = "HR" if msg["role"] == "user" else "AI"
            formatted.append(f"{role}: {msg['content']}")
        return "\n\n".join(formatted)

    def ask(self, question: str, k: int = 8) -> dict:
        """
        Ask a question with RAG + conversation memory.
        """

        # 1. Retrieve fresh context
        chunks  = retrieve_for_chat(question, self.user_id, self.job_id, k=k)
        context = _build_context_block(chunks)

        # 2. Build this turn's message
        user_message = (
            f"[Fresh context retrieved for this question]\n\n"
            f"{context}\n\n"
            f"---\n\n"
            f"{question}"
        )

        # 3. Save user message
        self.history.append({"role": "user", "content": user_message})

        # 4. Build full prompt (history + system)
        conversation = self._format_history()

        prompt = f"""
{SYSTEM_PROMPT}

You are an AI HR assistant. Use conversation history and provided context.

Conversation so far:
{conversation}

---

Respond to the latest HR question clearly and concisely.
"""

        # 5. Call Gemini
        response = client.models.generate_content(
            model=CHAT_MODEL,
            contents=prompt,
        )

        answer = response.text if hasattr(response, "text") else str(response)

        # 6. Save assistant reply
        self.history.append({"role": "assistant", "content": answer})

        # 7. Build sources
        sources = [
            {
                "candidate_name": c.metadata.get("candidate_name", "?"),
                "chunk_type":     c.metadata.get("chunk_type", "?"),
                "doc_id":         c.metadata.get("doc_id", ""),
            }
            for c in chunks
        ]

        return {
            "answer": answer,
            "sources": sources,
            "chunks_used": len(chunks),
            "turn": len(self.history) // 2,
        }

    def reset(self):
        """Clear conversation history."""
        self.history = []


# ─── Convenience wrappers for common HR queries ───────────────────────────────

def get_top_candidates(user_id: str, job_id: str, top_n: int = 5) -> dict:
    """Pre-built query: 'Who are the top candidates for this job?'"""
    return chat(
        question=f"Who are the top {top_n} candidates for this job? "
                 f"List them by rank with their match score and a one-sentence summary.",
        user_id=user_id,
        job_id=job_id,
        k=12,
    )




def get_candidate_profile(user_id: str, candidate_name: str, job_id: Optional[str] = None) -> dict:
    """Pre-built query: 'Give me a full profile of [candidate]'"""

    from retriever import retrieve_candidate

    # 1. Retrieve candidate-specific chunks
    chunks = retrieve_candidate(
        f"full profile skills experience education {candidate_name}",
        user_id,
        candidate_name,
        job_id,
        k=10
    )

    # 2. Build context
    context = _build_context_block(chunks)

    # 3. Build prompt (system + task + structure)
    prompt = f"""
{SYSTEM_PROMPT}

You are an AI HR assistant.

Using ONLY the provided candidate data, generate a structured profile.

Context:
{context}

---

Task:
Provide a complete profile summary for {candidate_name}, including:

1. Skills
2. Work Experience
3. Education
4. Key Strengths
5. Skill Gaps
6. Final Recommendation

Rules:
- Do NOT invent information
- If something is missing, say "Not available"
- Be concise but structured
"""

    # 4. Call Gemini
    response = client.models.generate_content(
        model=CHAT_MODEL,
        contents=prompt,
    )

    answer = response.text if hasattr(response, "text") else str(response)

    return {
        "answer": answer,
        "chunks_used": len(chunks),
    }


def compare_candidates(
    user_id: str,
    candidate_names: list[str],
    job_id: Optional[str] = None,
) -> dict:
    """Pre-built query: 'Compare these candidates'"""
    names_str = " vs ".join(candidate_names)
    return chat(
        question=(
            f"Compare these candidates side by side: {names_str}. "
            f"Use a structured format covering: match score, key strengths, "
            f"skill gaps, experience quality, and final recommendation. "
            f"Conclude with who you'd recommend hiring and why."
        ),
        user_id=user_id,
        job_id=job_id,
        k=12,
    )


def get_interview_questions(user_id: str, candidate_name: str, job_id: Optional[str] = None) -> dict:
    """Pre-built query: 'What should I ask [candidate] in an interview?'"""
    return chat(
        question=(
            f"What interview questions should I ask {candidate_name}? "
            f"Include both questions from the AI analysis and any additional "
            f"questions that address their skill gaps."
        ),
        user_id=user_id,
        job_id=job_id,
        k=8,
    )
