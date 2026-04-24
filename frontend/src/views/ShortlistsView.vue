<script setup>
import { onMounted, ref, computed } from "vue";
import { docsApi, jobsApi } from "../services/api";

const jobs = ref([]);
const selectedJobId = ref("");
const history = ref([]);
const selectedShortlist = ref(null);
const loadingShortlist = ref(false);
const visibleCount = ref(5);

const selectedJob = computed(() =>
  jobs.value.find((j) => j._id === selectedJobId.value) || null
);

const averageScore = computed(() => {
  const list = selectedShortlist.value?.shortlist || [];
  if (!list.length) return 0;
  return (list.reduce((s, e) => s + (e.matchScore || 0), 0) / list.length).toFixed(1);
});

const topSkills = computed(() => {
  const list = selectedShortlist.value?.shortlist || [];
  const freq = {};
  list.forEach((e) => {
    // Prefer structured skills from talentProfile, fall back to strengths
    const skills = e.talentProfile?.skills?.map(s => s.name) || e.strengths || [];
    skills.forEach(s => (freq[s] = (freq[s] || 0) + 1));
  });
  return Object.entries(freq)
    .sort((a, b) => b[1] - a[1])
    .slice(0, 5)
    .map(([k]) => k);
});

const visibleCandidates = computed(() =>
  (selectedShortlist.value?.shortlist || []).slice(0, visibleCount.value)
);

const hasMore = computed(() =>
  visibleCount.value < (selectedShortlist.value?.shortlist || []).length
);

async function loadJobs() {
  const { data } = await jobsApi.list("", 1, 50);
  jobs.value = data.jobs || [];
}

async function loadShortlists() {
  selectedShortlist.value = null;
  visibleCount.value = 5;
  if (!selectedJobId.value) { history.value = []; return; }
  const { data } = await jobsApi.shortlists(selectedJobId.value);
  history.value = data.shortlists || [];
  if (history.value.length) openShortlist(history.value[0]._id);
}

async function openShortlist(shortlistId) {
  loadingShortlist.value = true;
  visibleCount.value = 5;
  try {
    const { data } = await docsApi.getShortlist(shortlistId);
    selectedShortlist.value = data.shortlist;
  } finally {
    loadingShortlist.value = false;
  }
}

function scoreColor(val) {
  if (val >= 85) return "#10b981";
  if (val >= 70) return "#f59e0b";
  return "#ef4444";
}

function scoreLabel(val) {
  if (val >= 85) return "Excellent";
  if (val >= 70) return "Good";
  return "Fair";
}

onMounted(loadJobs);
</script>

