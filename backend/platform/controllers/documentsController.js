import fs from "fs/promises";
import path from "path";
import { createRequire } from "module";
const require = createRequire(import.meta.url);
const pdfParse = require("pdf-parse");
import Document from "../models/Document.js";
import Analysis from "../models/Analysis.js";
import Shortlist from "../models/Shortlist.js";
import Job from "../models/Job.js";
import { enqueue, runBulkAnalysis } from "../jobs/worker.js";

const uploadsDir = path.resolve("./uploads");

const assertOwnedJob = async (jobId, userId) => {
  if (!jobId) return null;
  const job = await Job.findOne({ _id: jobId, user: userId });
  if (!job) return null;
  return job;
};

// ─── Helpers ──────────────────────────────────────────────────────────────────
const extractText = async (filePath, mimeType) => {
  const data = await fs.readFile(filePath);
  if (mimeType === "application/pdf") {
    const result = await pdfParse(data);
    return result.text;
  }
  return data.toString("utf8");
};

const safeUnlink = async (filename) => {
  try {
    const resolved = path.resolve(path.join(uploadsDir, filename));
    if (resolved.startsWith(uploadsDir)) await fs.unlink(resolved);
  } catch {}
};

// ─── Single Upload ────────────────────────────────────────────────────────────
export const uploadDoc = async (req, res, next) => {
  try {
    if (!req.file) return res.status(400).json({ error: "File required" });

    const { filename, originalname, mimetype, size, path: filePath } = req.file;
    const { jobDescription, jobId } = req.body;
    const job = await assertOwnedJob(jobId, req.user._id);
    if (jobId && !job) return res.status(404).json({ error: "Job not found" });
    const text = await extractText(filePath, mimetype);

    const doc = await Document.create({
      user: req.user._id,
      job: job?._id || null,
      filename,
      originalName: originalname,
      mimeType: mimetype,
      size,
      text,
      jobDescription: jobDescription || null,
      extractionMeta: {
        parser: mimetype === "application/pdf" ? "pdf-parse" : "utf8-reader",
        extractedAt: new Date(),
        textLength: text.length,
      },
    });

    if (job) {
      await Job.findByIdAndUpdate(job._id, { $addToSet: { candidateDocs: doc._id } });
    }

    res.status(201).json({ doc });
    fetch("http://localhost:8001/index/document", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ doc_id: String(doc._id) }),
    }).catch(err => console.error("[RAG] Index failed:", err.message));


  } catch (err) {
    next(err);
  }
};

// ─── Bulk Upload ──────────────────────────────────────────────────────────────
export const bulkUploadDocs = async (req, res, next) => {
  try {
    if (!req.files?.length) {
      return res.status(400).json({ error: "At least one file is required" });
    }

    const { jobDescription, jobId } = req.body;
    const job = await assertOwnedJob(jobId, req.user._id);
    if (jobId && !job) return res.status(404).json({ error: "Job not found" });

    const settled = await Promise.allSettled(
      req.files.map(async (file) => {
        const text = await extractText(file.path, file.mimetype);
        return Document.create({
          user: req.user._id,
          job: job?._id || null,
          filename: file.filename,
          originalName: file.originalname,
          mimeType: file.mimetype,
          size: file.size,
          text,
          jobDescription: jobDescription || null,
          extractionMeta: {
            parser: file.mimetype === "application/pdf" ? "pdf-parse" : "utf8-reader",
            extractedAt: new Date(),
            textLength: text.length,
          },
        });
      })
    );

    const uploaded = [];
    const failed = [];

    settled.forEach((result, i) => {
      if (result.status === "fulfilled") {
        uploaded.push(result.value);
      } else {
        failed.push({
          file: req.files[i].originalname,
          reason: result.reason?.message || "Unknown error",
        });
      }
    });

    if (job && uploaded.length) {
      await Job.findByIdAndUpdate(job._id, {
        $addToSet: { candidateDocs: { $each: uploaded.map((doc) => doc._id) } },
      });
    }
    // ── Trigger RAG indexing for all successfully uploaded docs ───────────────
    uploaded.forEach((doc) => {
      fetch("http://localhost:8001/index/document", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ doc_id: String(doc._id) }),
      }).catch((err) => console.error("[RAG] Index failed:", doc.originalName, err.message));
    });

    res.status(207).json({
      uploaded,
      failed,
      total: req.files.length,
      successCount: uploaded.length,
      failCount: failed.length,
    });
  } catch (err) {
    next(err);
  }
};

