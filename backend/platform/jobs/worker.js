import Document from "../models/Document.js";
import Analysis from "../models/Analysis.js";
import { analyzeWithGemini } from "../utils/aiProvider.js";
import { getIO } from "../utils/socket.js";

// ─── Queue (single-doc) ──────────────────────────────────────────────────────
const queue = [];
let running = false;
let initialized = false;

export const enqueue = (docId) => {
  if (!queue.includes(String(docId))) queue.push(String(docId));
  processQueue();
};

// ─── Prompts ─────────────────────────────────────────────────────────────────
const TALENT_PROFILE_SCHEMA = `
"talentProfile": {
  "basicInfo": {
    "firstName": "string (required)",
    "lastName": "string (required)",
    "email": "string or null",
    "headline": "short professional summary e.g. 'Backend Engineer – Node.js & AI'",
    "bio": "detailed professional biography or null",
    "location": "City, Country or null"
  },
  "skills": [
    { "name": "skill name", "level": "Beginner|Intermediate|Advanced|Expert", "yearsOfExperience": 0 }
  ],
  "languages": [
    { "name": "language name", "proficiency": "Basic|Conversational|Fluent|Native" }
  ],
  "experience": [
    {
      "company": "Company Name",
      "role": "Job Title",
      "startDate": "YYYY-MM",
      "endDate": "YYYY-MM or Present",
      "description": "key responsibilities and achievements",
      "technologies": ["tech1", "tech2"],
      "isCurrent": true
    }
  ],
  "education": [
    {
      "institution": "University Name",
      "degree": "Bachelor's|Master's|PhD|etc",
      "fieldOfStudy": "Computer Science",
      "startYear": 2020,
      "endYear": 2024
    }
  ],
  "certifications": [
    { "name": "AWS Certified Developer", "issuer": "Amazon", "issueDate": "YYYY-MM" }
  ],
  "projects": [
    {
      "name": "Project Name",
      "description": "brief description",
      "technologies": ["Next.js", "Node.js"],
      "role": "Backend Engineer",
      "link": "https://... or null",
      "startDate": "YYYY-MM",
      "endDate": "YYYY-MM or null"
    }
  ],
  "availability": {
    "status": "Available|Open to Opportunities|Not Available",
    "type": "Full-time|Part-time|Contract",
    "startDate": "YYYY-MM-DD or null"
  },
  "socialLinks": {
    "linkedin": "https://linkedin.com/... or null",
    "github": "https://github.com/... or null",
    "portfolio": "https://... or null"
  }
}`;

const buildSinglePrompt = (text, jobDescription = null) => {
  if (jobDescription) {
    return `
You are a resume analysis engine. Analyze the resume against the job description AND extract a structured talent profile.
Return ONLY a valid JSON object — no markdown, no preamble:

{
  "summary": "100-200 words summarizing fit",
  "keyPoints": ["5-7 key strengths"],
  "sentiment": { "label": "positive|negative|neutral", "score": 0.0-1.0 },
  "keywords": ["top 10 keywords from resume"],
  "questions": ["question1", "question2", "question3"],
  "resumeScore": 0-100,
  "matchingSkills": ["skills matching the JD"],
  "skillGaps": ["required skills missing from the JD"],
  "recommendations": ["3-5 actionable recommendations"],
  ${TALENT_PROFILE_SCHEMA}
}

SCORING WEIGHTS (resumeScore out of 100):
  - Relevant Skills Match         : 35 pts (use skills[].name, skills[].level, skills[].yearsOfExperience)
  - Years & Quality of Experience : 25 pts (use experience[] array, isCurrent, technologies)
  - Education & Certifications    : 15 pts (use education[], certifications[])
  - Role Relevance & Seniority    : 15 pts (use experience[].role, headline)
  - Communication & Presentation  : 10 pts (clarity, bio, project descriptions)

Job Description:
${jobDescription}

Resume:
${text}`;
  }

  return `
You are a resume/document analysis engine. Analyze the document AND extract a structured talent profile where applicable.
Return ONLY a valid JSON object — no markdown, no preamble:

{
  "summary": "100-200 words",
  "keyPoints": ["5-7 items"],
  "sentiment": { "label": "positive|negative|neutral", "score": 0.0-1.0 },
  "keywords": ["top 10 keywords"],
  "questions": ["question1", "question2", "question3"],
  ${TALENT_PROFILE_SCHEMA}
}

Document:
${text}`;
};

