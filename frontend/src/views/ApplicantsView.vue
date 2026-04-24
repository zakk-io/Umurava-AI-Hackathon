<script setup>
import { onMounted, ref, shallowRef, computed } from "vue";
import { docsApi, jobsApi } from "../services/api";

// ── State ────────────────────────────────────────────────────────────────────
const docs        = ref([]);
const jobs        = ref([]);
const selectedJobId = ref("");
const files       = shallowRef([]);  // shallowRef keeps File objects unwrapped — ref() proxies them and FormData can't read proxied Files
const busy        = ref(false);
const analyzing   = ref(new Set());
const removing    = ref(new Set());
const dragOver    = ref(false);
const visibleCount = ref(4);
const expandedDoc = ref(null);

// ── Computed ─────────────────────────────────────────────────────────────────
const selectedJob = computed(() =>
  jobs.value.find((j) => j._id === selectedJobId.value) || null
);

const pendingDocs = computed(() =>
  docs.value.filter((d) => !d.analysis || d.analysis.status === "pending")
);

const analyzedDocs = computed(() =>
  docs.value.filter((d) => d.analysis && d.analysis.status !== "pending")
);

const visibleDocs = computed(() => docs.value.slice(0, visibleCount.value));
const hasMore     = computed(() => visibleCount.value < docs.value.length);

// ── Helpers ───────────────────────────────────────────────────────────────────
function relativeTime(date) {
  const diff = Math.floor((Date.now() - new Date(date)) / 1000);
  if (diff < 60) return `${diff}s ago`;
  if (diff < 3600) return `${Math.floor(diff / 60)}m ago`;
  if (diff < 86400) return `${Math.floor(diff / 3600)}h ago`;
  return new Date(date).toLocaleDateString("en-US", { month: "short", day: "numeric" });
}

function fmtSize(bytes) {
  if (!bytes) return "";
  if (bytes < 1024) return bytes + " B";
  if (bytes < 1048576) return (bytes / 1024).toFixed(1) + " KB";
  return (bytes / 1048576).toFixed(1) + " MB";
}

function statusMeta(doc) {
  const s = doc.analysis?.status;
  if (!s || s === "pending")   return { label: "Pending",    cls: "st-pending" };
  if (s === "processing")      return { label: "Processing", cls: "st-processing" };
  if (s === "done")            return { label: "Analyzed",   cls: "st-done" };
  if (s === "failed")          return { label: "Failed",     cls: "st-failed" };
  return { label: s, cls: "st-pending" };
}

function scoreColor(v) {
  if (!v && v !== 0) return "#c5c5d3";
  if (v >= 80) return "#10b981";
  if (v >= 60) return "#f59e0b";
  return "#ef4444";
}

function initials(name) {
  return name.replace(/\.[^.]+$/, "").split(/[_\-\s]/).map(w => w[0]).filter(Boolean).slice(0, 2).join("").toUpperCase();
}

// ── Data loading ──────────────────────────────────────────────────────────────
async function loadData() {
  const [jobsRes, docsRes] = await Promise.all([
    jobsApi.list({ status: "active", page: 1, limit: 50 }),
    docsApi.list({ jobId: selectedJobId.value, page: 1, limit: 100 }),
  ]);
  jobs.value = jobsRes.data.jobs || [];
  docs.value = docsRes.data.docs || [];
}

// ── Upload ────────────────────────────────────────────────────────────────────
function onFileChange(e) {
  addFiles([...e.target.files]);
  e.target.value = "";
}

function onDrop(e) {
  dragOver.value = false;
  addFiles([...e.dataTransfer.files].filter(f => f.type === "application/pdf"));
}

function addFiles(newFiles) {
  const existing = new Set(files.value.map(f => f.name));
  files.value = [...files.value, ...newFiles.filter(f => !existing.has(f.name))];
}

function removeFile(idx) {
  const arr = [...files.value];
  arr.splice(idx, 1);
  files.value = arr; // reassign to trigger shallowRef reactivity
}

async function uploadBulk() {
  if (!files.value.length) return;
  const formData = new FormData();
  files.value.forEach((f) => formData.append("files", f));
  if (selectedJobId.value) formData.append("jobId", selectedJobId.value);
  busy.value = true;
  try {
    await docsApi.bulkUpload(formData);
    files.value = [];
    await loadData();
  } finally {
    busy.value = false;
  }
}

// ── Actions ───────────────────────────────────────────────────────────────────
async function analyze(docId) {
  analyzing.value = new Set([...analyzing.value, docId]);
  try {
    await docsApi.analyzeOne(docId);
    await loadData();
  } finally {
    const s = new Set(analyzing.value);
    s.delete(docId);
    analyzing.value = s;
  }
}

async function analyzeAll() {
  const pending = docs.value.filter(d => !d.analysis || d.analysis.status === "pending");
  await Promise.all(pending.map(d => analyze(d._id)));
}

async function remove(docId) {
  removing.value = new Set([...removing.value, docId]);
  try {
    await docsApi.remove(docId);
    docs.value = docs.value.filter(d => d._id !== docId);
  } finally {
    const s = new Set(removing.value);
    s.delete(docId);
    removing.value = s;
  }
}

async function clearAll() {
  if (!confirm("Delete all applicant documents for this filter?")) return;
  await Promise.all(docs.value.map(d => docsApi.remove(d._id)));
  docs.value = [];
}

onMounted(loadData);
</script>

