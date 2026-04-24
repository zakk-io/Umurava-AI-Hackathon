import Job from "../models/Job.js";
import Document from "../models/Document.js";
import Shortlist from "../models/Shortlist.js";
import mongoose from "mongoose";
import Analysis from "../models/Analysis.js";
import { runBulkAnalysis } from "../jobs/worker.js";

const clampTopN = (value, fallback = 10) => {
  const parsed = parseInt(value, 10);
  if (Number.isNaN(parsed)) return fallback;
  return Math.min(Math.max(parsed, 1), 20);
};

export const createJob = async (req, res, next) => {
  try {
    const {
      title,
      company,
      location,
      seniority,
      employmentType,
      description,
      requiredSkills = [],
      preferredSkills = [],
      minYearsExperience = 0,
      topNDefault = 10,
      status = "active",
    } = req.body;

    if (!title?.trim() || !description?.trim()) {
      return res.status(400).json({ error: "title and description are required" });
    }

    const job = await Job.create({
      user: req.user._id,
      title: title.trim(),
      company: company?.trim() || "",
      location: location?.trim() || "",
      seniority: seniority?.trim() || "",
      employmentType: employmentType?.trim() || "",
      description: description.trim(),
      requiredSkills: Array.isArray(requiredSkills) ? requiredSkills : [],
      preferredSkills: Array.isArray(preferredSkills) ? preferredSkills : [],
      minYearsExperience: Number(minYearsExperience) || 0,
      topNDefault: clampTopN(topNDefault),
      status: ["draft", "active", "closed"].includes(status) ? status : "active",
    });

    res.status(201).json({ job });
  } catch (err) {
    next(err);
  }
};

export const listJobs = async (req, res, next) => {
  try {
    const page = parseInt(req.query.page || "1", 10);
    const limit = Math.min(parseInt(req.query.limit || "10", 10), 50);
    const skip = (page - 1) * limit;
    const status = req.query.status;

    const query = { user: req.user._id };
    if (status) query.status = status;

    const [jobs, total] = await Promise.all([
      Job.find(query)
        .sort({ updatedAt: -1 })
        .skip(skip)
        .limit(limit)
        .populate("latestShortlist", "evaluatedAt totalCandidates topN evaluationSummary"),
      Job.countDocuments(query),
    ]);

    res.json({ jobs, total, page, pages: Math.ceil(total / limit) });
  } catch (err) {
    next(err);
  }
};

export const getJob = async (req, res, next) => {
  try {
    const job = await Job.findOne({ _id: req.params.id, user: req.user._id }).populate(
      "latestShortlist",
      "evaluatedAt totalCandidates topN evaluationSummary shortlist"
    );
    if (!job) return res.status(404).json({ error: "Job not found" });
    res.json({ job });
  } catch (err) {
    next(err);
  }
};

export const updateJob = async (req, res, next) => {
  try {
    const job = await Job.findOne({ _id: req.params.id, user: req.user._id });
    if (!job) return res.status(404).json({ error: "Job not found" });

    const updatableFields = [
      "title",
      "company",
      "location",
      "seniority",
      "employmentType",
      "description",
      "requiredSkills",
      "preferredSkills",
      "minYearsExperience",
      "topNDefault",
      "status",
    ];

    for (const key of updatableFields) {
      if (req.body[key] !== undefined) {
        if (key === "topNDefault") job[key] = clampTopN(req.body[key], job.topNDefault);
        else job[key] = req.body[key];
      }
    }

    await job.save();
    res.json({ job });
  } catch (err) {
    next(err);
  }
};

