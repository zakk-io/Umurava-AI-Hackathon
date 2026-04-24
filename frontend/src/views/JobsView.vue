<script setup>
import { onMounted, ref, computed } from "vue";
import { jobsApi } from "../services/api";

/* ─── State ─────────────────────────────────────── */
const jobs          = ref([]);
const statusFilter  = ref("active");
const screeningJobId = ref("");
const deletingJobId  = ref("");
const error         = ref("");
const showCreateModal = ref(false);
const showEditModal   = ref(false);
const showDeleteConfirm = ref(null); // holds job to confirm

const emptyForm = () => ({
  title: "", company: "", location: "",
  seniority: "", employmentType: "Full-time", description: "",
  requiredSkills: [], preferredSkills: [],
  minYearsExperience: 0, topNDefault: 10, status: "active",
});

const form     = ref(emptyForm());
const editForm = ref(emptyForm());
const editJobId = ref(null);

/* ─── Pagination ─────────────────────────────────── */
const page  = ref(1);
const total = ref(0);
const pages = ref(1);
const limit = 10;

/* ─── Helpers ────────────────────────────────────── */
const statusFilterDisplay = computed(() =>
  statusFilter.value === "" ? "All" : statusFilter.value.charAt(0).toUpperCase() + statusFilter.value.slice(1)
);

function jobInitials(job) {
  return job.title.split(" ").slice(0, 2).map(w => w[0]).join("").toUpperCase();
}

function avatarColor(index) {
  const colors = [
    "bg-primary-container text-on-primary-container",
    "bg-tertiary-fixed-dim text-tertiary",
    "bg-secondary-fixed text-on-secondary-fixed",
    "bg-surface-container-highest text-on-surface-variant",
  ];
  return colors[index % colors.length];
}

function statusClass(status) {
  if (status === "active")  return "status-active";
  if (status === "closed")  return "status-closed";
  return "status-draft";
}

function formatDate(d) {
  return new Date(d).toLocaleDateString("en-GB", { day: "2-digit", month: "short", year: "numeric" });
}

/* ─── API Actions ────────────────────────────────── */
async function loadJobs() {
  try {
    const query = { page: page.value, limit };
    if (statusFilter.value) query.status = statusFilter.value;
    const { data } = await jobsApi.list(query);
    jobs.value  = data.jobs  || [];
    total.value = data.total || 0;
    pages.value = data.pages || 1;
  } catch {}
}

async function createJob() {
  error.value = "";
  try {
    await jobsApi.create(form.value);
    form.value = emptyForm();
    showCreateModal.value = false;
    page.value = 1;
    await loadJobs();
  } catch (e) {
    error.value = e.response?.data?.error || "Could not create job";
  }
}

function openEdit(job) {
  editJobId.value = job._id;
  editForm.value = {
    title: job.title, company: job.company || "", location: job.location || "",
    seniority: job.seniority || "", employmentType: job.employmentType || "Full-time",
    description: job.description || "", requiredSkills: job.requiredSkills || [],
    preferredSkills: job.preferredSkills || [], minYearsExperience: job.minYearsExperience || 0,
    topNDefault: job.topNDefault || 10, status: job.status || "active",
  };
  showEditModal.value = true;
}

async function saveEdit() {
  error.value = "";
  try {
    await jobsApi.update(editJobId.value, editForm.value);
    showEditModal.value = false;
    await loadJobs();
  } catch (e) {
    error.value = e.response?.data?.error || "Could not update job";
  }
}

async function deleteJob(job) {
  deletingJobId.value = job._id;
  try {
    await jobsApi.delete(job._id);
    showDeleteConfirm.value = null;
    await loadJobs();
  } catch (e) {
    error.value = e.response?.data?.error || "Could not delete job";
  } finally {
    deletingJobId.value = "";
  }
}

async function screenJob(jobId) {
  screeningJobId.value = jobId;
  try {
    await jobsApi.screen(jobId, 10);
    await loadJobs();
  } finally {
    screeningJobId.value = "";
  }
}

function setFilter(f) {
  statusFilter.value = f;
  page.value = 1;
  loadJobs();
}

function goPage(p) {
  if (p < 1 || p > pages.value) return;
  page.value = p;
  loadJobs();
}

onMounted(loadJobs);
</script>