<template>
  <div class="ap-root">

    <!-- ── Page header ───────────────────────────────────────────────── -->
    <div class="ap-page-header">
      <div>
        <p class="ap-eyebrow">Talent Pipeline</p>
        <h1 class="ap-hero-title">Applicant Screening</h1>
        <p class="ap-hero-sub">
          Curate your candidate pool with AI-powered resume analysis.
          Upload PDF files to begin the automated screening process.
        </p>
      </div>
      <div class="ap-header-right">
        <div class="ap-credits-badge">
          <svg width="12" height="12" viewBox="0 0 24 24" fill="#10b981">
            <path d="M13 2L3 14h9l-1 8 10-12h-9l1-8z"/>
          </svg>
          AI CREDITS: 1,240
        </div>
        <div class="ap-select-wrap">
          <svg class="ap-select-icon" width="14" height="14" fill="none" viewBox="0 0 24 24" stroke="currentColor" stroke-width="2">
            <rect x="2" y="7" width="20" height="14" rx="2"/><path d="M16 3H8a2 2 0 00-2 2v2h12V5a2 2 0 00-2-2z"/>
          </svg>
          <select v-model="selectedJobId" class="ap-select" @change="loadData">
            <option value="">All jobs</option>
            <option v-for="job in jobs" :key="job._id" :value="job._id">{{ job.title }}</option>
          </select>
        </div>
      </div>
    </div>

    <!-- ── Two-column workspace ──────────────────────────────────────── -->
    <div class="ap-workspace">

      <!-- LEFT: Upload zone ───────────────────────────────────────────── -->
      <div class="ap-upload-col">
        <div
          class="ap-dropzone"
          :class="{ 'ap-dropzone-active': dragOver }"
          @dragover.prevent="dragOver = true"
          @dragleave="dragOver = false"
          @drop.prevent="onDrop"
        >
          <!-- Icon -->
          <div class="ap-dz-icon">
            <svg width="28" height="28" fill="none" viewBox="0 0 24 24" stroke="#00236f" stroke-width="1.5">
              <path d="M14 2H6a2 2 0 00-2 2v16a2 2 0 002 2h12a2 2 0 002-2V8z"/>
              <path d="M14 2v6h6M12 18v-6M9 15l3-3 3 3"/>
            </svg>
          </div>

          <h4 class="ap-dz-title">Upload Resumes</h4>
          <p class="ap-dz-sub">
            Drag and drop PDF files here or click to browse.<br>Supports bulk uploads up to 50 files.
          </p>

          <label class="ap-btn-primary ap-dz-btn">
            <svg width="16" height="16" fill="none" viewBox="0 0 24 24" stroke="currentColor" stroke-width="2">
              <circle cx="12" cy="12" r="10"/><path d="M12 8v8M8 12h8"/>
            </svg>
            Select Files
            <input type="file" multiple accept=".pdf" class="ap-file-input" @change="onFileChange" />
          </label>

          <div class="ap-dz-constraints">
            <span>
              <svg width="11" height="11" viewBox="0 0 24 24" fill="#10b981"><path d="M9 12l2 2 4-4m6 2a9 9 0 11-18 0 9 9 0 0118 0z"/></svg>
              PDF ONLY
            </span>
            <span>
              <svg width="11" height="11" viewBox="0 0 24 24" fill="#10b981"><path d="M9 12l2 2 4-4m6 2a9 9 0 11-18 0 9 9 0 0118 0z"/></svg>
              MAX 10MB
            </span>
          </div>
        </div>

        <!-- Staged files preview -->
        <div class="ap-staged" v-if="files.length">
          <div class="ap-staged-header">
            <span class="ap-col-label">{{ files.length }} file{{ files.length > 1 ? "s" : "" }} ready</span>
            <button class="ap-btn-link" @click="uploadBulk" :disabled="busy">
              {{ busy ? "Uploading…" : "Upload All" }}
            </button>
          </div>
          <div class="ap-staged-list">
            <div class="ap-staged-item" v-for="(f, i) in files" :key="f.name">
              <div class="ap-pdf-icon">
                <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="#ba1a1a" stroke-width="2">
                  <path d="M14 2H6a2 2 0 00-2 2v16a2 2 0 002 2h12a2 2 0 002-2V8z"/><path d="M14 2v6h6"/>
                </svg>
              </div>
              <span class="ap-staged-name">{{ f.name }}</span>
              <span class="ap-staged-size">{{ fmtSize(f.size) }}</span>
              <button class="ap-staged-del" @click="removeFile(i)" title="Remove">
                <svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5">
                  <path d="M18 6L6 18M6 6l12 12"/>
                </svg>
              </button>
            </div>
          </div>
        </div>
      </div>

      <!-- RIGHT: AI trigger + list ────────────────────────────────────── -->
      <div class="ap-list-col">

        <!-- AI Trigger Card -->
        <div class="ap-ai-card">
          <div class="ap-ai-left">
            <div class="ap-ai-avatar">
              <svg width="20" height="20" viewBox="0 0 24 24" fill="white">
                <path d="M12 2C6.48 2 2 6.48 2 12s4.48 10 10 10 10-4.48 10-10S17.52 2 12 2zm-1 14H9V8h2v8zm4 0h-2V8h2v8z"/>
              </svg>
            </div>
            <div>
              <h4 class="ap-ai-title">Claude AI Enabled</h4>
              <p class="ap-ai-sub">
                Ready to screen
                <strong>{{ pendingDocs.length }}</strong>
                pending applicant{{ pendingDocs.length !== 1 ? "s" : "" }}
              </p>
            </div>
          </div>
          <button
            class="ap-btn-trigger"
            :disabled="!pendingDocs.length"
            @click="analyzeAll"
          >
            <svg width="16" height="16" viewBox="0 0 24 24" fill="currentColor">
              <path d="M13 2L3 14h9l-1 8 10-12h-9l1-8z"/>
            </svg>
            Trigger AI Screening
          </button>
        </div>

        <!-- Pending Resumes List -->
        <div class="ap-list-panel">
          <div class="ap-list-header">
            <span class="ap-col-label">
              Applicants ({{ docs.length }})
              <span class="ap-pending-badge" v-if="pendingDocs.length">
                {{ pendingDocs.length }} pending
              </span>
            </span>
            <button class="ap-btn-link ap-clear" @click="clearAll" v-if="docs.length">Clear All</button>
          </div>

          <!-- Empty -->
          <div class="ap-list-empty" v-if="!docs.length">
            <svg width="32" height="32" fill="none" viewBox="0 0 24 24" stroke="#c5c5d3" stroke-width="1.5">
              <path d="M9 5H7a2 2 0 00-2 2v12a2 2 0 002 2h10a2 2 0 002-2V7a2 2 0 00-2-2h-2"/>
              <rect x="9" y="3" width="6" height="4" rx="1"/>
            </svg>
            <p>No applicants yet. Upload resumes to get started.</p>
          </div>

          <!-- Document items -->
          <div class="ap-list-items" v-else>
            <div
              v-for="doc in visibleDocs"
              :key="doc._id"
              class="ap-doc-item"
              :class="{ 'ap-doc-expanded': expandedDoc === doc._id }"
            >
              <!-- Main row -->
              <div class="ap-doc-row">
                <!-- PDF icon -->
                <div class="ap-pdf-thumb">
                  <svg width="16" height="16" fill="none" viewBox="0 0 24 24" stroke="#ba1a1a" stroke-width="1.8">
                    <path d="M14 2H6a2 2 0 00-2 2v16a2 2 0 002 2h12a2 2 0 002-2V8z"/>
                    <path d="M14 2v6h6"/>
                  </svg>
                </div>

                <!-- Name + meta -->
                <div class="ap-doc-info">
                  <p class="ap-doc-name">{{ doc.originalName }}</p>
                  <div class="ap-doc-meta">
                    <span>{{ relativeTime(doc.createdAt) }}</span>
                    <span class="ap-dot"></span>
                    <span>{{ fmtSize(doc.size) }}</span>
                    <span class="ap-dot" v-if="doc.job?.title"></span>
                    <span v-if="doc.job?.title" class="ap-job-link">{{ doc.job.title }}</span>
                    <span class="ap-dot"></span>
                    <span :class="statusMeta(doc).cls" class="ap-status-pill">
                      <span class="ap-status-dot"></span>
                      {{ statusMeta(doc).label }}
                    </span>
                  </div>
                </div>

                <!-- Score badge (if analyzed) -->
                <div
                  class="ap-score-ring"
                  v-if="doc.analysis?.resumeScore != null"
                  :style="{ color: scoreColor(doc.analysis.resumeScore) }"
                  :title="'Resume score: ' + doc.analysis.resumeScore"
                >
                  {{ doc.analysis.resumeScore }}
                </div>

                <!-- Actions -->
                <div class="ap-doc-actions">
                  <!-- Expand toggle (only if analyzed) -->
                  <button
                    v-if="doc.analysis?.status === 'done'"
                    class="ap-btn-icon-sm"
                    :title="expandedDoc === doc._id ? 'Collapse' : 'View analysis'"
                    @click="expandedDoc = expandedDoc === doc._id ? null : doc._id"
                  >
                    <svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2"
                      :style="{ transform: expandedDoc === doc._id ? 'rotate(180deg)' : '' }">
                      <path d="M6 9l6 6 6-6"/>
                    </svg>
                  </button>

                  <!-- Analyze button (pending/failed) -->
                  <button
                    v-if="!doc.analysis || doc.analysis.status === 'pending' || doc.analysis.status === 'failed'"
                    class="ap-btn-analyze"
                    :disabled="analyzing.has(doc._id)"
                    @click="analyze(doc._id)"
                  >
                    <svg width="12" height="12" viewBox="0 0 24 24" fill="currentColor">
                      <path d="M13 2L3 14h9l-1 8 10-12h-9l1-8z"/>
                    </svg>
                    {{ analyzing.has(doc._id) ? "…" : "Analyze" }}
                  </button>

                  <!-- Delete -->
                  <button
                    class="ap-btn-del"
                    :disabled="removing.has(doc._id)"
                    @click="remove(doc._id)"
                    title="Delete"
                  >
                    <svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                      <path d="M3 6h18M8 6V4h8v2M19 6l-1 14H6L5 6"/>
                    </svg>
                  </button>
                </div>
              </div>

              <!-- Expanded analysis panel -->
              <div class="ap-analysis-panel" v-if="expandedDoc === doc._id && doc.analysis">
                <!-- Summary -->
                <p class="ap-analysis-summary" v-if="doc.analysis.summary">
                  {{ doc.analysis.summary }}
                </p>

                <!-- Three-col analysis grid -->
                <div class="ap-analysis-grid">
                  <!-- Matching skills -->
                  <div v-if="doc.analysis.matchingSkills?.length">
                    <h6 class="ap-col-label">Matching Skills</h6>
                    <div class="ap-chips">
                      <span class="ap-chip ap-chip-match" v-for="s in doc.analysis.matchingSkills" :key="s">{{ s }}</span>
                    </div>
                  </div>

                  <!-- Skill gaps -->
                  <div v-if="doc.analysis.skillGaps?.length">
                    <h6 class="ap-col-label">Skill Gaps</h6>
                    <div class="ap-chips">
                      <span class="ap-chip ap-chip-gap" v-for="g in doc.analysis.skillGaps" :key="g">{{ g }}</span>
                    </div>
                  </div>

                  <!-- Keywords -->
                  <div v-if="doc.analysis.keywords?.length">
                    <h6 class="ap-col-label">Keywords</h6>
                    <div class="ap-chips">
                      <span class="ap-chip ap-chip-kw" v-for="k in doc.analysis.keywords.slice(0,6)" :key="k">{{ k }}</span>
                    </div>
                  </div>
                </div>

                <!-- Score breakdown bar -->
                <div class="ap-score-bar-row" v-if="doc.analysis.resumeScore != null">
                  <span class="ap-score-label">Resume Score</span>
                  <div class="ap-bar-track">
                    <div
                      class="ap-bar-fill"
                      :style="{ width: doc.analysis.resumeScore + '%', background: scoreColor(doc.analysis.resumeScore) }"
                    ></div>
                  </div>
                  <span class="ap-score-val" :style="{ color: scoreColor(doc.analysis.resumeScore) }">
                    {{ doc.analysis.resumeScore }}
                  </span>
                </div>

                <!-- Sentiment + processed at -->
                <div class="ap-analysis-footer">
                  <span class="ap-sentiment" v-if="doc.analysis.sentiment?.label">
                    Sentiment: <strong>{{ doc.analysis.sentiment.label }}</strong>
                    <span class="ap-sentiment-score" v-if="doc.analysis.sentiment.score != null">
                      ({{ (doc.analysis.sentiment.score * 100).toFixed(0) }}%)
                    </span>
                  </span>
                  <span class="ap-processed" v-if="doc.analysis.processedAt">
                    Analyzed {{ relativeTime(doc.analysis.processedAt) }}
                  </span>
                  <!-- Key points -->
                  <div class="ap-keypoints" v-if="doc.analysis.keyPoints?.length">
                    <span v-for="kp in doc.analysis.keyPoints.slice(0,3)" :key="kp" class="ap-kp">{{ kp }}</span>
                  </div>
                </div>

                <!-- Recommendations -->
                <div class="ap-recs" v-if="doc.analysis.recommendations?.length">
                  <h6 class="ap-col-label" style="margin-bottom:6px">Recommendations</h6>
                  <ul class="ap-rec-list">
                    <li v-for="r in doc.analysis.recommendations" :key="r">
                      <svg width="10" height="10" viewBox="0 0 24 24" fill="#10b981">
                        <path d="M9 12l2 2 4-4m6 2a9 9 0 11-18 0 9 9 0 0118 0z"/>
                      </svg>
                      {{ r }}
                    </li>
                  </ul>
                </div>

                <!-- ── Talent Profile (extracted per spec) ──────────── -->
                <div class="ap-talent-profile" v-if="doc.analysis.talentProfile">
                  <h6 class="ap-col-label ap-tp-heading">Talent Profile</h6>

                  <!-- Basic info row -->
                  <div class="ap-tp-basic"
                    v-if="doc.analysis.talentProfile.basicInfo?.headline || doc.analysis.talentProfile.basicInfo?.location">
                    <span class="ap-tp-headline" v-if="doc.analysis.talentProfile.basicInfo.headline">
                      {{ doc.analysis.talentProfile.basicInfo.headline }}
                    </span>
                    <span class="ap-tp-location" v-if="doc.analysis.talentProfile.basicInfo.location">
                      📍 {{ doc.analysis.talentProfile.basicInfo.location }}
                    </span>
                  </div>

                  <!-- Skills with levels -->
                  <div v-if="doc.analysis.talentProfile.skills?.length">
                    <h6 class="ap-col-label">Skills</h6>
                    <div class="ap-chips">
                      <span
                        class="ap-chip ap-chip-skill"
                        v-for="sk in doc.analysis.talentProfile.skills"
                        :key="sk.name"
                        :title="sk.yearsOfExperience ? sk.yearsOfExperience + ' yrs' : ''"
                      >
                        {{ sk.name }}
                        <span class="ap-skill-level">{{ sk.level }}</span>
                        <span class="ap-skill-yr" v-if="sk.yearsOfExperience">{{ sk.yearsOfExperience }}yr</span>
                      </span>
                    </div>
                  </div>

                  <!-- Languages -->
                  <div v-if="doc.analysis.talentProfile.languages?.length">
                    <h6 class="ap-col-label">Languages</h6>
                    <div class="ap-chips">
                      <span class="ap-chip ap-chip-kw" v-for="lang in doc.analysis.talentProfile.languages" :key="lang.name">
                        {{ lang.name }} · {{ lang.proficiency }}
                      </span>
                    </div>
                  </div>

                  <!-- Experience timeline -->
                  <div v-if="doc.analysis.talentProfile.experience?.length">
                    <h6 class="ap-col-label">Experience</h6>
                    <div class="ap-exp-list">
                      <div
                        class="ap-exp-item"
                        v-for="ex in doc.analysis.talentProfile.experience.slice(0, 3)"
                        :key="ex.company + ex.role"
                      >
                        <span class="ap-exp-role">{{ ex.role }}</span>
                        <span class="ap-exp-sep">@</span>
                        <span class="ap-exp-co">{{ ex.company }}</span>
                        <span class="ap-exp-dates">{{ ex.startDate }} – {{ ex.endDate || 'Present' }}</span>
                        <span class="ap-exp-current" v-if="ex.isCurrent">current</span>
                      </div>
                    </div>
                  </div>

                  <!-- Education -->
                  <div v-if="doc.analysis.talentProfile.education?.length">
                    <h6 class="ap-col-label">Education</h6>
                    <div class="ap-exp-list">
                      <div
                        class="ap-exp-item"
                        v-for="ed in doc.analysis.talentProfile.education"
                        :key="ed.institution"
                      >
                        <span class="ap-exp-role">{{ ed.degree }}<span v-if="ed.fieldOfStudy"> in {{ ed.fieldOfStudy }}</span></span>
                        <span class="ap-exp-sep">·</span>
                        <span class="ap-exp-co">{{ ed.institution }}</span>
                        <span class="ap-exp-dates" v-if="ed.endYear">{{ ed.endYear }}</span>
                      </div>
                    </div>
                  </div>

                  <!-- Certifications -->
                  <div v-if="doc.analysis.talentProfile.certifications?.length">
                    <h6 class="ap-col-label">Certifications</h6>
                    <div class="ap-chips">
                      <span class="ap-chip ap-chip-cert" v-for="c in doc.analysis.talentProfile.certifications" :key="c.name">
                        {{ c.name }}<span v-if="c.issuer"> · {{ c.issuer }}</span>
                      </span>
                    </div>
                  </div>

                  <!-- Availability + Social links -->
                  <div class="ap-tp-footer">
                    <span class="ap-avail-badge" v-if="doc.analysis.talentProfile.availability?.status">
                      {{ doc.analysis.talentProfile.availability.status }}
                      <span v-if="doc.analysis.talentProfile.availability.type">
                        · {{ doc.analysis.talentProfile.availability.type }}
                      </span>
                    </span>
                    <div class="ap-social-links" v-if="doc.analysis.talentProfile.socialLinks">
                      <a
                        v-if="doc.analysis.talentProfile.socialLinks.linkedin"
                        :href="doc.analysis.talentProfile.socialLinks.linkedin"
                        target="_blank" rel="noopener"
                        class="ap-social-link"
                      >LinkedIn</a>
                      <a
                        v-if="doc.analysis.talentProfile.socialLinks.github"
                        :href="doc.analysis.talentProfile.socialLinks.github"
                        target="_blank" rel="noopener"
                        class="ap-social-link"
                      >GitHub</a>
                      <a
                        v-if="doc.analysis.talentProfile.socialLinks.portfolio"
                        :href="doc.analysis.talentProfile.socialLinks.portfolio"
                        target="_blank" rel="noopener"
                        class="ap-social-link"
                      >Portfolio</a>
                    </div>
                  </div>
                </div>
              </div>
            </div>
          </div>

          <!-- View more -->
          <div class="ap-view-more" v-if="hasMore">
            <button class="ap-btn-link" @click="visibleCount += 4">
              View {{ Math.min(4, docs.length - visibleCount) }} more applicants
              <svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5">
                <path d="M6 9l6 6 6-6"/>
              </svg>
            </button>
          </div>
        </div>
      </div>
    </div>

    <!-- ── Bento insight cards ──────────────────────────────────────── -->
    <div class="ap-bento">
      <div class="ap-bento-card">
        <div class="ap-bento-icon ap-bento-icon-info">
          <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="#555d7e" stroke-width="2">
            <circle cx="12" cy="12" r="10"/><path d="M12 16v-4M12 8h.01"/>
          </svg>
        </div>
        <h5 class="ap-bento-title">How it works</h5>
        <p class="ap-bento-body">
          Our AI parses technical stacks, years of experience, and soft skills to score candidates against the Job Description.
        </p>
      </div>

      <div class="ap-bento-card">
        <div class="ap-bento-icon ap-bento-icon-check">
          <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="#10b981" stroke-width="2">
            <path d="M9 12l2 2 4-4m6 2a9 9 0 11-18 0 9 9 0 0118 0z"/>
          </svg>
        </div>
        <h5 class="ap-bento-title">JD Alignment</h5>
        <p class="ap-bento-body">
          Currently screening for
          <strong style="color:#555d7e">{{ selectedJob?.title || "all positions" }}</strong>.
          Ensure resumes are legible and in English.
        </p>
      </div>

      <div class="ap-bento-card">
        <div class="ap-bento-icon ap-bento-icon-lock">
          <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="#ba1a1a" stroke-width="2">
            <path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z"/>
          </svg>
        </div>
        <h5 class="ap-bento-title">Data Privacy</h5>
        <p class="ap-bento-body">
          All uploaded resumes are processed in a secure silo and are deleted after 30 days of inactivity.
        </p>
      </div>
    </div>

  </div>