const buildBulkPrompt = (candidates, jobDescription, topN) => {
  const blocks = candidates
    .map(
      (c) => `--- CANDIDATE ${c.index} ---
docId: ${c.docId}
filename: ${c.name}
resume:
${c.text}`
    )
    .join("\n\n");

  return `
You are an expert AI recruiter and talent screening engine for Umurava, a talent platform.

Evaluate ALL ${candidates.length} candidates against the job description.
Return a ranked shortlist of the TOP ${topN} best-fit candidates.

WEIGHTED SCORING (total = 100) — use these structured fields from the resume for objective scoring:
  - Relevant Skills Match         : 35 pts
      → Look for: skill names, proficiency levels (Beginner/Intermediate/Advanced/Expert), years of experience per skill
  - Years & Quality of Experience : 25 pts
      → Look for: number of roles, company quality, role descriptions, technologies used, isCurrent roles
  - Education & Certifications    : 15 pts
      → Look for: degree level, field of study, institution, professional certifications with issuers
  - Role Relevance & Seniority    : 15 pts
      → Look for: job titles/roles, seniority signals in headline and experience descriptions
  - Communication & Presentation  : 10 pts
      → Look for: clarity of bio, quality of project descriptions, portfolio/github links, overall structure

For each candidate, also extract their structured Talent Profile before scoring.

Return ONLY a valid JSON object — no markdown, no preamble:

{
  "shortlist": [
    {
      "rank": 1,
      "docId": "<exact docId from candidate block>",
      "candidateName": "<full name from resume or filename>",
      "matchScore": 0-100,
      "scoreBreakdown": {
        "skillsMatch": 0-35,
        "experience": 0-25,
        "education": 0-15,
        "roleRelevance": 0-15,
        "communication": 0-10
      },
      "strengths": ["strength1", "strength2", "strength3"],
      "gaps": ["gap1", "gap2"],
      "reasoning": "2-3 sentence explanation of fit and shortlisting rationale",
      "recommendations": ["recommendation to improve fit"],
      "finalRecommendation": "Strongly Recommend | Recommend | Conditionally Recommend",
      "talentProfile": {
        "basicInfo": {
          "firstName": "string",
          "lastName": "string",
          "email": "string or null",
          "headline": "short professional summary",
          "bio": "string or null",
          "location": "City, Country or null"
        },
        "skills": [
          { "name": "skill name", "level": "Beginner|Intermediate|Advanced|Expert", "yearsOfExperience": 0 }
        ],
        "languages": [
          { "name": "language name", "proficiency": "Basic|Conversational|Fluent|Native" }
        ],
        "experience": [
          {
            "company": "string",
            "role": "string",
            "startDate": "YYYY-MM",
            "endDate": "YYYY-MM or Present",
            "description": "string",
            "technologies": ["tech1"],
            "isCurrent": false
          }
        ],
        "education": [
          {
            "institution": "string",
            "degree": "string",
            "fieldOfStudy": "string",
            "startYear": 2020,
            "endYear": 2024
          }
        ],
        "certifications": [
          { "name": "string", "issuer": "string", "issueDate": "YYYY-MM" }
        ],
        "projects": [
          {
            "name": "string",
            "description": "string",
            "technologies": ["tech1"],
            "role": "string",
            "link": "string or null",
            "startDate": "YYYY-MM",
            "endDate": "YYYY-MM or null"
          }
        ],
        "availability": {
          "status": "Available|Open to Opportunities|Not Available",
          "type": "Full-time|Part-time|Contract",
          "startDate": "YYYY-MM-DD or null"
        },
        "socialLinks": {
          "linkedin": "string or null",
          "github": "string or null",
          "portfolio": "string or null"
        }
      }
    }
  ],
  "evaluationSummary": "2-3 sentence overview of the candidate pool"
}

RULES:
- Rank highest to lowest matchScore
- Include ONLY the top ${topN} candidates
- docId must be copied EXACTLY from the candidate block header
- Extract candidate real name from resume text when possible
- Be objective, consistent, and explainable
- Extract talentProfile for every shortlisted candidate using the structured schema

JOB DESCRIPTION:
${jobDescription}

CANDIDATES:
${blocks}`;
};