<template>
  <div class="sl-root">

    <!-- ── Page header ─────────────────────────────────────────────── -->
    <div class="sl-page-header">
      <div>
        <p class="sl-eyebrow">AI Shortlists</p>
        <h1 class="sl-hero-title">
          {{ selectedJob?.title || "Recruiter Workspace" }}
        </h1>
        <p class="sl-hero-sub" v-if="selectedShortlist">
          AI screening complete · candidates ranked based on job description alignment.
        </p>
        <p class="sl-hero-sub" v-else>Review AI-ranked candidates from screening runs.</p>
      </div>

      <div class="sl-header-actions" v-if="selectedShortlist">
        <button class="sl-btn-ghost">
          <svg width="16" height="16" fill="none" viewBox="0 0 24 24" stroke="currentColor" stroke-width="2">
            <path d="M4 16v2a2 2 0 002 2h12a2 2 0 002-2v-2M7 10l5 5 5-5M12 3v12"/>
          </svg>
          Export Shortlist
        </button>
        <button class="sl-btn-primary">
          <svg width="16" height="16" fill="none" viewBox="0 0 24 24" stroke="currentColor" stroke-width="2">
            <path d="M3 8l7.89 5.26a2 2 0 002.22 0L21 8M5 19h14a2 2 0 002-2V7a2 2 0 00-2-2H5a2 2 0 00-2 2v10a2 2 0 002 2z"/>
          </svg>
          Contact Top 3
        </button>
      </div>
    </div>

    <!-- ── Job selector + history ──────────────────────────────────── -->
    <div class="sl-selector-row">
      <div class="sl-select-wrap">
        <svg class="sl-select-icon" width="16" height="16" fill="none" viewBox="0 0 24 24" stroke="currentColor" stroke-width="2">
          <rect x="2" y="7" width="20" height="14" rx="2"/><path d="M16 3H8a2 2 0 00-2 2v2h12V5a2 2 0 00-2-2z"/>
        </svg>
        <select v-model="selectedJobId" class="sl-select" @change="loadShortlists">
          <option value="">Select a job position…</option>
          <option v-for="job in jobs" :key="job._id" :value="job._id">{{ job.title }}</option>
        </select>
      </div>

      <div class="sl-history-chips" v-if="history.length > 1">
        <button
          v-for="item in history"
          :key="item._id"
          class="sl-history-chip"
          :class="{ active: selectedShortlist?._id === item._id }"
          @click="openShortlist(item._id)"
        >
          {{ new Date(item.evaluatedAt).toLocaleDateString("en-US", { month: "short", day: "numeric" }) }}
          · Top {{ item.topN }}/{{ item.totalCandidates }}
        </button>
      </div>
    </div>

    <!-- ── Loading state ───────────────────────────────────────────── -->
    <div class="sl-loading" v-if="loadingShortlist">
      <div class="sl-spinner"></div>
      <p>Fetching shortlist…</p>
    </div>

    <!-- ── Empty state ─────────────────────────────────────────────── -->
    <div class="sl-empty" v-else-if="!selectedShortlist && selectedJobId && !history.length">
      <svg width="40" height="40" fill="none" viewBox="0 0 24 24" stroke="#c5c5d3" stroke-width="1.5">
        <path d="M9 5H7a2 2 0 00-2 2v12a2 2 0 002 2h10a2 2 0 002-2V7a2 2 0 00-2-2h-2M9 5a2 2 0 002 2h2a2 2 0 002-2M9 5a2 2 0 012-2h2a2 2 0 012 2"/>
      </svg>
      <p>No shortlists found for this job. Run a bulk analysis to generate one.</p>
    </div>

    <template v-else-if="selectedShortlist">

      <!-- ── Stats bar ─────────────────────────────────────────────── -->
      <div class="sl-stats-row">
        <div class="sl-stat-card sl-stat-main">
          <div class="sl-stat-badge">AI RANKED</div>
          <p class="sl-stat-label">Average Match</p>
          <p class="sl-stat-big">{{ averageScore }}<span class="sl-stat-unit">%</span></p>
          <p class="sl-stat-meta">
            {{ selectedShortlist.totalCandidates }} Total Applicants ·
            Showing top {{ selectedShortlist.topN }}
          </p>
          <div class="sl-top-skills" v-if="topSkills.length">
            <span v-for="s in topSkills" :key="s" class="sl-skill-tag">{{ s }}</span>
          </div>
        </div>

        <div class="sl-stat-card sl-stat-insights">
          <p class="sl-insights-label">
            <svg width="13" height="13" viewBox="0 0 24 24" fill="currentColor">
              <path d="M12 2a10 10 0 100 20A10 10 0 0012 2zm1 15h-2v-6h2v6zm0-8h-2V7h2v2z"/>
            </svg>
            AI INSIGHTS
          </p>
          <p class="sl-insights-text">{{ selectedShortlist.evaluationSummary || "Analysis complete. Review ranked candidates below." }}</p>
          <div class="sl-insights-footer">
            <span class="sl-high-prob">🎯 {{ Math.min(3, selectedShortlist.shortlist.filter(e => e.matchScore >= 85).length) }} High-Probability Hires</span>
            <span class="sl-eval-date">
              {{ new Date(selectedShortlist.evaluatedAt).toLocaleDateString("en-US", { month: "short", day: "numeric", year: "numeric" }) }}
            </span>
          </div>
        </div>
      </div>

      <!-- ── Candidate list ────────────────────────────────────────── -->
      <div class="sl-candidates">

        <template v-for="(entry, idx) in visibleCandidates" :key="entry.rank + entry.docId">

          <!-- Top 2: Expanded card -->
          <div v-if="idx < 2" class="sl-card sl-card-expanded">
            <div class="sl-card-left">
              <span class="sl-rank-num">{{ String(entry.rank).padStart(2, "0") }}</span>
              <div class="sl-score-badge" :style="{ background: scoreColor(entry.matchScore) }">
                {{ entry.matchScore }}%
              </div>
            </div>

            <div class="sl-card-body">
              <div class="sl-card-header">
                <div>
                  <h5 class="sl-cand-name">{{ entry.candidateName || "Candidate #" + entry.rank }}</h5>
                  <!-- Structured basicInfo from talentProfile -->
                  <p class="sl-cand-headline" v-if="entry.talentProfile?.basicInfo?.headline">
                    {{ entry.talentProfile.basicInfo.headline }}
                  </p>
                  <p class="sl-cand-meta">
                    <span v-if="entry.talentProfile?.basicInfo?.location">
                      📍 {{ entry.talentProfile.basicInfo.location }} ·
                    </span>
                    {{ entry.finalRecommendation || scoreLabel(entry.matchScore) + " match" }}
                  </p>
                  <div class="sl-avail-row" v-if="entry.talentProfile?.availability?.status">
                    <span class="sl-avail-badge">
                      {{ entry.talentProfile.availability.status }}
                      <span v-if="entry.talentProfile.availability.type"> · {{ entry.talentProfile.availability.type }}</span>
                    </span>
                    <span class="sl-social-links" v-if="entry.talentProfile?.socialLinks">
                      <a v-if="entry.talentProfile.socialLinks.linkedin" :href="entry.talentProfile.socialLinks.linkedin" target="_blank" rel="noopener" class="sl-social-link">LinkedIn</a>
                      <a v-if="entry.talentProfile.socialLinks.github"   :href="entry.talentProfile.socialLinks.github"   target="_blank" rel="noopener" class="sl-social-link">GitHub</a>
                      <a v-if="entry.talentProfile.socialLinks.portfolio" :href="entry.talentProfile.socialLinks.portfolio" target="_blank" rel="noopener" class="sl-social-link">Portfolio</a>
                    </span>
                  </div>
                </div>
                <div class="sl-card-actions">
                  <button class="sl-btn-outline">View Full Profile</button>
                  <button class="sl-btn-icon" title="Save candidate">
                    <svg width="16" height="16" fill="none" viewBox="0 0 24 24" stroke="currentColor" stroke-width="2">
                      <path d="M20.84 4.61a5.5 5.5 0 00-7.78 0L12 5.67l-1.06-1.06a5.5 5.5 0 00-7.78 7.78l1.06 1.06L12 21.23l7.78-7.78 1.06-1.06a5.5 5.5 0 000-7.78z"/>
                    </svg>
                  </button>
                </div>
              </div>

              <!-- Three-col info grid -->
              <div class="sl-info-grid">
                <div class="sl-info-col">
                  <h6 class="sl-col-label">Skills</h6>
                  <!-- Prefer structured talentProfile.skills; fall back to strengths -->
                  <div class="sl-chips" v-if="entry.talentProfile?.skills?.length">
                    <span
                      class="sl-chip sl-chip-skill"
                      v-for="sk in entry.talentProfile.skills.slice(0, 6)"
                      :key="sk.name"
                      :title="sk.yearsOfExperience ? sk.yearsOfExperience + ' yrs experience' : ''"
                    >
                      {{ sk.name }}
                      <span class="sl-skill-level">{{ sk.level?.charAt(0) }}</span>
                    </span>
                  </div>
                  <div class="sl-chips" v-else>
                    <span class="sl-chip sl-chip-strength" v-for="s in entry.strengths" :key="s">{{ s }}</span>
                  </div>
                </div>

                <div class="sl-info-col">
                  <h6 class="sl-col-label">Potential Gaps</h6>
                  <div class="sl-chips">
                    <span class="sl-chip sl-chip-gap" v-for="g in entry.gaps" :key="g">{{ g }}</span>
                    <span v-if="!entry.gaps?.length" class="sl-chip sl-chip-none">None identified</span>
                  </div>
                </div>

                <div class="sl-info-col">
                  <h6 class="sl-col-label">AI Recommendation</h6>
                  <p class="sl-reasoning">{{ entry.reasoning }}</p>
                </div>
              </div>

              <!-- Score breakdown bars -->
              <div class="sl-breakdown" v-if="entry.scoreBreakdown">
                <h6 class="sl-col-label" style="margin-bottom:10px">Score Breakdown</h6>
                <div class="sl-bars">
                  <div class="sl-bar-row" v-for="[key, label] in [
                    ['skillsMatch','Skills Match'],
                    ['experience','Experience'],
                    ['education','Education'],
                    ['roleRelevance','Role Fit'],
                    ['communication','Communication']
                  ]" :key="key">
                    <span class="sl-bar-label">{{ label }}</span>
                    <div class="sl-bar-track">
                      <div
                        class="sl-bar-fill"
                        :style="{
                          width: (entry.scoreBreakdown[key] || 0) + '%',
                          background: scoreColor(entry.scoreBreakdown[key] || 0)
                        }"
                      ></div>
                    </div>
                    <span class="sl-bar-val">{{ entry.scoreBreakdown[key] || 0 }}</span>
                  </div>
                </div>
              </div>

              <!-- Recommendations list -->
              <div class="sl-recommendations" v-if="entry.recommendations?.length">
                <h6 class="sl-col-label" style="margin-bottom:8px">Next Steps</h6>
                <ul class="sl-rec-list">
                  <li v-for="(rec, i) in entry.recommendations" :key="i">
                    <svg width="12" height="12" viewBox="0 0 24 24" fill="#10b981">
                      <path d="M9 12l2 2 4-4m6 2a9 9 0 11-18 0 9 9 0 0118 0z"/>
                    </svg>
                    {{ rec }}
                  </li>
                </ul>
              </div>

              <!-- ── Talent Profile detail (experience, education, certs) ─── -->
              <div class="sl-tp-section" v-if="entry.talentProfile">

                <!-- Experience -->
                <div v-if="entry.talentProfile.experience?.length">
                  <h6 class="sl-col-label" style="margin-bottom:8px">Experience</h6>
                  <div class="sl-exp-list">
                    <div class="sl-exp-item" v-for="ex in entry.talentProfile.experience.slice(0, 3)" :key="ex.company + ex.role">
                      <div class="sl-exp-dot" :class="{ 'sl-exp-dot-current': ex.isCurrent }"></div>
                      <div class="sl-exp-body">
                        <span class="sl-exp-role">{{ ex.role }}</span>
                        <span class="sl-exp-co">{{ ex.company }}</span>
                        <span class="sl-exp-dates">{{ ex.startDate }} – {{ ex.endDate || 'Present' }}</span>
                        <div class="sl-exp-techs" v-if="ex.technologies?.length">
                          <span class="sl-tech-tag" v-for="t in ex.technologies.slice(0,4)" :key="t">{{ t }}</span>
                        </div>
                      </div>
                    </div>
                  </div>
                </div>

                <!-- Education + Certifications side by side -->
                <div class="sl-tp-edu-cert" v-if="entry.talentProfile.education?.length || entry.talentProfile.certifications?.length">
                  <div v-if="entry.talentProfile.education?.length">
                    <h6 class="sl-col-label" style="margin-bottom:6px">Education</h6>
                    <div class="sl-exp-list">
                      <div class="sl-exp-item" v-for="ed in entry.talentProfile.education" :key="ed.institution">
                        <div class="sl-exp-dot"></div>
                        <div class="sl-exp-body">
                          <span class="sl-exp-role">{{ ed.degree }}<span v-if="ed.fieldOfStudy"> · {{ ed.fieldOfStudy }}</span></span>
                          <span class="sl-exp-co">{{ ed.institution }}</span>
                          <span class="sl-exp-dates" v-if="ed.endYear">{{ ed.endYear }}</span>
                        </div>
                      </div>
                    </div>
                  </div>
                  <div v-if="entry.talentProfile.certifications?.length">
                    <h6 class="sl-col-label" style="margin-bottom:6px">Certifications</h6>
                    <div class="sl-chips">
                      <span class="sl-chip sl-chip-cert" v-for="c in entry.talentProfile.certifications" :key="c.name">
                        {{ c.name }}<span v-if="c.issuer" style="opacity:.65"> · {{ c.issuer }}</span>
                      </span>
                    </div>
                  </div>
                </div>

              </div>
            </div>
          </div>

          <!-- Rank 3+: Compact card -->
          <div v-else class="sl-card sl-card-compact">
            <span class="sl-rank-compact">{{ String(entry.rank).padStart(2, "0") }}</span>

            <div class="sl-cand-avatar">
              {{ (entry.candidateName || "?").split(" ").map(n => n[0]).slice(0, 2).join("") }}
            </div>

            <div class="sl-compact-info">
              <h5 class="sl-cand-name-sm">{{ entry.candidateName || "Candidate #" + entry.rank }}</h5>
              <p class="sl-cand-meta-sm">
                <span v-if="entry.talentProfile?.basicInfo?.location">📍 {{ entry.talentProfile.basicInfo.location }} · </span>
                {{ entry.finalRecommendation || scoreLabel(entry.matchScore) + " match" }}
              </p>
              <p class="sl-cand-headline-sm" v-if="entry.talentProfile?.basicInfo?.headline">
                {{ entry.talentProfile.basicInfo.headline }}
              </p>
            </div>

            <div class="sl-compact-chips">
              <!-- Show structured skills if available, else strengths -->
              <template v-if="entry.talentProfile?.skills?.length">
                <span class="sl-chip-xs" v-for="sk in entry.talentProfile.skills.slice(0, 3)" :key="sk.name">{{ sk.name }}</span>
              </template>
              <template v-else>
                <span class="sl-chip-xs" v-for="s in (entry.strengths || []).slice(0, 3)" :key="s">{{ s }}</span>
              </template>
            </div>

            <div class="sl-compact-score" :style="{ color: scoreColor(entry.matchScore) }">
              {{ entry.matchScore }}%
            </div>

            <button class="sl-btn-link">View Profile</button>
          </div>

        </template>
      </div>

      <!-- ── Load more ─────────────────────────────────────────────── -->
      <div class="sl-load-more-wrap" v-if="hasMore">
        <button class="sl-btn-load-more" @click="visibleCount += 5">
          Load Next 5 Candidates
          <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
            <path d="M6 9l6 6 6-6"/>
          </svg>
        </button>
      </div>

    </template>

  </div>