</template>

<style scoped>
/* ── Design tokens ─────────────────────────────────────────────────────────── */
:root {
  --primary:        #00236f;
  --primary-c:      #1e3a8a;
  --surface:        #faf8ff;
  --surface-low:    #f4f3fa;
  --surface-c:      #eeedf4;
  --surface-ch:     #e9e7ef;
  --surface-chh:    #e3e1e9;
  --surface-lo:     #ffffff;
  --on-surface:     #1a1b21;
  --on-surface-v:   #444651;
  --outline-v:      #c5c5d3;
  --tfix:           #6ffbbe;
  --on-tfix:        #002113;
  --error:          #ba1a1a;
  --error-c:        #ffdad6;
  --on-error-c:     #93000a;
  --secondary:      #555d7e;
  --radius:         10px;
  --radius-lg:      14px;
  --shadow:         0 20px 40px rgba(0,35,111,0.06);
}

/* ── Root ──────────────────────────────────────────────────────────────────── */
.ap-root {
  font-family: "Inter", system-ui, sans-serif;
  color: var(--on-surface);
  max-width: 1020px;
  padding: 0 0 64px;
}

/* ── Page header ───────────────────────────────────────────────────────────── */
.ap-page-header {
  display: flex;
  justify-content: space-between;
  align-items: flex-start;
  gap: 24px;
  margin-bottom: 28px;
}
.ap-eyebrow {
  font-size: 10.5px;
  font-weight: 700;
  letter-spacing: .12em;
  text-transform: uppercase;
  color: var(--on-surface-v);
  margin: 0 0 6px;
}
.ap-hero-title {
  font-size: 2rem;
  font-weight: 900;
  letter-spacing: -0.02em;
  color: var(--primary);
  margin: 0 0 6px;
  line-height: 1.15;
}
.ap-hero-sub {
  font-size: 13.5px;
  color: var(--on-surface-v);
  margin: 0;
  max-width: 460px;
  line-height: 1.65;
}
.ap-header-right {
  display: flex;
  flex-direction: column;
  align-items: flex-end;
  gap: 10px;
  flex-shrink: 0;
}
.ap-credits-badge {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  padding: 5px 12px;
  background: rgba(111,251,190,.2);
  color: var(--on-tfix);
  border-radius: 9999px;
  font-size: 10.5px;
  font-weight: 800;
  letter-spacing: .08em;
}