// ─── List Documents ───────────────────────────────────────────────────────────
export const listDocs = async (req, res, next) => {
  try {
    const page = parseInt(req.query.page || "1", 10);
    const limit = parseInt(req.query.limit || "10", 10);
    const skip = (page - 1) * limit;

    const query = { user: req.user._id };
    if (req.query.jobId) query.job = req.query.jobId;
    if (req.query.q) query.$text = { $search: req.query.q };

    const [docs, total] = await Promise.all([
      Document.find(query)
        .sort({ updatedAt: -1 })
        .skip(skip)
        .limit(limit)
        .select("originalName mimeType size createdAt updatedAt jobDescription analysis _id job")
        .populate({
          path: "analysis",
          select:
            "status summary keyPoints sentiment keywords questions resumeScore matchingSkills skillGaps recommendations processedAt",
        })
        .populate("job", "title status"),
      Document.countDocuments(query),
    ]);

    res.json({ docs, total, page, pages: Math.ceil(total / limit) });
  } catch (err) {
    next(err);
  }
};

// ─── Get Single Document ──────────────────────────────────────────────────────
export const getDoc = async (req, res, next) => {
  try {
    const doc = await Document.findById(req.params.id)
      .populate("job", "title description status")
      .populate("analysis");
    if (!doc) return res.status(404).json({ error: "Document not found" });
    if (!doc.user.equals(req.user._id)) return res.status(403).json({ error: "Forbidden" });
    res.json({ doc });
  } catch (err) {
    next(err);
  }
};

// ─── Delete Document ──────────────────────────────────────────────────────────
export const deleteDoc = async (req, res, next) => {
  try {
    const doc = await Document.findById(req.params.id);
    if (!doc) return res.status(404).json({ error: "Document not found" });
    if (!doc.user.equals(req.user._id)) return res.status(403).json({ error: "Forbidden" });

    await safeUnlink(doc.filename);
    if (doc.analysis) await Analysis.findByIdAndDelete(doc.analysis);
    await doc.deleteOne();

    res.json({ ok: true });
  } catch (err) {
    next(err);
  }
};

// ─── Get Shortlist ────────────────────────────────────────────────────────────
export const getShortlist = async (req, res, next) => {
  try {
    const shortlist = await Shortlist.findOne({
      _id: req.params.id,
      user: req.user._id,
    }).populate("shortlist.docId", "originalName mimeType size");

    if (!shortlist) return res.status(404).json({ error: "Shortlist not found" });

    res.json({ shortlist });
  } catch (err) {
    next(err);
  }
};

// ─── Download Original ────────────────────────────────────────────────────────
export const downloadOriginal = async (req, res, next) => {
  try {
    const doc = await Document.findById(req.params.id);
    if (!doc) return res.status(404).json({ error: "Document not found" });
    if (!doc.user.equals(req.user._id)) return res.status(403).json({ error: "Forbidden" });

    const resolved = path.resolve(path.join(uploadsDir, doc.filename));
    if (!resolved.startsWith(uploadsDir))
      return res.status(400).json({ error: "Invalid file path" });

    res.download(resolved, doc.originalName);
  } catch (err) {
    next(err);
  }
};


// ─── Trigger single-document AI analysis ──────────────────────────────────────
export const triggerDocAnalysis = async (req, res, next) => {
  try {
    const doc = await Document.findById(req.params.id).populate("analysis");
    if (!doc) return res.status(404).json({ error: "Document not found" });
    if (!doc.user.equals(req.user._id)) return res.status(403).json({ error: "Forbidden" });

    let analysis = doc.analysis;
    if (!analysis) {
      analysis = await Analysis.create({
        document: doc._id,
        job: doc.job || null,
        status: "pending",
      });
      doc.analysis = analysis._id;
      await doc.save();
    } else {
      analysis.status = "pending";
      analysis.job = doc.job || null;
      analysis.processedAt = null;
      await analysis.save();
    }

    enqueue(doc._id);

    res.status(202).json({
      ok: true,
      docId: doc._id,
      analysisId: analysis._id,
      status: analysis.status,
      message: "Analysis job queued",
    });
  } catch (err) {
    next(err);
  }
};