<template>
  <div class="jv-root">

    <!-- ══════════════ PAGE HEADER ══════════════ -->
    <div class="jv-header">
      <div class="jv-header-text">
        <h1 class="jv-page-title">Job Management</h1>
        <p class="jv-page-sub">Oversee your active talent pipelines and historical listings.</p>
      </div>

      <div class="jv-header-actions">
        <!-- Status tabs -->
        <div class="jv-filter-tabs">
          <button
            v-for="tab in ['active', 'closed', 'draft', '']"
            :key="tab"
            class="jv-tab"
            :class="{ 'jv-tab--active': statusFilter === tab }"
            @click="setFilter(tab)"
          >
            {{ tab === '' ? 'All' : tab.charAt(0).toUpperCase() + tab.slice(1) }}
          </button>
        </div>

        <button class="jv-btn-icon" title="Filters">
          <span class="jv-icon">tune</span>
          Filters
        </button>

        <button class="jv-btn-primary" @click="showCreateModal = true">
          <span class="jv-icon">add</span>
          Create New Job
        </button>
      </div>
    </div>

    <!-- ══════════════ MAIN CONTENT GRID ══════════════ -->
    <div class="jv-content-grid">

      <!-- ── Jobs Table ── -->
      <div class="jv-table-wrap">
        <table class="jv-table">
          <thead>
            <tr>
              <th>Job Title &amp; Company</th>
              <th>Location</th>
              <th>Seniority</th>
              <th class="text-center">Applicants</th>
              <th>Status</th>
              <th>Updated</th>
              <th class="text-right">Actions</th>
            </tr>
          </thead>
          <tbody>
            <tr v-if="jobs.length === 0">
              <td colspan="7" class="jv-empty">No jobs found.</td>
            </tr>

            <tr
              v-for="(job, i) in jobs"
              :key="job._id"
              class="jv-row"
              :class="{ 'jv-row--closed': job.status === 'closed' }"
            >
              <!-- Title / Company -->
              <td class="jv-td">
                <div class="jv-job-identity">
                  <div class="jv-avatar" :class="avatarColor(i)">{{ jobInitials(job) }}</div>
                  <div>
                    <p class="jv-job-title">{{ job.title }}</p>
                    <p class="jv-job-company">{{ job.company || '—' }}</p>
                  </div>
                </div>
              </td>

              <!-- Location -->
              <td class="jv-td">
                <span class="jv-meta">
                  <span class="jv-icon jv-icon--sm">location_on</span>
                  {{ job.location || '—' }}
                </span>
              </td>

              <!-- Seniority -->
              <td class="jv-td">
                <span class="jv-pill">{{ job.seniority || 'N/A' }}</span>
              </td>

              <!-- Applicants -->
              <td class="jv-td text-center">
                <div class="jv-applicant-count">
                  <span class="jv-count-num">{{ job.latestShortlist?.totalCandidates ?? '—' }}</span>
                </div>
              </td>

              <!-- Status -->
              <td class="jv-td">
                <div class="jv-status" :class="statusClass(job.status)">
                  <span class="jv-status-dot"></span>
                  {{ job.status.charAt(0).toUpperCase() + job.status.slice(1) }}
                </div>
              </td>

              <!-- Updated -->
              <td class="jv-td jv-date">{{ formatDate(job.updatedAt) }}</td>

              <!-- Actions -->
              <td class="jv-td">
                <div class="jv-actions">
                  <!-- AI Screen -->
                  <button
                    class="jv-action-btn jv-action-btn--screen"
                    :disabled="screeningJobId === job._id"
                    :title="screeningJobId === job._id ? 'Screening…' : 'Run AI Screening'"
                    @click="screenJob(job._id)"
                  >
                    <span class="jv-icon">auto_awesome</span>
                    <span v-if="screeningJobId === job._id" class="jv-spin jv-icon">progress_activity</span>
                  </button>

                  <!-- Edit -->
                  <button
                    class="jv-action-btn jv-action-btn--edit"
                    title="Edit Job"
                    @click="openEdit(job)"
                  >
                    <span class="jv-icon">edit</span>
                  </button>

                  <!-- Delete -->
<button
  class="jv-action-btn jv-action-btn--delete"
  title="Delete Job"
  @click="showDeleteConfirm = job"
>
  🗑️