</template>

<style scoped>
/* ── Design tokens ─────────────────────────────────────────────────────────── */
:root {
  --primary:          #00236f;
  --primary-c:        #1e3a8a;
  --on-primary:       #ffffff;
  --surface:          #faf8ff;
  --surface-low:      #f4f3fa;
  --surface-c:        #eeedf4;
  --surface-ch:       #e9e7ef;
  --surface-chh:      #e3e1e9;
  --surface-lowest:   #ffffff;
  --on-surface:       #1a1b21;
  --on-surface-v:     #444651;
  --outline-v:        #c5c5d3;
  --tertiary-fixed:   #6ffbbe;
  --on-tfix:          #002113;
  --error-c:          #ffdad6;
  --on-error-c:       #93000a;
  --radius:           10px;
  --radius-lg:        16px;
  --shadow-ambient:   0 20px 40px rgba(0,35,111,0.06);
}

/* ── Root ──────────────────────────────────────────────────────────────────── */
.sl-root {
  font-family: "Inter", system-ui, sans-serif;
  color: var(--on-surface);
  max-width: 900px;
  padding: 0 0 64px;
}

/* ── Page header ───────────────────────────────────────────────────────────── */
.sl-page-header {
  display: flex;
  justify-content: space-between;
  align-items: flex-start;
  gap: 24px;
  margin-bottom: 28px;
}
.sl-eyebrow {
  font-size: 11px;
  font-weight: 700;
  letter-spacing: 0.1em;
  text-transform: uppercase;
  color: var(--on-surface-v);
  margin: 0 0 6px;
}
.sl-hero-title {
  font-size: 2rem;
  font-weight: 800;
  letter-spacing: -0.02em;
  color: var(--primary);
  margin: 0 0 6px;
  line-height: 1.15;
}
.sl-hero-sub {
  font-size: 14px;
  color: var(--on-surface-v);
  margin: 0;
  max-width: 520px;
  line-height: 1.6;
}
.sl-header-actions {
  display: flex;
  gap: 10px;
  flex-shrink: 0;
  margin-top: 4px;
}