// ─── JSON extractor ───────────────────────────────────────────────────────────
const extractJson = (text) => {
  if (!text) return null;
  const fenced = text.replace(/^```json\n?|```$/gim, "").trim();
  const firstBrace = fenced.indexOf("{");
  if (firstBrace === -1) return null;
  const candidate = fenced.slice(firstBrace);

  let depth = 0, endIdx = -1;
  for (let i = 0; i < candidate.length; i++) {
    if (candidate[i] === "{") depth++;
    else if (candidate[i] === "}") depth--;
    if (depth === 0) { endIdx = i; break; }
  }

  if (endIdx === -1) return null;
  try {
    return JSON.parse(candidate.slice(0, endIdx + 1));
  } catch {
    return null;
  }
};

// ─── Single-doc queue processor ───────────────────────────────────────────────
const processQueue = async () => {
  if (running) return;
  running = true;

  while (queue.length) {
    const id = queue.shift();
    try {
      const doc = await Document.findById(id).populate("analysis");
      if (!doc) continue;

      // Upsert analysis record
      let analysisDoc;
      if (doc.analysis) {
        analysisDoc = await Analysis.findByIdAndUpdate(
          doc.analysis._id,
          { $set: { status: "processing" } },
          { new: true }
        );
      } else {
        analysisDoc = await Analysis.create({
          document: doc._id,
          job: doc.job || null,
          status: "processing",
        });
        doc.analysis = analysisDoc._id;
        await doc.save();
      }

      // Notify UI: started
      try {
        const io = getIO();
        if (io && doc.user) io.to(String(doc.user)).emit("analysis:started", { docId: doc._id });
      } catch {}

      // Call Gemini
      const apiKey = process.env.GEMINI_API_KEY;
      let raw = null;
      try {
        raw = await analyzeWithGemini(
          apiKey,
          buildSinglePrompt(doc.text || doc.originalName, doc.jobDescription)
        );
      } catch (err) {
        console.error("[Worker] Gemini error:", err.message);
        await Analysis.findByIdAndUpdate(analysisDoc._id, { $set: { status: "failed" } });
        continue;
      }

      const parsed = extractJson(raw);

      const result = {
        summary: parsed?.summary || (doc.text || "").slice(0, 300),
        keyPoints: parsed?.keyPoints || [],
        sentiment: parsed?.sentiment || { label: "neutral", score: 0.5 },
        keywords: parsed?.keywords || [],
        questions: parsed?.questions || [],
        resumeScore: parsed?.resumeScore ?? null,
        matchingSkills: parsed?.matchingSkills || [],
        skillGaps: parsed?.skillGaps || [],
        recommendations: parsed?.recommendations || [],
        talentProfile: parsed?.talentProfile || null,
        rawResponse: raw,
        processedAt: new Date(),
        status: "done",
      };

      analysisDoc = await Analysis.findByIdAndUpdate(
        analysisDoc._id,
        { $set: result },
        { new: true }
      );

      // Persist structured talent profile back to the Document record
      if (parsed?.talentProfile) {
        await Document.findByIdAndUpdate(doc._id, {
          $set: {
            talentProfile: {
              ...parsed.talentProfile,
              extractedAt: new Date(),
              extractionConfidence: 1,
            },
          },
        });

        fetch("http://localhost:8001/index/document", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ doc_id: String(doc._id) }),
        }).catch((err) =>
          console.error("[RAG] Re-index after single analysis failed:", doc._id, err.message)
        );
        
      }

      // Notify UI: done
      try {
        const io = getIO();
        if (io && doc.user)
          io.to(String(doc.user)).emit("analysis:done", { docId: doc._id, analysis: analysisDoc });
      } catch {}
    } catch (err) {
      console.error("[Worker] Queue error:", err);
    }
  }

  running = false;
};

