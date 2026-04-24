import mongoose from "mongoose";

const shortlistSchema = new mongoose.Schema(
  {
    user: { type: mongoose.Schema.Types.ObjectId, ref: "User", required: true },
    job: {
      type: mongoose.Schema.Types.ObjectId,
      ref: "Job",
      default: null,
      index: true,
    },
    jobDescription: { type: String, required: true },
    topN: { type: Number, default: 10 },
    totalCandidates: { type: Number },
    evaluationSummary: { type: String },
    shortlist: [
      {
        rank: Number,
        docId: { type: mongoose.Schema.Types.ObjectId, ref: "Document" },
        analysisId: { type: mongoose.Schema.Types.ObjectId, ref: "Analysis" },
        candidateName: String,
        matchScore: Number,
        scoreBreakdown: {
          skillsMatch: Number,
          experience: Number,
          education: Number,
          roleRelevance: Number,
          communication: Number,
        },
        strengths: [String],
        gaps: [String],
        reasoning: String,
        recommendations: [String],
        finalRecommendation: String,
      },
    ],
    evaluatedAt: { type: Date, default: Date.now },
  },
  { timestamps: true }
);

shortlistSchema.index({ user: 1, createdAt: -1 });
shortlistSchema.index({ user: 1, job: 1, createdAt: -1 });

export default mongoose.model("Shortlist", shortlistSchema);