/* ── Buttons ───────────────────────────────────────────────────────────────── */
.sl-btn-primary {
  display: flex;
  align-items: center;
  gap: 6px;
  padding: 10px 20px;
  background: linear-gradient(135deg, var(--primary), var(--primary-c));
  color: var(--on-primary);
  border: none;
  border-radius: var(--radius);
  font-size: 13px;
  font-weight: 600;
  cursor: pointer;
  transition: opacity .15s;
}
.sl-btn-primary:hover { opacity: .88; }

.sl-btn-ghost {
  display: flex;
  align-items: center;
  gap: 6px;
  padding: 10px 18px;
  background: var(--surface-lowest);
  color: var(--primary);
  border: 1px solid rgba(197,197,211,.35);
  border-radius: var(--radius);
  font-size: 13px;
  font-weight: 600;
  cursor: pointer;
  transition: background .15s;
}
.sl-btn-ghost:hover { background: var(--surface-low); }

.sl-btn-outline {
  padding: 7px 14px;
  background: var(--surface-c);
  color: var(--primary);
  border: none;
  border-radius: var(--radius);
  font-size: 12px;
  font-weight: 600;
  cursor: pointer;
  transition: background .15s;
}
.sl-btn-outline:hover { background: var(--surface-ch); }

.sl-btn-icon {
  width: 34px;
  height: 34px;
  display: flex;
  align-items: center;
  justify-content: center;
  background: var(--surface-low);
  border: none;
  border-radius: var(--radius);
  color: var(--on-surface-v);
  cursor: pointer;
  transition: color .15s, background .15s;
}
.sl-btn-icon:hover { color: #ef4444; background: #ffeaea; }

.sl-btn-link {
  background: none;
  border: none;
  color: var(--primary);
  font-size: 11px;
  font-weight: 700;
  letter-spacing: 0.08em;
  text-transform: uppercase;
  cursor: pointer;
  flex-shrink: 0;
}
.sl-btn-link:hover { text-decoration: underline; }

.sl-btn-load-more {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 12px 28px;
  background: var(--surface-low);
  color: var(--primary);
  border: none;
  border-radius: 9999px;
  font-size: 13px;
  font-weight: 700;
  cursor: pointer;
  transition: background .15s;
}
.sl-btn-load-more:hover { background: var(--surface-ch); }

/* ── Selector row ──────────────────────────────────────────────────────────── */
.sl-selector-row {
  display: flex;
  align-items: center;
  gap: 12px;
  flex-wrap: wrap;
  margin-bottom: 24px;
}
.sl-select-wrap {
  position: relative;
  display: flex;
  align-items: center;
}
.sl-select-icon {
  position: absolute;
  left: 12px;
  color: var(--on-surface-v);
  pointer-events: none;
}
.sl-select {
  appearance: none;
  padding: 10px 16px 10px 36px;
  background: var(--surface-lowest);
  border: 1px solid rgba(197,197,211,.3);
  border-radius: var(--radius);
  font-size: 13px;
  font-weight: 500;
  color: var(--on-surface);
  min-width: 240px;
  cursor: pointer;
  outline: none;
  transition: border-color .15s;
}
.sl-select:focus { border-color: var(--primary-c); }

.sl-history-chips {
  display: flex;
  gap: 6px;
  flex-wrap: wrap;
}
.sl-history-chip {
  padding: 6px 12px;
  background: var(--surface-c);
  border: none;
  border-radius: 9999px;
  font-size: 11px;
  font-weight: 600;
  color: var(--on-surface-v);
  cursor: pointer;
  transition: background .15s, color .15s;
}
.sl-history-chip:hover,
.sl-history-chip.active {
  background: var(--primary);
  color: #fff;
}

/* ── Loading / empty ───────────────────────────────────────────────────────── */
.sl-loading {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 12px;
  padding: 60px 0;
  color: var(--on-surface-v);
  font-size: 13px;
}
.sl-spinner {
  width: 28px;
  height: 28px;
  border: 3px solid var(--surface-ch);
  border-top-color: var(--primary);
  border-radius: 50%;
  animation: spin .7s linear infinite;
}
@keyframes spin { to { transform: rotate(360deg); } }

.sl-empty {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 12px;
  padding: 60px 0;
  color: var(--on-surface-v);
  font-size: 13px;
  text-align: center;
}

/* ── Stats row ─────────────────────────────────────────────────────────────── */
.sl-stats-row {
  display: grid;
  grid-template-columns: 1fr 1.1fr;
  gap: 16px;
  margin-bottom: 28px;
}
.sl-stat-card {
  border-radius: var(--radius-lg);
  padding: 24px 28px;
}
.sl-stat-main {
  background: var(--surface-lowest);
  box-shadow: var(--shadow-ambient);
}
.sl-stat-badge {
  display: inline-flex;
  align-items: center;
  padding: 3px 10px;
  background: rgba(111,251,190,.25);
  color: var(--on-tfix);
  border-radius: 9999px;
  font-size: 10px;
  font-weight: 800;
  letter-spacing: .1em;
  margin-bottom: 12px;
}
.sl-stat-label {
  font-size: 10px;
  font-weight: 700;
  letter-spacing: .1em;
  text-transform: uppercase;
  color: var(--on-surface-v);
  margin: 0 0 4px;
}
.sl-stat-big {
  font-size: 3rem;
  font-weight: 900;
  letter-spacing: -0.04em;
  color: var(--primary);
  margin: 0 0 4px;
  line-height: 1;
}
.sl-stat-unit { font-size: 1.5rem; font-weight: 700; }
.sl-stat-meta {
  font-size: 12px;
  color: var(--on-surface-v);
  margin: 0 0 16px;
}
.sl-top-skills {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
}
.sl-skill-tag {
  padding: 4px 10px;
  background: var(--surface-c);
  border-radius: var(--radius);
  font-size: 11px;
  font-weight: 600;
  color: var(--on-surface-v);
}

.sl-stat-insights {
  background: var(--primary-c);
  color: #fff;
  display: flex;
  flex-direction: column;
  justify-content: space-between;
}
.sl-insights-label {
  display: flex;
  align-items: center;
  gap: 6px;
  font-size: 10px;
  font-weight: 800;
  letter-spacing: .1em;
  text-transform: uppercase;
  opacity: .75;
  margin: 0 0 12px;
}
.sl-insights-text {
  font-size: 13.5px;
  font-style: italic;
  line-height: 1.65;
  opacity: .95;
  flex: 1;
  margin: 0;
}
.sl-insights-footer {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-top: 16px;
  gap: 8px;
  flex-wrap: wrap;
}
.sl-high-prob {
  font-size: 11px;
  font-weight: 600;
  opacity: .85;
}
.sl-eval-date {
  font-size: 10px;
  opacity: .55;
  font-weight: 500;
}

/* ── Candidates list ───────────────────────────────────────────────────────── */
.sl-candidates {
  display: flex;
  flex-direction: column;
  gap: 0;
}

/* Expanded card (top 2) */
.sl-card {
  background: var(--surface-lowest);
  border-radius: var(--radius-lg);
  margin-bottom: 16px;
  transition: box-shadow .2s;
}
.sl-card:hover { box-shadow: var(--shadow-ambient); }

.sl-card-expanded {
  padding: 28px 28px 24px;
  display: flex;
  gap: 24px;
}
.sl-card-left {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 12px;
  flex-shrink: 0;
  width: 56px;
}
.sl-rank-num {
  font-size: 2.2rem;
  font-weight: 900;
  letter-spacing: -0.03em;
  color: var(--outline-v);
  line-height: 1;
  transition: color .2s;
}
.sl-card:hover .sl-rank-num { color: var(--primary); }

.sl-score-badge {
  width: 48px;
  height: 48px;
  border-radius: 10px;
  display: flex;
  align-items: center;
  justify-content: center;
  color: #fff;
  font-size: 13px;
  font-weight: 800;
  box-shadow: 0 4px 12px rgba(0,0,0,.15);
}

.sl-card-body { flex: 1; min-width: 0; }
.sl-card-header {
  display: flex;
  justify-content: space-between;
  align-items: flex-start;
  gap: 12px;
  margin-bottom: 20px;
}
.sl-cand-name {
  font-size: 1.4rem;
  font-weight: 800;
  letter-spacing: -0.02em;
  color: var(--primary);
  margin: 0 0 4px;
}
.sl-cand-meta {
  font-size: 12.5px;
  color: var(--on-surface-v);
  margin: 0;
}
.sl-card-actions { display: flex; gap: 8px; align-items: center; flex-shrink: 0; }

/* Info grid (3 cols) */
.sl-info-grid {
  display: grid;
  grid-template-columns: 1fr 1fr 1.2fr;
  gap: 20px;
  margin-bottom: 20px;
}
.sl-info-col {}
.sl-col-label {
  font-size: 9.5px;
  font-weight: 800;
  letter-spacing: .12em;
  text-transform: uppercase;
  color: var(--outline-v);
  margin: 0 0 10px;
}
.sl-chips { display: flex; flex-wrap: wrap; gap: 5px; }
.sl-chip {
  padding: 4px 9px;
  border-radius: 5px;
  font-size: 10px;
  font-weight: 800;
  letter-spacing: .04em;
}
.sl-chip-strength { background: rgba(111,251,190,.28); color: var(--on-tfix); }
.sl-chip-gap      { background: rgba(255,218,214,.55); color: var(--on-error-c); }
.sl-chip-none     { background: var(--surface-c); color: var(--on-surface-v); }

.sl-reasoning {
  font-size: 12px;
  color: var(--on-surface-v);
  line-height: 1.6;
  margin: 0;
}

/* Score breakdown bars */
.sl-breakdown {
  background: var(--surface-low);
  border-radius: var(--radius);
  padding: 14px 16px;
  margin-bottom: 16px;
}
.sl-bars { display: flex; flex-direction: column; gap: 8px; }
.sl-bar-row {
  display: grid;
  grid-template-columns: 100px 1fr 30px;
  align-items: center;
  gap: 10px;
}
.sl-bar-label {
  font-size: 11px;
  font-weight: 600;
  color: var(--on-surface-v);
}
.sl-bar-track {
  height: 6px;
  background: var(--surface-ch);
  border-radius: 9999px;
  overflow: hidden;
}
.sl-bar-fill {
  height: 100%;
  border-radius: 9999px;
  transition: width .6s ease;
}
.sl-bar-val {
  font-size: 11px;
  font-weight: 700;
  color: var(--on-surface-v);
  text-align: right;
}

/* Recommendations */
.sl-recommendations {
  border-top: 1px solid rgba(197,197,211,.2);
  padding-top: 14px;
}
.sl-rec-list {
  list-style: none;
  padding: 0;
  margin: 0;
  display: flex;
  flex-direction: column;
  gap: 5px;
}
.sl-rec-list li {
  display: flex;
  align-items: flex-start;
  gap: 7px;
  font-size: 12px;
  color: var(--on-surface-v);
  line-height: 1.5;
}
.sl-rec-list svg { flex-shrink: 0; margin-top: 2px; }

/* Compact card (rank 3+) */
.sl-card-compact {
  display: flex;
  align-items: center;
  gap: 16px;
  padding: 16px 20px;
  background: rgba(255,255,255,.5);
  backdrop-filter: blur(8px);
  border: 1px solid rgba(255,255,255,.25);
}
.sl-card-compact:hover { background: var(--surface-lowest); }

.sl-rank-compact {
  font-size: 1.3rem;
  font-weight: 900;
  color: rgba(197,197,211,.6);
  width: 32px;
  flex-shrink: 0;
}
.sl-cand-avatar {
  width: 40px;
  height: 40px;
  border-radius: 50%;
  background: var(--surface-c);
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 13px;
  font-weight: 800;
  color: var(--primary);
  flex-shrink: 0;
}
.sl-compact-info { flex: 1; min-width: 0; }
.sl-cand-name-sm {
  font-size: 14px;
  font-weight: 700;
  color: var(--primary);
  margin: 0 0 2px;
}
.sl-cand-meta-sm {
  font-size: 11px;
  color: var(--on-surface-v);
  margin: 0;
}
.sl-compact-chips {
  display: flex;
  gap: 4px;
  flex-wrap: wrap;
}
.sl-chip-xs {
  padding: 3px 7px;
  background: rgba(111,251,190,.18);
  color: var(--on-tfix);
  border-radius: 4px;
  font-size: 9px;
  font-weight: 800;
  letter-spacing: .04em;
}
.sl-compact-score {
  font-size: 14px;
  font-weight: 800;
  min-width: 40px;
  text-align: right;
  flex-shrink: 0;
}

/* ── Load more ─────────────────────────────────────────────────────────────── */
.sl-load-more-wrap {
  display: flex;
  justify-content: center;
  margin-top: 24px;
}

/* ── Talent profile extras ─────────────────────────────────────────────────── */
.sl-cand-headline {
  font-size: 12px;
  font-style: italic;
  color: var(--primary-c);
  margin: 2px 0 4px;
}
.sl-avail-row {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
  margin-top: 6px;
}
.sl-avail-badge {
  display: inline-flex;
  align-items: center;
  padding: 2px 8px;
  background: rgba(111,251,190,.2);
  color: var(--on-tfix);
  border-radius: 9999px;
  font-size: 9.5px;
  font-weight: 800;
  letter-spacing: .06em;
  text-transform: uppercase;
}
.sl-social-links { display: flex; gap: 5px; }
.sl-social-link {
  font-size: 10px;
  font-weight: 700;
  color: var(--primary-c);
  text-decoration: none;
  padding: 2px 7px;
  background: var(--surface-c);
  border-radius: 4px;
  transition: background .15s;
}
.sl-social-link:hover { background: var(--surface-ch); }

/* Skill chip with level initial badge */
.sl-chip-skill {
  background: rgba(30,58,138,.1);
  color: var(--primary);
  display: inline-flex;
  align-items: center;
  gap: 3px;
}
.sl-skill-level {
  font-size: 8px;
  font-weight: 900;
  background: rgba(30,58,138,.15);
  border-radius: 2px;
  padding: 0 3px;
}
.sl-chip-cert {
  background: rgba(245,158,11,.12);
  color: #92400e;
}

/* Talent profile section in expanded card */
.sl-tp-section {
  border-top: 1px solid rgba(197,197,211,.2);
  padding-top: 16px;
  display: flex;
  flex-direction: column;
  gap: 14px;
}
.sl-tp-edu-cert {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 16px;
}
.sl-exp-list { display: flex; flex-direction: column; gap: 8px; }
.sl-exp-item { display: flex; align-items: flex-start; gap: 10px; }
.sl-exp-dot {
  width: 8px;
  height: 8px;
  border-radius: 50%;
  background: var(--outline-v);
  flex-shrink: 0;
  margin-top: 4px;
}
.sl-exp-dot-current { background: #10b981; box-shadow: 0 0 0 3px rgba(16,185,129,.2); }
.sl-exp-body { display: flex; flex-direction: column; gap: 2px; min-width: 0; }
.sl-exp-role  { font-size: 12px; font-weight: 700; color: var(--primary); }
.sl-exp-co    { font-size: 11px; color: var(--on-surface-v); font-weight: 600; }
.sl-exp-dates { font-size: 10px; color: var(--outline-v); }
.sl-exp-techs { display: flex; gap: 4px; flex-wrap: wrap; margin-top: 3px; }
.sl-tech-tag  { padding: 2px 6px; background: var(--surface-c); border-radius: 4px; font-size: 9px; font-weight: 700; color: var(--on-surface-v); }

/* Compact card extras */
.sl-cand-headline-sm {
  font-size: 10.5px;
  font-style: italic;
  color: var(--on-surface-v);
  margin: 2px 0 0;
  opacity: .8;
}
</style>