</button>
                </div>
              </td>
            </tr>
          </tbody>
        </table>

        <!-- Pagination -->
        <div class="jv-pagination">
          <p class="jv-page-info">Showing {{ (page - 1) * limit + 1 }}–{{ Math.min(page * limit, total) }} of {{ total }} job listings</p>
          <div class="jv-page-btns">
            <button class="jv-page-btn" :disabled="page === 1" @click="goPage(page - 1)">
              <span class="jv-icon">chevron_left</span>
            </button>
            <button
              v-for="p in pages"
              :key="p"
              class="jv-page-btn"
              :class="{ 'jv-page-btn--active': p === page }"
              @click="goPage(p)"
            >{{ p }}</button>
            <button class="jv-page-btn" :disabled="page === pages" @click="goPage(page + 1)">
              <span class="jv-icon">chevron_right</span>
            </button>
          </div>
        </div>
      </div>

      <!-- ── Right Sidebar ── -->

    </div>

    <!-- ══════════════ CREATE MODAL ══════════════ -->
    <Teleport to="body">
      <div v-if="showCreateModal" class="jv-overlay" @click.self="showCreateModal = false">
        <div class="jv-modal">
          <div class="jv-modal-header">
            <h2 class="jv-modal-title">Create New Job</h2>
            <button class="jv-modal-close" @click="showCreateModal = false">
              <span class="jv-icon">close</span>
            </button>
          </div>

          <div class="jv-modal-body">
            <div class="jv-form-grid">
              <div class="jv-field">
                <label>Job Title *</label>
                <input v-model="form.title" placeholder="e.g. Senior Frontend Architect" />
              </div>
              <div class="jv-field">
                <label>Company</label>
                <input v-model="form.company" placeholder="e.g. TechFlow Systems" />
              </div>
              <div class="jv-field">
                <label>Location</label>
                <input v-model="form.location" placeholder="e.g. Kigali, RW" />
              </div>
              <div class="jv-field">
                <label>Seniority</label>
                <select v-model="form.seniority">
                  <option value="">Select level</option>
                  <option>Junior</option>
                  <option>Mid-Senior</option>
                  <option>Senior</option>
                  <option>Expert</option>
                  <option>Lead</option>
                </select>
              </div>
              <div class="jv-field">
                <label>Employment Type</label>
                <select v-model="form.employmentType">
                  <option>Full-time</option>
                  <option>Part-time</option>
                  <option>Contract</option>
                  <option>Remote</option>
                </select>
              </div>
              <div class="jv-field">
                <label>Min. Years Experience</label>
                <input v-model.number="form.minYearsExperience" type="number" min="0" placeholder="0" />
              </div>
              <div class="jv-field jv-field--full">
                <label>Job Description *</label>
                <textarea v-model="form.description" rows="5" placeholder="Describe the role, responsibilities and requirements…"></textarea>
              </div>
              <div class="jv-field">
                <label>Status</label>
                <select v-model="form.status">
                  <option value="active">Active</option>
                  <option value="draft">Draft</option>
                  <option value="closed">Closed</option>
                </select>
              </div>
            </div>

            <p v-if="error" class="jv-error">{{ error }}</p>
          </div>

          <div class="jv-modal-footer">
            <button class="jv-btn-ghost" @click="showCreateModal = false">Cancel</button>
            <button class="jv-btn-primary" @click="createJob">
              <span class="jv-icon">add</span> Create Job
            </button>
          </div>
        </div>
      </div>
    </Teleport>

    <!-- ══════════════ EDIT MODAL ══════════════ -->
    <Teleport to="body">
      <div v-if="showEditModal" class="jv-overlay" @click.self="showEditModal = false">
        <div class="jv-modal">
          <div class="jv-modal-header">
            <h2 class="jv-modal-title">Edit Job</h2>
            <button class="jv-modal-close" @click="showEditModal = false">
              <span class="jv-icon">close</span>
            </button>
          </div>

          <div class="jv-modal-body">
            <div class="jv-form-grid">
              <div class="jv-field">
                <label>Job Title *</label>
                <input v-model="editForm.title" placeholder="e.g. Senior Frontend Architect" />
              </div>
              <div class="jv-field">
                <label>Company</label>
                <input v-model="editForm.company" placeholder="e.g. TechFlow Systems" />
              </div>
              <div class="jv-field">
                <label>Location</label>
                <input v-model="editForm.location" placeholder="e.g. Kigali, RW" />
              </div>
              <div class="jv-field">
                <label>Seniority</label>
                <select v-model="editForm.seniority">
                  <option value="">Select level</option>
                  <option>Junior</option>
                  <option>Mid-Senior</option>
                  <option>Senior</option>
                  <option>Expert</option>
                  <option>Lead</option>
                </select>
              </div>
              <div class="jv-field">
                <label>Employment Type</label>
                <select v-model="editForm.employmentType">
                  <option>Full-time</option>
                  <option>Part-time</option>
                  <option>Contract</option>
                  <option>Remote</option>
                </select>
              </div>
              <div class="jv-field">
                <label>Min. Years Experience</label>
                <input v-model.number="editForm.minYearsExperience" type="number" min="0" />
              </div>
              <div class="jv-field jv-field--full">
                <label>Job Description *</label>
                <textarea v-model="editForm.description" rows="5"></textarea>
              </div>
              <div class="jv-field">
                <label>Status</label>
                <select v-model="editForm.status">
                  <option value="active">Active</option>
                  <option value="draft">Draft</option>
                  <option value="closed">Closed</option>
                </select>
              </div>
            </div>

            <p v-if="error" class="jv-error">{{ error }}</p>
          </div>

          <div class="jv-modal-footer">
            <button class="jv-btn-ghost" @click="showEditModal = false">Cancel</button>
            <button class="jv-btn-primary" @click="saveEdit">
              <span class="jv-icon">save</span> Save Changes
            </button>
          </div>
        </div>
      </div>
    </Teleport>

    <!-- ══════════════ DELETE CONFIRM ══════════════ -->
    <Teleport to="body">
      <div v-if="showDeleteConfirm" class="jv-overlay" @click.self="showDeleteConfirm = null">
        <div class="jv-modal jv-modal--sm">
          <div class="jv-modal-header">
            <h2 class="jv-modal-title">Delete Job</h2>
            <button class="jv-modal-close" @click="showDeleteConfirm = null">
              <span class="jv-icon">close</span>
            </button>
          </div>
          <div class="jv-modal-body">
            <p class="jv-confirm-text">
              Are you sure you want to delete
              <strong>{{ showDeleteConfirm?.title }}</strong>?
              This action cannot be undone.
            </p>
          </div>
          <div class="jv-modal-footer">
            <button class="jv-btn-ghost" @click="showDeleteConfirm = null">Cancel</button>
            <button
              class="jv-btn-danger"
              :disabled="deletingJobId === showDeleteConfirm?._id"
              @click="deleteJob(showDeleteConfirm)"
            >
              <span class="jv-icon">delete</span>
              {{ deletingJobId === showDeleteConfirm?._id ? 'Deleting…' : 'Delete Job' }}
            </button>
          </div>
        </div>
      </div>
    </Teleport>

  </div>