export const screenJob = async (req, res, next) => {
  try {
    const { topN } = req.body;

    const job = await Job.findOne({ _id: req.params.id, user: req.user._id });
    if (!job) return res.status(404).json({ error: "Job not found" });

    const docs = await Document.find({ user: req.user._id, job: job._id }).populate("analysis");
    if (!docs.length) {
      return res.status(400).json({ error: "No CV documents linked to this job" });
    }

    const effectiveTopN = clampTopN(topN, job.topNDefault);
    const result = await runBulkAnalysis({
      docs,
      jobDescription: job.description,
      topN: effectiveTopN,
      userId: req.user._id,
      jobId: job._id,
    });

    const saved = await Shortlist.create({
      user: req.user._id,
      job: job._id,
      jobDescription: job.description,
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

    const analysisIds = saved.shortlist
      .map((item) => item.analysisId)
      .filter(Boolean);
    const shortlistDocIds = saved.shortlist.map((item) => item.docId).filter(Boolean);

    await Job.findByIdAndUpdate(job._id, {
      $addToSet: {
        shortlists: saved._id,
        candidateDocs: { $each: shortlistDocIds },
        analyses: { $each: analysisIds },
      },
      $set: { latestShortlist: saved._id },
    });

    res.status(201).json({
      ok: true,
      jobId: job._id,
      shortlistId: saved._id,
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

export const listJobShortlists = async (req, res, next) => {
  try {
    const job = await Job.findOne({ _id: req.params.id, user: req.user._id });
    if (!job) return res.status(404).json({ error: "Job not found" });

    const shortlists = await Shortlist.find({ user: req.user._id, job: job._id })
      .sort({ createdAt: -1 })
      .populate("shortlist.docId", "originalName mimeType size")
      .populate("shortlist.analysisId", "resumeScore matchingSkills skillGaps status");

    res.json({ jobId: job._id, shortlists });
  } catch (err) {
    next(err);
  }
};




export const deleteJob = async (req, res, next) => {
  const session = await mongoose.startSession();

  try {
    session.startTransaction();

    const jobId = req.params.id;
    const userId = req.user._id;

    /* ─────────────────────────────────────────────
       1. Validate Job Ownership
    ───────────────────────────────────────────── */
    const job = await Job.findOne({ _id: jobId, user: userId }).session(session);
    if (!job) {
      await session.abortTransaction();
      return res.status(404).json({ error: "Job not found" });
    }

    /* ─────────────────────────────────────────────
       2. Fetch Related Entities (authoritative)
    ───────────────────────────────────────────── */
    const [docs, analyses, shortlists] = await Promise.all([
      Document.find({ job: jobId, user: userId }).session(session),
      Analysis.find({ job: jobId }).session(session),
      Shortlist.find({ job: jobId, user: userId }).session(session),
    ]);

    const docIds = docs.map(d => d._id);
    const analysisIds = analyses.map(a => a._id);
    const shortlistIds = shortlists.map(s => s._id);

    /* ─────────────────────────────────────────────
       3. Delete Analyses (deep cleanup)
    ───────────────────────────────────────────── */
    await Analysis.deleteMany({
      $or: [
        { job: jobId },
        { document: { $in: docIds } },
      ],
    }).session(session);

    /* ─────────────────────────────────────────────
       4. Delete Shortlists
    ───────────────────────────────────────────── */
    await Shortlist.deleteMany({
      _id: { $in: shortlistIds },
    }).session(session);

    /* ─────────────────────────────────────────────
       5. Delete Documents
    ───────────────────────────────────────────── */
    await Document.deleteMany({
      _id: { $in: docIds },
    }).session(session);

    /* ─────────────────────────────────────────────
       6. Delete Job
    ───────────────────────────────────────────── */
    await Job.deleteOne({ _id: jobId }).session(session);

    /* ─────────────────────────────────────────────
       7. Commit
    ───────────────────────────────────────────── */
    await session.commitTransaction();
    session.endSession();

    return res.json({
      ok: true,
      deleted: {
        job: jobId,
        documents: docIds.length,
        analyses: analysisIds.length,
        shortlists: shortlistIds.length,
      },
    });

  } catch (err) {
    await session.abortTransaction();
    session.endSession();
    next(err);
  }
};


export default {
  createJob,
  listJobs,
  getJob,
  updateJob,
  screenJob,
  listJobShortlists,
  deleteJob
};
