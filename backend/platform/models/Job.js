import mongoose from "mongoose";

const jobSchema = new mongoose.Schema(
  {
    user: {
      type: mongoose.Schema.Types.ObjectId,
      ref: "User",
      required: true,
      index: true,
    },
    title: { type: String, required: true, trim: true },
    company: { type: String, default: "", trim: true },
    location: { type: String, default: "", trim: true },
    seniority: { type: String, default: "", trim: true },
    employmentType: { type: String, default: "", trim: true },
    description: { type: String, required: true, trim: true },
    requiredSkills: [{ type: String, trim: true }],
    preferredSkills: [{ type: String, trim: true }],
    minYearsExperience: { type: Number, default: 0, min: 0 },
    topNDefault: { type: Number, default: 10, min: 1, max: 20 },
    status: {
      type: String,
      enum: ["draft", "active", "closed"],
      default: "active",
      index: true,
    },
    candidateDocs: [{ type: mongoose.Schema.Types.ObjectId, ref: "Document" }],
    analyses: [{ type: mongoose.Schema.Types.ObjectId, ref: "Analysis" }],
    shortlists: [{ type: mongoose.Schema.Types.ObjectId, ref: "Shortlist" }],
    latestShortlist: { type: mongoose.Schema.Types.ObjectId, ref: "Shortlist", default: null },
  },
  { timestamps: true }
);

jobSchema.index({ user: 1, updatedAt: -1 });
jobSchema.index({ user: 1, title: 1 });

const Job = mongoose.model("Job", jobSchema);
export default Job;