</template>

<style scoped>
/* ═══════════════════════════════════════════════════════
   Design Tokens — The Intelligent Curator
═══════════════════════════════════════════════════════ */
.jv-root {
  --primary:             #00236f;
  --primary-container:   #1e3a8a;
  --on-primary:          #ffffff;
  --on-primary-container:#90a8ff;
  --secondary:           #555d7e;
  --surface:             #faf8ff;
  --surface-container-lowest: #ffffff;
  --surface-container-low:    #f4f3fa;
  --surface-container:        #eeedf4;
  --surface-container-high:   #e9e7ef;
  --surface-container-highest:#e3e1e9;
  --on-surface:          #1a1b21;
  --on-surface-variant:  #444651;
  --outline-variant:     rgba(197,197,211,0.25);
  --tertiary-fixed:      #6ffbbe;
  --tertiary-fixed-dim:  #4edea3;
  --tertiary:            #00311f;
  --on-tertiary-fixed:   #002113;
  --emerald:             #10b981;
  --error:               #ba1a1a;
  --shadow-primary:      rgba(0,35,111,0.06);

  font-family: 'Inter', system-ui, sans-serif;
  background: var(--surface);
  color: var(--on-surface);
  min-height: 100vh;
  padding: 2rem 2.5rem;
  box-sizing: border-box;
}

.jv-action-btn--delete {
  border: 1px solid red !important;
}