// ─── Bulk analysis (single Gemini call for all candidates) ────────────────────
export const runBulkAnalysis = async ({ docs, jobDescription, topN = 10, userId, jobId = null }) => {
  const clampedTopN = Math.min(Math.max(parseInt(topN, 10) || 10, 1), 20);

  const candidates = docs
    .filter((d) => d.text?.trim())
    .map((d, idx) => ({
      index: idx + 1,
      docId: String(d._id),
      name: d.originalName,
      text: d.text.slice(0, 6000), // cap per-candidate to keep prompt manageable
    }));

  if (!candidates.length) {
    throw new Error("None of the provided documents have extractable text");
  }

  // Notify UI: bulk started
  try {
    const io = getIO();
    if (io && userId)
      io.to(String(userId)).emit("bulk:started", {
        total: candidates.length,
        topN: clampedTopN,
      });
  } catch {}

  // Single Gemini call for all candidates
  const apiKey = process.env.GEMINI_API_KEY;
  const raw = await analyzeWithGemini(apiKey, buildBulkPrompt(candidates, jobDescription, clampedTopN));

  const parsed = extractJson(raw);
  if (!parsed?.shortlist) throw new Error("Gemini returned unparseable bulk response");

  // Persist an Analysis record for every shortlisted candidate
  const shortlist = await Promise.allSettled(
    parsed.shortlist.map(async (entry) => {
      const doc = docs.find((d) => String(d._id) === entry.docId);
      if (!doc) return entry;

      const analysisData = {
        document: doc._id,
        job: jobId || doc.job || null,
        status: "done",
        summary: entry.reasoning || "",
        resumeScore: entry.matchScore ?? null,
        matchingSkills: entry.strengths || [],
        skillGaps: entry.gaps || [],
        recommendations: entry.recommendations || [],
        keyPoints: entry.strengths || [],
        sentiment: {
          label: "positive",
          score: parseFloat(((entry.matchScore ?? 50) / 100).toFixed(2)),
        },
        keywords: [],
        questions: [],
        talentProfile: entry.talentProfile || null,
        rawResponse: raw,
        processedAt: new Date(),
      };

      let analysisDoc;
      if (doc.analysis) {
        analysisDoc = await Analysis.findByIdAndUpdate(
          doc.analysis._id ?? doc.analysis,
          { $set: analysisData },
          { new: true }
        );
      } else {
        analysisDoc = await Analysis.create(analysisData);
        doc.analysis = analysisDoc._id;
        await doc.save();
      }

      // Persist structured talent profile back to the Document record
      if (entry.talentProfile) {
        await Document.findByIdAndUpdate(doc._id, {
          $set: {
            talentProfile: {
              ...entry.talentProfile,
              extractedAt: new Date(),
              extractionConfidence: 1,
            },
          },
        });
      }

      fetch("http://localhost:8001/index/document", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ doc_id: String(doc._id) }),
        }).catch((err) =>
          console.error("[RAG] Re-index after bulk analysis failed:", doc._id, err.message)
        );
      

      return {
        ...entry,
        analysisId: analysisDoc._id,
        originalName: doc.originalName,
      };
    })
  );

  const finalShortlist = shortlist.map((r) =>
    r.status === "fulfilled" ? r.value : { error: r.reason?.message }
  );

  // Notify UI: bulk done
  try {
    const io = getIO();
    if (io && userId)
      io.to(String(userId)).emit("bulk:done", {
        shortlist: finalShortlist,
        evaluationSummary: parsed.evaluationSummary,
      });
  } catch {}

  return {
    shortlist: finalShortlist,
    evaluationSummary: parsed.evaluationSummary || "",
    totalCandidates: candidates.length,
    topN: clampedTopN,
  };
};

// ─── Resume pending single-doc jobs on startup ────────────────────────────────
export const resumePendingJobs = async () => {
  if (initialized) return;
  initialized = true;
  const pending = await Analysis.find({ status: "processing" });
  for (const a of pending) enqueue(a.document.toString());
};

export default { enqueue, runBulkAnalysis, resumePendingJobs };