// ─── Bulk Analyze ─────────────────────────────────────────────────────────────
// Body: { jobId: "...", topN: 10|20 }
export const bulkAnalyzeDocs = async (req, res, next) => {
  try {
    const { topN = 10, jobId } = req.body;
    if (!jobId?.trim()) {
      return res.status(400).json({ error: "jobId is required" });
    }

    const linkedJob = await assertOwnedJob(jobId, req.user._id);
    if (!linkedJob) return res.status(404).json({ error: "Job not found" });

    const docs = await Document.find({
      user: req.user._id,
      job: linkedJob._id,
    }).populate("analysis");

    if (!docs.length)
      return res.status(404).json({ error: "No CVs found for this job" });

    const docIds = docs.map((doc) => String(doc._id));

    // ── Dedup check: same user + same JD + same doc set ──────────────────────
    const sortedIds = [...docIds].sort().join(",");
    const existing = await Shortlist.findOne({
      user: req.user._id,
      job: linkedJob._id,
      jobDescription: linkedJob.description.trim(),
    }).sort({ createdAt: -1 });

    if (existing) {
      const existingIds = existing.shortlist
        .map((s) => String(s.docId))
        .sort()
        .join(",");
      if (existingIds === sortedIds) {
        return res.json({
          ok: true,
          cached: true,
          shortlistId: existing._id,
          jobDescription: existing.jobDescription,
          evaluatedAt: existing.evaluatedAt,
          totalCandidates: existing.totalCandidates,
          topN: existing.topN,
          shortlist: existing.shortlist,
          evaluationSummary: existing.evaluationSummary,
        });
      }
    }

    // ── Run AI analysis ───────────────────────────────────────────────────────
    const result = await runBulkAnalysis({
      docs,
      jobDescription: linkedJob.description,
      topN,
      userId: req.user._id,
      jobId: linkedJob._id,
    });

    // ── Persist shortlist ─────────────────────────────────────────────────────
    const saved = await Shortlist.create({
      user: req.user._id,
      job: linkedJob._id,
      jobDescription: linkedJob.description.trim(),
      topN: result.topN,
      totalCandidates: result.totalCandidates,
      evaluationSummary: result.evaluationSummary,
      evaluatedAt: new Date(),
      shortlist: result.shortlist.map((entry) => ({
        rank: entry.rank,
        docId: entry.docId,
        analysisId: entry.analysisId,
        candidateName: entry.candidateName,
        matchScore: entry.matchScore,
        scoreBreakdown: entry.scoreBreakdown,
        strengths: entry.strengths,
        gaps: entry.gaps,
        reasoning: entry.reasoning,
        recommendations: entry.recommendations,
        finalRecommendation: entry.finalRecommendation,
      })),
    });

    const analysisIds = saved.shortlist.map((entry) => entry.analysisId).filter(Boolean);
    await Job.findByIdAndUpdate(linkedJob._id, {
      $addToSet: {
        shortlists: saved._id,
        analyses: { $each: analysisIds },
        candidateDocs: { $each: docIds },
      },
      $set: { latestShortlist: saved._id },
    });
    
    // ── Trigger RAG indexing for the new shortlist (non-blocking) ─────────────
    fetch("http://localhost:8001/index/shortlist", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ shortlist_id: String(saved._id) }),
    }).catch((err) => console.error("[RAG] Shortlist index failed:", err.message));

    res.status(201).json({
      ok: true,
      cached: false,
      shortlistId: saved._id,
      jobDescription: saved.jobDescription,
      evaluatedAt: saved.evaluatedAt,
      totalCandidates: saved.totalCandidates,
      topN: saved.topN,
      shortlist: saved.shortlist,
      evaluationSummary: saved.evaluationSummary,
    });
  } catch (err) {
    next(err);
  }
};


export default {
  uploadDoc,
  bulkUploadDocs,
  listDocs,
  getDoc,
  deleteDoc,
  getShortlist,
  downloadOriginal,
  triggerDocAnalysis,
  bulkAnalyzeDocs,
};