/* ── Select ────────────────────────────────────────────────────────────────── */
.ap-select-wrap { position: relative; display: flex; align-items: center; }
.ap-select-icon { position: absolute; left: 11px; color: var(--on-surface-v); pointer-events: none; }
.ap-select {
  appearance: none;
  padding: 9px 14px 9px 32px;
  background: var(--surface-lo);
  border: 1px solid rgba(197,197,211,.3);
  border-radius: var(--radius);
  font-size: 13px;
  font-weight: 500;
  color: var(--on-surface);
  min-width: 200px;
  cursor: pointer;
  outline: none;
}
.ap-select:focus { border-color: var(--primary-c); }

/* ── Workspace grid ────────────────────────────────────────────────────────── */
.ap-workspace {
  display: grid;
  grid-template-columns: 380px 1fr;
  gap: 20px;
  align-items: start;
  margin-bottom: 32px;
}

/* ── Upload col ────────────────────────────────────────────────────────────── */
.ap-upload-col { display: flex; flex-direction: column; gap: 14px; }

.ap-dropzone {
  background: var(--surface-lo);
  border: 2px dashed rgba(197,197,211,.5);
  border-radius: var(--radius-lg);
  padding: 36px 28px;
  display: flex;
  flex-direction: column;
  align-items: center;
  text-align: center;
  transition: border-color .2s, background .2s;
}
.ap-dropzone-active {
  border-color: var(--primary-c);
  background: rgba(220,225,255,.12);
}
.ap-dz-icon {
  width: 56px;
  height: 56px;
  background: var(--surface-low);
  border-radius: var(--radius);
  display: flex;
  align-items: center;
  justify-content: center;
  margin-bottom: 16px;
}
.ap-dz-title {
  font-size: 1.15rem;
  font-weight: 800;
  color: var(--primary);
  margin: 0 0 8px;
}
.ap-dz-sub {
  font-size: 12.5px;
  color: var(--on-surface-v);
  line-height: 1.6;
  margin: 0 0 24px;
}
.ap-dz-btn {
  position: relative;
  cursor: pointer;
  margin-bottom: 20px;
}
.ap-file-input {
  position: absolute;
  inset: 0;
  opacity: 0;
  cursor: pointer;
  width: 100%;
}
.ap-dz-constraints {
  display: flex;
  gap: 16px;
}
.ap-dz-constraints span {
  display: flex;
  align-items: center;
  gap: 4px;
  font-size: 9.5px;
  font-weight: 800;
  letter-spacing: .1em;
  text-transform: uppercase;
  color: var(--outline-v);
}

