import mongoose from "mongoose";

// ─── Talent Profile Sub-Schemas (per spec) ────────────────────────────────────

const skillSchema = new mongoose.Schema(
  {
    name: { type: String, required: true, trim: true },
    level: {
      type: String,
      enum: ["Beginner", "Intermediate", "Advanced", "Expert"],
      default: "Intermediate",
    },
    yearsOfExperience: { type: Number, default: 0, min: 0 },
  },
  { _id: false }
);

const languageSchema = new mongoose.Schema(
  {
    name: { type: String, required: true, trim: true },
    proficiency: {
      type: String,
      enum: ["Basic", "Conversational", "Fluent", "Native"],
      default: "Conversational",
    },
  },
  { _id: false }
);

const experienceSchema = new mongoose.Schema(
  {
    company: { type: String, trim: true },
    role: { type: String, trim: true },
    startDate: { type: String }, // YYYY-MM
    endDate: { type: String },   // YYYY-MM | "Present"
    description: { type: String },
    technologies: [{ type: String, trim: true }],
    isCurrent: { type: Boolean, default: false },
  },
  { _id: false }
);

const educationSchema = new mongoose.Schema(
  {
    institution: { type: String, trim: true },
    degree: { type: String, trim: true },
    fieldOfStudy: { type: String, trim: true },
    startYear: { type: Number },
    endYear: { type: Number },
  },
  { _id: false }
);

const certificationSchema = new mongoose.Schema(
  {
    name: { type: String, trim: true },
    issuer: { type: String, trim: true },
    issueDate: { type: String }, // YYYY-MM
  },
  { _id: false }
);

const projectSchema = new mongoose.Schema(
  {
    name: { type: String, trim: true },
    description: { type: String },
    technologies: [{ type: String, trim: true }],
    role: { type: String, trim: true },
    link: { type: String, trim: true },
    startDate: { type: String }, // YYYY-MM
    endDate: { type: String },   // YYYY-MM
  },
  { _id: false }
);

const availabilitySchema = new mongoose.Schema(
  {
    status: {
      type: String,
      enum: ["Available", "Open to Opportunities", "Not Available"],
      default: "Available",
    },
    type: {
      type: String,
      enum: ["Full-time", "Part-time", "Contract"],
      default: "Full-time",
    },
    startDate: { type: String, default: null }, // YYYY-MM-DD (optional)
  },
  { _id: false }
);

const socialLinksSchema = new mongoose.Schema(
  {
    linkedin: { type: String, trim: true, default: null },
    github: { type: String, trim: true, default: null },
    portfolio: { type: String, trim: true, default: null },
  },
  { _id: false }
);

const talentProfileSchema = new mongoose.Schema(
  {
    // 3.1 Basic Information
    basicInfo: {
      firstName: { type: String, trim: true, default: null },
      lastName: { type: String, trim: true, default: null },
      email: { type: String, trim: true, default: null },
      headline: { type: String, trim: true, default: null },
      bio: { type: String, default: null },
      location: { type: String, trim: true, default: null },
    },
    // 3.2 Skills & Languages
    skills: [skillSchema],
    languages: [languageSchema],
    // 3.3 Work Experience
    experience: [experienceSchema],
    // 3.4 Education
    education: [educationSchema],
    // 3.5 Certifications
    certifications: [certificationSchema],
    // 3.6 Projects
    projects: [projectSchema],
    // 3.7 Availability
availability: availabilitySchema,
socialLinks: socialLinksSchema,
    // Meta
    extractedAt: { type: Date, default: null },
    extractionConfidence: { type: Number, min: 0, max: 1, default: null },
  },
  { _id: false }
);

// ─── Document Schema ──────────────────────────────────────────────────────────

const documentSchema = new mongoose.Schema(
  {
    user: {
      type: mongoose.Schema.Types.ObjectId,
      ref: "User",
      required: true,
      index: true,
    },
    job: {
      type: mongoose.Schema.Types.ObjectId,
      ref: "Job",
      default: null,
      index: true,
    },
    filename: { type: String, required: true },
    originalName: { type: String, required: true, text: true },
    mimeType: String,
    size: Number,
    uploadedAt: { type: Date, default: Date.now, index: true },
    text: { type: String, text: true },
    jobDescription: { type: String, default: null, text: true },
    analysis: { type: mongoose.Schema.Types.ObjectId, ref: "Analysis" },
    talentProfile: talentProfileSchema,           // ✅ no { type: X } wrapper
    extractionMeta: {
      parser: { type: String, default: null },
      extractedAt: { type: Date, default: null },
      textLength: { type: Number, default: 0 },
    },
    embeddingStatus: {
      type: String,
      enum: ["pending", "ready", "failed"],
      default: "pending",
      index: true,
    },
  },
  { timestamps: true }
);

documentSchema.index({ originalName: "text", text: "text" });
documentSchema.index({ user: 1, uploadedAt: -1 });
documentSchema.index({ user: 1, job: 1, createdAt: -1 });

const Document = mongoose.model("Document", documentSchema);
export default Document;