/* Material icon utility */
.jv-icon {
  font-family: 'Material Symbols Outlined', sans-serif;
  font-variation-settings: 'FILL' 0, 'wght' 400, 'GRAD' 0, 'opsz' 24;
  font-size: 20px;
  line-height: 1;
  display: inline-block;
  vertical-align: middle;
}
.jv-icon--sm  { font-size: 15px; color: var(--on-surface-variant); }
.jv-icon--emerald { color: var(--emerald); }
.jv-spin { animation: spin .8s linear infinite; }
@keyframes spin { to { transform: rotate(360deg); } }

/* ═══ HEADER ══════════════════════════════════════ */
.jv-header {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 1.5rem;
  flex-wrap: wrap;
  margin-bottom: 2.5rem;
}

.jv-page-title {
  font-size: 2.2rem;
  font-weight: 800;
  letter-spacing: -0.02em;
  color: var(--on-surface);
  margin: 0 0 0.3rem;
  line-height: 1.1;
}

.jv-page-sub {
  font-size: 0.875rem;
  color: var(--on-surface-variant);
  margin: 0;
}

.jv-header-actions {
  display: flex;
  align-items: center;
  gap: 0.75rem;
  flex-wrap: wrap;
}

/* Filter Tabs */
.jv-filter-tabs {
  display: flex;
  background: var(--surface-container-low);
  border-radius: 999px;
  padding: 3px;
  gap: 2px;
}

.jv-tab {
  padding: 0.4rem 1.1rem;
  border-radius: 999px;
  font-size: 0.8rem;
  font-weight: 600;
  border: none;
  background: transparent;
  color: var(--on-surface-variant);
  cursor: pointer;
  transition: all 0.18s ease;
}

.jv-tab--active {
  background: var(--surface-container-lowest);
  color: var(--primary);
  box-shadow: 0 1px 4px var(--shadow-primary);
}

/* Buttons */
.jv-btn-primary {
  display: inline-flex;
  align-items: center;
  gap: 0.4rem;
  padding: 0.65rem 1.4rem;
  border-radius: 0.5rem;
  background: linear-gradient(135deg, var(--primary) 0%, var(--primary-container) 100%);
  color: var(--on-primary);
  font-size: 0.85rem;
  font-weight: 700;
  border: none;
  cursor: pointer;
  box-shadow: 0 4px 14px rgba(0,35,111,0.25);
  transition: box-shadow 0.2s, transform 0.15s;
  letter-spacing: 0.01em;
}
.jv-btn-primary:hover { box-shadow: 0 6px 20px rgba(0,35,111,0.35); transform: translateY(-1px); }
.jv-btn-primary:disabled { opacity: 0.5; cursor: not-allowed; transform: none; }

.jv-btn-icon {
  display: inline-flex;
  align-items: center;
  gap: 0.35rem;
  padding: 0.6rem 1rem;
  border-radius: 0.5rem;
  border: none;
  background: var(--surface-container-lowest);
  color: var(--on-surface-variant);
  font-size: 0.8rem;
  font-weight: 600;
  cursor: pointer;
  box-shadow: 0 1px 4px var(--shadow-primary);
  transition: background 0.15s;
}
.jv-btn-icon:hover { background: var(--surface-container-low); }

.jv-btn-ghost {
  padding: 0.6rem 1.2rem;
  border-radius: 0.5rem;
  border: none;
  background: transparent;
  color: var(--on-surface-variant);
  font-size: 0.85rem;
  font-weight: 600;
  cursor: pointer;
  transition: background 0.15s;
}
.jv-btn-ghost:hover { background: var(--surface-container); }

.jv-btn-danger {
  display: inline-flex;
  align-items: center;
  gap: 0.4rem;
  padding: 0.65rem 1.3rem;
  border-radius: 0.5rem;
  background: var(--error);
  color: #fff;
  font-size: 0.85rem;
  font-weight: 700;
  border: none;
  cursor: pointer;
  transition: opacity 0.15s;
}
.jv-btn-danger:disabled { opacity: 0.6; cursor: not-allowed; }