/* ── Staged files ──────────────────────────────────────────────────────────── */
.ap-staged {
  background: var(--surface-low);
  border-radius: var(--radius);
  overflow: hidden;
}
.ap-staged-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 10px 14px;
}
.ap-staged-list { display: flex; flex-direction: column; }
.ap-staged-item {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 8px 14px;
  background: var(--surface-lo);
  margin: 0 8px 6px;
  border-radius: 8px;
}
.ap-pdf-icon {
  width: 30px;
  height: 30px;
  background: rgba(186,26,26,.08);
  border-radius: 6px;
  display: flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
}
.ap-staged-name {
  flex: 1;
  font-size: 11.5px;
  font-weight: 600;
  color: var(--primary);
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.ap-staged-size {
  font-size: 10px;
  color: var(--outline-v);
  flex-shrink: 0;
}
.ap-staged-del {
  background: none;
  border: none;
  color: var(--outline-v);
  cursor: pointer;
  padding: 2px;
  line-height: 1;
  transition: color .15s;
  flex-shrink: 0;
}
.ap-staged-del:hover { color: var(--error); }

/* ── List col ──────────────────────────────────────────────────────────────── */
.ap-list-col { display: flex; flex-direction: column; gap: 14px; }

/* AI trigger card */
.ap-ai-card {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 16px;
  padding: 18px 22px;
  background: rgba(255,255,255,.72);
  backdrop-filter: blur(12px);
  border: 1px solid rgba(255,255,255,.4);
  border-radius: var(--radius-lg);
  box-shadow: var(--shadow);
}
.ap-ai-left { display: flex; align-items: center; gap: 14px; }
.ap-ai-avatar {
  width: 44px;
  height: 44px;
  border-radius: 50%;
  background: linear-gradient(135deg, #2563eb, #10b981);
  display: flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
}
.ap-ai-title {
  font-size: 14px;
  font-weight: 800;
  color: var(--primary);
  margin: 0 0 2px;
}
.ap-ai-sub {
  font-size: 12px;
  color: var(--on-surface-v);
  margin: 0;
}

/* ── Pending list ──────────────────────────────────────────────────────────── */
.ap-list-panel {
  background: var(--surface-low);
  border-radius: var(--radius-lg);
  overflow: hidden;
}
.ap-list-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 16px 20px 10px;
}
.ap-pending-badge {
  display: inline-flex;
  margin-left: 8px;
  padding: 2px 8px;
  background: rgba(197,197,211,.4);
  border-radius: 9999px;
  font-size: 9.5px;
  font-weight: 700;
  letter-spacing: .06em;
  color: var(--on-surface-v);
  text-transform: none;
}
.ap-list-empty {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 10px;
  padding: 40px 20px;
  color: var(--on-surface-v);
  font-size: 12.5px;
  text-align: center;
}
.ap-list-items { padding: 0 10px; display: flex; flex-direction: column; gap: 6px; padding-bottom: 6px; }

/* Doc item */
.ap-doc-item {
  background: var(--surface-lo);
  border-radius: var(--radius);
  overflow: hidden;
  transition: box-shadow .18s;
}
.ap-doc-item:hover { box-shadow: 0 4px 16px rgba(0,35,111,.06); }

.ap-doc-row {
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 12px 14px;
}
.ap-pdf-thumb {
  width: 36px;
  height: 36px;
  background: rgba(186,26,26,.07);
  border-radius: 8px;
  display: flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
}
.ap-doc-info { flex: 1; min-width: 0; }
.ap-doc-name {
  font-size: 13px;
  font-weight: 700;
  color: var(--primary);
  margin: 0 0 4px;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}
.ap-doc-meta {
  display: flex;
  align-items: center;
  gap: 5px;
  flex-wrap: wrap;
  font-size: 10.5px;
  color: var(--outline-v);
  font-weight: 500;
}
.ap-dot {
  width: 3px;
  height: 3px;
  background: var(--outline-v);
  border-radius: 50%;
  flex-shrink: 0;
}
.ap-job-link { color: var(--secondary); font-weight: 600; }

/* Status pills */
.ap-status-pill {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  font-size: 9.5px;
  font-weight: 800;
  letter-spacing: .08em;
  text-transform: uppercase;
}
.ap-status-dot {
  width: 5px;
  height: 5px;
  border-radius: 50%;
  background: currentColor;
}
.st-pending    { color: var(--secondary); }
.st-processing { color: #f59e0b; }
.st-done       { color: #10b981; }
.st-failed     { color: var(--error); }

/* Score ring */
.ap-score-ring {
  font-size: 13px;
  font-weight: 900;
  min-width: 34px;
  text-align: center;
  flex-shrink: 0;
}

/* Doc actions */
.ap-doc-actions { display: flex; align-items: center; gap: 6px; flex-shrink: 0; }
.ap-btn-icon-sm {
  width: 28px;
  height: 28px;
  background: var(--surface-c);
  border: none;
  border-radius: 7px;
  display: flex;
  align-items: center;
  justify-content: center;
  color: var(--on-surface-v);
  cursor: pointer;
  transition: background .15s;
}
.ap-btn-icon-sm svg { transition: transform .2s; }
.ap-btn-icon-sm:hover { background: var(--surface-ch); }
.ap-btn-analyze {
  display: flex;
  align-items: center;
  gap: 4px;
  padding: 5px 10px;
  background: linear-gradient(135deg, var(--primary), var(--primary-c));
  color: #fff;
  border: none;
  border-radius: 7px;
  font-size: 10.5px;
  font-weight: 700;
  cursor: pointer;
  opacity: 1;
  transition: opacity .15s;
}
.ap-btn-analyze:disabled { opacity: .55; cursor: default; }
.ap-btn-del {
  width: 28px;
  height: 28px;
  background: none;
  border: none;
  border-radius: 7px;
  display: flex;
  align-items: center;
  justify-content: center;
  color: var(--outline-v);
  cursor: pointer;
  opacity: 0;
  transition: opacity .15s, color .15s, background .15s;
}
.ap-doc-item:hover .ap-btn-del { opacity: 1; }
.ap-btn-del:hover { color: var(--error); background: rgba(186,26,26,.08); }

/* ── Analysis expanded panel ───────────────────────────────────────────────── */
.ap-analysis-panel {
  padding: 0 14px 14px;
  border-top: 1px solid var(--surface-low);
  display: flex;
  flex-direction: column;
  gap: 12px;
}
.ap-analysis-summary {
  font-size: 12.5px;
  color: var(--on-surface-v);
  line-height: 1.65;
  margin: 10px 0 0;
  padding: 12px 14px;
  background: var(--surface-low);
  border-radius: 8px;
}
.ap-analysis-grid {
  display: grid;
  grid-template-columns: repeat(3, 1fr);
  gap: 14px;
}
.ap-col-label {
  font-size: 9.5px;
  font-weight: 800;
  letter-spacing: .12em;
  text-transform: uppercase;
  color: var(--outline-v);
  margin: 0 0 8px;
  display: block;
}
.ap-chips { display: flex; flex-wrap: wrap; gap: 4px; }
.ap-chip {
  padding: 3px 8px;
  border-radius: 5px;
  font-size: 10px;
  font-weight: 700;
}
.ap-chip-match { background: rgba(111,251,190,.25); color: var(--on-tfix); }
.ap-chip-gap   { background: rgba(255,218,214,.55); color: var(--on-error-c); }
.ap-chip-kw    { background: var(--surface-c); color: var(--on-surface-v); }

.ap-score-bar-row {
  display: grid;
  grid-template-columns: 100px 1fr 32px;
  align-items: center;
  gap: 10px;
}
.ap-score-label { font-size: 11px; font-weight: 600; color: var(--on-surface-v); }
.ap-bar-track {
  height: 6px;
  background: var(--surface-ch);
  border-radius: 9999px;
  overflow: hidden;
}
.ap-bar-fill { height: 100%; border-radius: 9999px; transition: width .5s ease; }
.ap-score-val { font-size: 11px; font-weight: 800; text-align: right; }

.ap-analysis-footer {
  display: flex;
  align-items: center;
  gap: 12px;
  flex-wrap: wrap;
}
.ap-sentiment, .ap-processed {
  font-size: 11px;
  color: var(--on-surface-v);
}
.ap-sentiment strong { text-transform: capitalize; color: var(--secondary); }
.ap-keypoints { display: flex; gap: 5px; flex-wrap: wrap; }
.ap-kp {
  padding: 2px 8px;
  background: var(--surface-c);
  border-radius: 9999px;
  font-size: 10px;
  color: var(--on-surface-v);
  font-weight: 500;
}
.ap-recs {}
.ap-rec-list {
  list-style: none;
  padding: 0;
  margin: 0;
  display: flex;
  flex-direction: column;
  gap: 4px;
}
.ap-rec-list li {
  display: flex;
  align-items: flex-start;
  gap: 6px;
  font-size: 11.5px;
  color: var(--on-surface-v);
  line-height: 1.5;
}

/* ── Talent Profile panel ──────────────────────────────────────────────────── */
.ap-talent-profile {
  border-top: 1px solid var(--surface-low);
  padding-top: 12px;
  display: flex;
  flex-direction: column;
  gap: 10px;
}
.ap-tp-heading { margin-bottom: 2px !important; }
.ap-tp-basic { display: flex; align-items: center; gap: 12px; flex-wrap: wrap; }
.ap-tp-headline { font-size: 12px; font-weight: 600; color: var(--primary-c); font-style: italic; }
.ap-tp-location { font-size: 11px; color: var(--on-surface-v); }
.ap-chip-skill { background: rgba(30,58,138,.1); color: var(--primary); display: inline-flex; align-items: center; gap: 4px; }
.ap-skill-level { font-size: 8.5px; font-weight: 700; text-transform: uppercase; letter-spacing: .06em; opacity: .65; }
.ap-skill-yr    { font-size: 8.5px; font-weight: 800; opacity: .6; }
.ap-chip-cert   { background: rgba(245,158,11,.12); color: #92400e; }
.ap-exp-list    { display: flex; flex-direction: column; gap: 5px; }
.ap-exp-item    { display: flex; align-items: center; gap: 5px; flex-wrap: wrap; font-size: 11px; }
.ap-exp-role    { font-weight: 700; color: var(--on-surface); }
.ap-exp-sep     { color: var(--outline-v); }
.ap-exp-co      { color: var(--secondary); font-weight: 600; }
.ap-exp-dates   { color: var(--outline-v); font-size: 10px; margin-left: auto; }
.ap-exp-current { font-size: 8.5px; font-weight: 800; text-transform: uppercase; letter-spacing: .08em; color: #10b981; padding: 1px 5px; background: rgba(16,185,129,.12); border-radius: 3px; }
.ap-tp-footer   { display: flex; align-items: center; gap: 10px; flex-wrap: wrap; padding-top: 6px; border-top: 1px solid rgba(197,197,211,.2); }
.ap-avail-badge { display: inline-flex; align-items: center; gap: 4px; padding: 3px 9px; background: rgba(111,251,190,.2); color: var(--on-tfix); border-radius: 9999px; font-size: 9.5px; font-weight: 800; letter-spacing: .06em; text-transform: uppercase; }
.ap-social-links { display: flex; gap: 6px; }
.ap-social-link { font-size: 10.5px; font-weight: 700; color: var(--primary-c); text-decoration: none; padding: 3px 9px; background: var(--surface-c); border-radius: 5px; transition: background .15s; }
.ap-social-link:hover { background: var(--surface-ch); }
.ap-sentiment-score { font-weight: 400; opacity: .7; }

/* ── View more / clear ─────────────────────────────────────────────────────── */
.ap-view-more {
  padding: 12px;
  background: rgba(233,231,239,.4);
  text-align: center;
}
.ap-clear { color: var(--error) !important; }

/* ── Buttons ───────────────────────────────────────────────────────────────── */
.ap-btn-primary {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  padding: 11px 22px;
  background: linear-gradient(135deg, var(--primary), var(--primary-c));
  color: #fff;
  border: none;
  border-radius: var(--radius);
  font-size: 13.5px;
  font-weight: 700;
  cursor: pointer;
  transition: opacity .15s;
}
.ap-btn-primary:hover { opacity: .9; }
.ap-btn-trigger {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  padding: 10px 18px;
  background: linear-gradient(135deg, var(--primary), var(--primary-c));
  color: #fff;
  border: none;
  border-radius: var(--radius);
  font-size: 13px;
  font-weight: 700;
  cursor: pointer;
  white-space: nowrap;
  transition: opacity .15s, transform .15s;
  flex-shrink: 0;
}
.ap-btn-trigger:hover:not(:disabled) { transform: translateY(-1px); }
.ap-btn-trigger:disabled { opacity: .5; cursor: default; }
.ap-btn-link {
  background: none;
  border: none;
  color: var(--primary);
  font-size: 11px;
  font-weight: 700;
  letter-spacing: .06em;
  cursor: pointer;
  display: inline-flex;
  align-items: center;
  gap: 4px;
  padding: 0;
  transition: opacity .15s;
}
.ap-btn-link:hover { opacity: .75; }
.ap-btn-link:disabled { opacity: .45; cursor: default; }

/* ── Bento cards ───────────────────────────────────────────────────────────── */
.ap-bento {
  display: grid;
  grid-template-columns: repeat(3, 1fr);
  gap: 16px;
}
.ap-bento-card {
  background: var(--surface-low);
  border-radius: var(--radius-lg);
  padding: 22px 20px;
}
.ap-bento-icon {
  width: 36px;
  height: 36px;
  border-radius: 9px;
  display: flex;
  align-items: center;
  justify-content: center;
  margin-bottom: 12px;
}
.ap-bento-icon-info  { background: rgba(85,93,126,.1); }
.ap-bento-icon-check { background: rgba(16,185,129,.1); }
.ap-bento-icon-lock  { background: rgba(186,26,26,.08); }
.ap-bento-title {
  font-size: 13.5px;
  font-weight: 800;
  color: var(--primary);
  margin: 0 0 8px;
}
.ap-bento-body {
  font-size: 12.5px;
  color: var(--on-surface-v);
  line-height: 1.65;
  margin: 0;
}
</style>