.jv-btn-insight {
  width: 100%;
  padding: 0.75rem;
  border-radius: 0.5rem;
  background: linear-gradient(135deg, var(--primary) 0%, var(--primary-container) 100%);
  color: #fff;
  font-size: 0.7rem;
  font-weight: 800;
  letter-spacing: 0.1em;
  text-transform: uppercase;
  border: none;
  cursor: pointer;
  transition: box-shadow 0.2s;
  box-shadow: 0 4px 14px rgba(0,35,111,0.25);
}
.jv-btn-insight:hover { box-shadow: 0 6px 20px rgba(0,35,111,0.35); }

/* ═══ CONTENT GRID ═══════════════════════════════ */
.jv-content-grid {
  display: grid;
  grid-template-columns: 1fr 280px;
  gap: 1.5rem;
  align-items: start;
}

@media (max-width: 1100px) {
  .jv-content-grid { grid-template-columns: 1fr; }
  .jv-sidebar { display: grid; grid-template-columns: 1fr 1fr; gap: 1rem; }
}

/* ═══ TABLE ══════════════════════════════════════ */
.jv-table-wrap {
  background: var(--surface-container-lowest);
  border-radius: 1.25rem;
  overflow-x: auto;
  box-shadow: 0 20px 40px var(--shadow-primary);
  scrollbar-width: thin;
}

.jv-table {
  width: 100%;
  border-collapse: collapse;
  min-width: 900px;
}

.jv-table thead tr {
  background: var(--surface-container-low);
}

.jv-table th {
  padding: 0.9rem 1.25rem;
  text-align: left;
  font-size: 0.65rem;
  font-weight: 800;
  letter-spacing: 0.08em;
  text-transform: uppercase;
  color: var(--on-surface-variant);
}

.jv-table th.text-center { text-align: center; }
.jv-table th.text-right  { text-align: right; }

.jv-td {
  padding: 1.1rem 1.25rem;
  font-size: 0.85rem;
  vertical-align: middle;
}
.jv-td.text-center { text-align: center; }
.jv-td.text-right  { text-align: right; }

.jv-row {
  transition: background 0.15s;
}
.jv-row:hover { background: rgba(244,243,250,0.6); }
.jv-row--closed { opacity: 0.65; }

/* No divider lines — whitespace only */
.jv-row + .jv-row .jv-td {
  padding-top: 1.1rem;
}

/* Job Identity */
.jv-job-identity {
  display: flex;
  align-items: center;
  gap: 0.875rem;
}

.jv-avatar {
  width: 40px; height: 40px;
  border-radius: 10px;
  display: flex; align-items: center; justify-content: center;
  font-size: 0.7rem;
  font-weight: 800;
  flex-shrink: 0;
}

.jv-job-title {
  font-weight: 700;
  color: var(--on-surface);
  margin: 0 0 2px;
  font-size: 0.88rem;
  transition: color 0.15s;
}
.jv-row:hover .jv-job-title { color: var(--primary); }

.jv-job-company {
  font-size: 0.72rem;
  color: var(--on-surface-variant);
  margin: 0;
}

/* Meta */
.jv-meta {
  display: inline-flex;
  align-items: center;
  gap: 0.25rem;
  color: var(--on-surface-variant);
  font-size: 0.82rem;
  font-weight: 500;
}

/* Pill */
.jv-pill {
  display: inline-block;
  padding: 0.25rem 0.75rem;
  border-radius: 999px;
  background: var(--surface-container);
  color: var(--on-surface-variant);
  font-size: 0.65rem;
  font-weight: 800;
  letter-spacing: 0.06em;
  text-transform: uppercase;
}

/* Applicant count */
.jv-applicant-count { display: flex; flex-direction: column; align-items: center; }
.jv-count-num { font-size: 0.88rem; font-weight: 700; color: var(--primary); }

/* Status */
.jv-status {
  display: inline-flex;
  align-items: center;
  gap: 0.4rem;
  font-size: 0.82rem;
  font-weight: 600;
}
.jv-status-dot {
  width: 8px; height: 8px;
  border-radius: 50%;
  flex-shrink: 0;
}
.status-active .jv-status-dot { background: var(--emerald); box-shadow: 0 0 0 3px rgba(16,185,129,0.2); }
.status-active { color: #059669; }
.status-closed .jv-status-dot { background: #94a3b8; }
.status-closed { color: #94a3b8; }
.status-draft .jv-status-dot  { background: #f59e0b; }
.status-draft  { color: #d97706; }

.jv-date { color: var(--on-surface-variant); font-size: 0.78rem; white-space: nowrap; }

/* Action Buttons */
.jv-actions {
  display: flex;
  align-items: center;
  justify-content: flex-end;
  gap: 0.35rem;
  min-width: 120px;
}

.jv-action-btn {
  width: 34px; height: 34px;
  border-radius: 8px;
  border: none;
  background: transparent;
  display: inline-flex; align-items: center; justify-content: center;
  cursor: pointer;
  transition: background 0.15s, color 0.15s;
  color: var(--on-surface-variant);
}
.jv-action-btn .jv-icon { font-size: 18px; }
.jv-action-btn:disabled { opacity: 0.45; cursor: not-allowed; }

.jv-action-btn--screen:hover { background: rgba(0,35,111,0.08); color: var(--primary); }
.jv-action-btn--edit:hover   { background: rgba(16,185,129,0.1); color: #059669; }
.jv-action-btn--delete:hover { background: rgba(186,26,26,0.1);  color: var(--error); }

/* Empty */
.jv-empty { padding: 3rem; text-align: center; color: var(--on-surface-variant); font-size: 0.875rem; }

/* Avatar token colors */
.bg-primary-container { background: #dce1ff; }
.text-on-primary-container { color: #00236f; }
.bg-tertiary-fixed-dim { background: #4edea3; }
.text-tertiary { color: #00311f; }
.bg-secondary-fixed { background: #dce1ff; }
.text-on-secondary-fixed { color: #111a37; }
.bg-surface-container-highest { background: #e3e1e9; }
.text-on-surface-variant { color: #444651; }

/* ═══ PAGINATION ═════════════════════════════════ */
.jv-pagination {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 1.25rem 1.5rem;
  background: var(--surface-container-low);
  flex-wrap: wrap;
  gap: 0.75rem;
}

.jv-page-info {
  font-size: 0.75rem;
  color: var(--on-surface-variant);
  font-weight: 500;
  margin: 0;
}

.jv-page-btns { display: flex; gap: 0.35rem; align-items: center; }

.jv-page-btn {
  width: 36px; height: 36px;
  border-radius: 10px;
  border: none;
  background: var(--surface-container-lowest);
  color: var(--on-surface-variant);
  font-size: 0.78rem;
  font-weight: 700;
  cursor: pointer;
  display: flex; align-items: center; justify-content: center;
  box-shadow: 0 1px 3px var(--shadow-primary);
  transition: all 0.15s;
}
.jv-page-btn:hover:not(:disabled) { background: var(--surface-container); color: var(--primary); }
.jv-page-btn--active { background: var(--primary); color: #fff; box-shadow: 0 4px 10px rgba(0,35,111,0.25); }
.jv-page-btn:disabled { opacity: 0.35; cursor: not-allowed; }

/* ═══ SIDEBAR ════════════════════════════════════ */
.jv-sidebar { display: flex; flex-direction: column; gap: 1.25rem; }

/* Glass AI Insight Card */
.jv-glass-card {
  position: relative;
  background: rgba(255,255,255,0.72);
  backdrop-filter: blur(12px);
  -webkit-backdrop-filter: blur(12px);
  border-radius: 1.5rem;
  padding: 1.5rem;
  box-shadow: 0 20px 40px var(--shadow-primary);
  overflow: hidden;
  border: 1px solid rgba(197,197,211,0.2);
}

.jv-glass-orb {
  position: absolute;
  top: -1rem; right: -1rem;
  width: 80px; height: 80px;
  border-radius: 50%;
  background: var(--tertiary-fixed);
  filter: blur(28px);
  opacity: 0.25;
  pointer-events: none;
}

.jv-insight-header {
  display: flex;
  align-items: center;
  gap: 0.5rem;
  margin-bottom: 1rem;
}

.jv-label-caps {
  font-size: 0.65rem;
  font-weight: 800;
  letter-spacing: 0.12em;
  text-transform: uppercase;
  color: var(--on-surface-variant);
}

.jv-insight-text {
  font-size: 0.82rem;
  font-weight: 500;
  color: var(--primary-container);
  line-height: 1.6;
  margin: 0 0 1.25rem;
}

/* Pipeline Health Card */
.jv-health-card {
  background: var(--surface-container);
  border-radius: 1.5rem;
  padding: 1.5rem;
  display: flex;
  flex-direction: column;
  gap: 1.1rem;
}

.jv-metric { display: flex; flex-direction: column; gap: 0.45rem; }

.jv-metric-label {
  display: flex; justify-content: space-between;
  font-size: 0.75rem; font-weight: 700;
  color: var(--on-surface);
}
.jv-metric-val--primary { color: var(--primary); }
.jv-metric-val--emerald { color: var(--emerald); }

.jv-bar {
  height: 6px;
  background: var(--surface-container-lowest);
  border-radius: 999px;
  overflow: hidden;
}
.jv-bar-fill {
  height: 100%;
  border-radius: 999px;
  transition: width 0.4s ease;
}
.jv-bar-fill--primary { background: var(--primary); }
.jv-bar-fill--emerald { background: var(--emerald); }

.jv-slots {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding-top: 0.75rem;
  border-top: 1px solid rgba(197,197,211,0.2);
}
.jv-slots-num { font-size: 1.75rem; font-weight: 900; color: var(--primary); line-height: 1; }

.jv-donut { position: relative; width: 52px; height: 52px; }
.jv-donut-svg { width: 100%; height: 100%; }
.jv-donut-label {
  position: absolute; inset: 0;
  display: flex; align-items: center; justify-content: center;
  font-size: 0.6rem; font-weight: 900; color: var(--primary);
}

/* ═══ MODALS ═════════════════════════════════════ */
.jv-overlay {
  position: fixed; inset: 0; z-index: 9999;
  background: rgba(26,27,33,0.45);
  backdrop-filter: blur(4px);
  display: flex; align-items: center; justify-content: center;
  padding: 1.5rem;
}

.jv-modal {
  background: var(--surface-container-lowest);
  border-radius: 1.25rem;
  width: 100%;
  max-width: 640px;
  max-height: 90vh;
  display: flex;
  flex-direction: column;
  box-shadow: 0 24px 56px rgba(0,35,111,0.18);
  overflow: hidden;
}

.jv-modal--sm { max-width: 420px; }

.jv-modal-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 1.4rem 1.75rem 1rem;
  flex-shrink: 0;
}

.jv-modal-title {
  font-size: 1.1rem;
  font-weight: 800;
  letter-spacing: -0.01em;
  color: var(--on-surface);
  margin: 0;
}

.jv-modal-close {
  width: 34px; height: 34px;
  border-radius: 8px;
  border: none;
  background: var(--surface-container-low);
  color: var(--on-surface-variant);
  cursor: pointer;
  display: flex; align-items: center; justify-content: center;
  transition: background 0.15s;
}
.jv-modal-close:hover { background: var(--surface-container); }

.jv-modal-body {
  padding: 0.5rem 1.75rem 1rem;
  overflow-y: auto;
  flex: 1;
}

.jv-modal-footer {
  display: flex;
  align-items: center;
  justify-content: flex-end;
  gap: 0.75rem;
  padding: 1rem 1.75rem 1.4rem;
  flex-shrink: 0;
  background: var(--surface-container-low);
}

/* Form */
.jv-form-grid {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 1rem;
}

.jv-field {
  display: flex;
  flex-direction: column;
  gap: 0.35rem;
}

.jv-field--full { grid-column: 1 / -1; }

.jv-field label {
  font-size: 0.72rem;
  font-weight: 700;
  letter-spacing: 0.04em;
  text-transform: uppercase;
  color: var(--on-surface-variant);
}

.jv-field input,
.jv-field select,
.jv-field textarea {
  background: transparent;
  border: none;
  border-bottom: 1.5px solid rgba(197,197,211,0.5);
  border-radius: 0;
  padding: 0.55rem 0;
  font-size: 0.875rem;
  font-family: inherit;
  color: var(--on-surface);
  outline: none;
  transition: border-color 0.2s;
  width: 100%;
  box-sizing: border-box;
}

.jv-field input:focus,
.jv-field select:focus,
.jv-field textarea:focus {
  border-bottom-color: var(--primary);
  border-bottom-width: 2px;
}

.jv-field textarea { resize: vertical; min-height: 110px; }

.jv-confirm-text {
  font-size: 0.875rem;
  color: var(--on-surface-variant);
  line-height: 1.6;
  margin: 0;
}

.jv-error {
  margin-top: 0.75rem;
  font-size: 0.8rem;
  color: var(--error);
  font-weight: 600;
}
</style>