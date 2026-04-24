<script setup>
import { ref, computed, onMounted, onUnmounted, nextTick, watch } from "vue";
import { onBeforeRouteLeave } from "vue-router";
import { jobsApi } from "../services/api";

// ── Config ────────────────────────────────────────────────────────────────────
const RAG_BASE = import.meta.env.VITE_RAG_BASE_URL || "http://localhost:8001";

// ── State ─────────────────────────────────────────────────────────────────────
const jobs          = ref([]);
const selectedJobId = ref("");
const question      = ref("");
const messages      = ref([]);
const sessionId     = ref(null);
const thinking      = ref(false);
const chatBox       = ref(null);
const inputEl       = ref(null);
const copyToast     = ref(false);

// ── Derived ───────────────────────────────────────────────────────────────────
const selectedJob = computed(() =>
  jobs.value.find(j => j._id === selectedJobId.value) || null
);
const hasMessages = computed(() => messages.value.length > 0);
const canSend     = computed(() => question.value.trim() && !thinking.value);

// ── Load jobs ─────────────────────────────────────────────────────────────────
onMounted(async () => {
  try {
    const res  = await jobsApi.list({ status: "active", page: 1, limit: 50 });
    jobs.value = res.data.jobs || [];
  } catch { /* chat still works without a job filter */ }
});

// ── Session cleanup ───────────────────────────────────────────────────────────
async function clearSession(sid) {
  if (!sid) return;
  try {
    await fetch(`${RAG_BASE}/chat/session/${sid}`, { method: "DELETE" });
  } catch { /* best-effort */ }
}

onUnmounted(() => clearSession(sessionId.value));

onBeforeRouteLeave(async (_to, _from, next) => {
  await clearSession(sessionId.value);
  next();
});

// ── Reset session when job changes ────────────────────────────────────────────
watch(selectedJobId, async () => {
  if (sessionId.value) await clearSession(sessionId.value);
  sessionId.value = null;
  messages.value  = [];
});

// ── Auto-scroll ───────────────────────────────────────────────────────────────
async function scrollToBottom() {
  await nextTick();
  if (chatBox.value) chatBox.value.scrollTop = chatBox.value.scrollHeight;
}

// ── Get user from localStorage (umurava_user key set by auth.js) ──────────────
function getUser() {
  try { return JSON.parse(localStorage.getItem("umurava_user") || "null") || {}; }
  catch { return {}; }
}
function getUserId()       { const u = getUser(); return u._id || u.id || ""; }
function getUserInitials() {
  const u    = getUser();
  const name = u.name || u.email || "U";
  return name.split(" ").map(w => w[0]).join("").slice(0, 2).toUpperCase();
}

// ── Send message ──────────────────────────────────────────────────────────────
async function send(overrideText) {
  const q = (overrideText ?? question.value).trim();
  if (!q || thinking.value) return;

  messages.value.push({ role: "user", text: q, ts: now() });
  question.value = "";
  thinking.value = true;
  if (inputEl.value) inputEl.value.style.height = "auto";
  await scrollToBottom();

  try {
    const body = {
      question: q,
      user_id:  getUserId(),
      job_id:   selectedJobId.value || null,
      k:        8,
    };
    if (sessionId.value) body.session_id = sessionId.value;

    const res = await fetch(`${RAG_BASE}/chat/session`, {
      method:  "POST",
      headers: { "Content-Type": "application/json" },
      body:    JSON.stringify(body),
    });

    if (!res.ok) {
      const detail = await res.text().catch(() => "");
      throw new Error(`Server error ${res.status}${detail ? ": " + detail : ""}`);
    }

    const data = await res.json();
    sessionId.value = data.session_id;

    messages.value.push({
      role:    "ai",
      text:    data.answer,
      sources: data.sources || [],
      chunks:  data.chunks_used,
      turn:    data.turn,
      ts:      now(),
    });
  } catch (err) {
    const isNetwork = err instanceof TypeError;
    messages.value.push({
      role:  "ai",
      text:  isNetwork
        ? "Could not reach the AI service — make sure the RAG server is running on port 8001."
        : err.message,
      sources: [],
      error:   true,
      retry:   q,
      ts:      now(),
    });
  } finally {
    thinking.value = false;
    await scrollToBottom();
    inputEl.value?.focus();
  }
}

// ── Retry ─────────────────────────────────────────────────────────────────────
async function retry(msg) {
  if (!msg.retry || thinking.value) return;
  const idx = messages.value.indexOf(msg);
  if (idx !== -1) messages.value.splice(idx, 1);
  await send(msg.retry);
}

// ── Keyboard ──────────────────────────────────────────────────────────────────
function onKeydown(e) {
  if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); send(); }
}

// ── New conversation ──────────────────────────────────────────────────────────
async function newChat() {
  await clearSession(sessionId.value);
  sessionId.value = null;
  messages.value  = [];
  question.value  = "";
  inputEl.value?.focus();
}

// ── Suggestions ───────────────────────────────────────────────────────────────
const suggestions = [
  { icon: "🏆", text: "Who are the top 5 candidates for this job?" },
  { icon: "🐍", text: "Which candidates have Python experience?" },
  { icon: "⚖️",  text: "Compare the top two shortlisted candidates" },
  { icon: "📊", text: "What are the most common skill gaps?" },
  { icon: "🎤", text: "Suggest interview questions for the #1 ranked candidate" },
];

function useSuggestion(s) {
  question.value = s.text;
  send();
}

// ── Timestamp ─────────────────────────────────────────────────────────────────
function now() { return new Date(); }
function formatTime(d) {
  if (!d) return "";
  return new Intl.DateTimeFormat(undefined, { hour: "numeric", minute: "2-digit" }).format(d);
}

// ── Copy ──────────────────────────────────────────────────────────────────────
async function copyMessage(msg) {
  if (msg.copying) return;
  try {
    await navigator.clipboard.writeText(msg.text);
    msg.copying     = true;
    copyToast.value = true;
    setTimeout(() => { msg.copying = false; copyToast.value = false; }, 2000);
  } catch { /* clipboard unavailable */ }
}

// ── Markdown renderer ─────────────────────────────────────────────────────────
function renderText(raw) {
  if (!raw) return "";
  return raw
    .replace(/\*\*(.*?)\*\*/g, "<strong>$1</strong>")
    .replace(/`([^`]+)`/g, "<code>$1</code>")
    .replace(/^#{1,3}\s(.+)$/gm, "<b class='md-h'>$1</b>")
    .replace(/^[-•]\s(.+)$/gm, "<li>$1</li>")
    .replace(/(<li>.*<\/li>\n?)+/g, m => `<ul>${m}</ul>`)
    .replace(/\n/g, "<br>");
}

// ── Source chip labels ────────────────────────────────────────────────────────
function sourceLabel(src) {
  return ({
    cv_skills: "Skills", cv_experience: "Exp", cv_identity: "Profile",
    cv_education: "Education", cv_project: "Project", cv_certifications: "Certs",
    cv_raw_text: "CV", analysis_overview: "Analysis", analysis_score: "Score",
    analysis_questions: "Questions", shortlist_summary: "Shortlist",
    shortlist_candidate: "Ranking",
  })[src] || src;
}
</script>

<template>
  <div class="ch-root">

    <!-- ── Header ────────────────────────────────────────────────────────────── -->
    <div class="ch-header">
      <div class="ch-header-left">
        <div class="ch-header-icon">
          <svg width="22" height="22" viewBox="0 0 24 24" fill="none">
            <path d="M12 2l2.4 7.2L22 12l-7.6 2.8L12 22l-2.4-7.2L2 12l7.6-2.8z" fill="white"/>
          </svg>
        </div>
        <div>
          <p class="ch-eyebrow">AI Recruitment Assistant</p>
          <h1 class="ch-title">Candidate Chat</h1>
        </div>
      </div>

      <div class="ch-header-right">
        <div class="ch-session-badge" v-if="sessionId">
          <span class="ch-session-dot"></span>
          Live Session
        </div>

        <div class="ch-select-wrap">
          <svg class="ch-select-icon" width="13" height="13" fill="none" viewBox="0 0 24 24" stroke="currentColor" stroke-width="2">
            <rect x="2" y="7" width="20" height="14" rx="2"/>
            <path d="M16 3H8a2 2 0 00-2 2v2h12V5a2 2 0 00-2-2z"/>
          </svg>
          <select v-model="selectedJobId" class="ch-select">
            <option value="">All jobs</option>
            <option v-for="job in jobs" :key="job._id" :value="job._id">{{ job.title }}</option>
          </select>
          <svg class="ch-select-caret" width="11" height="11" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5">
            <polyline points="6 9 12 15 18 9"/>
          </svg>
        </div>

        <button class="ch-btn-new" @click="newChat" :disabled="!hasMessages">
          <svg width="13" height="13" fill="none" viewBox="0 0 24 24" stroke="currentColor" stroke-width="2.5">
            <path d="M11 4H4a2 2 0 00-2 2v14a2 2 0 002 2h14a2 2 0 002-2v-7"/>
            <path d="M18.5 2.5a2.121 2.121 0 013 3L12 15l-4 1 1-4 9.5-9.5z"/>
          </svg>
          New Chat
        </button>
      </div>
    </div>

    <!-- ── Workspace ──────────────────────────────────────────────────────────── -->
    <div class="ch-workspace">

      <!-- Feed -->
      <div class="ch-feed" ref="chatBox">

        <!-- Empty state -->
        <div class="ch-empty" v-if="!hasMessages">
          <div class="ch-orb">
            <svg width="28" height="28" viewBox="0 0 24 24" fill="none">
              <path d="M12 2l2.4 7.2L22 12l-7.6 2.8L12 22l-2.4-7.2L2 12l7.6-2.8z" fill="white"/>
            </svg>
          </div>
          <h3 class="ch-empty-title">
            Ask about
            <span class="ch-empty-accent">{{ selectedJob?.title || "your candidates" }}</span>
          </h3>
          <p class="ch-empty-sub">I have full access to indexed CVs, AI analysis scores, and shortlist rankings.</p>
          <div class="ch-suggestions">
            <button v-for="s in suggestions" :key="s.text" class="ch-suggestion" @click="useSuggestion(s)">
              <span class="ch-sug-icon">{{ s.icon }}</span>
              <span>{{ s.text }}</span>
            </button>
          </div>
        </div>

        <!-- Messages -->
        <template v-else>
          <div
            v-for="(msg, i) in messages"
            :key="i"
            class="ch-msg"
            :class="msg.role === 'user' ? 'ch-msg--user' : 'ch-msg--ai'"
          >
            <!-- AI avatar -->
            <div v-if="msg.role === 'ai'" class="ch-avatar ch-avatar--ai">
              <svg width="16" height="16" viewBox="0 0 24 24" fill="none">
                <path d="M12 2l2.4 7.2L22 12l-7.6 2.8L12 22l-2.4-7.2L2 12l7.6-2.8z" fill="white"/>
              </svg>
            </div>

            <!-- Bubble column -->
            <div class="ch-col">

              <!-- Error state -->
              <div v-if="msg.error" class="ch-error">
                <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" style="flex-shrink:0;margin-top:2px">
                  <circle cx="12" cy="12" r="10"/><line x1="12" y1="8" x2="12" y2="12"/><line x1="12" y1="16" x2="12.01" y2="16"/>
                </svg>
                <span>{{ msg.text }}</span>
                <button v-if="msg.retry" class="ch-retry" @click="retry(msg)" :disabled="thinking">
                  <svg width="11" height="11" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5">
                    <polyline points="1 4 1 10 7 10"/><path d="M3.51 15a9 9 0 102.13-9.36L1 10"/>
                  </svg>
                  Retry
                </button>
              </div>

              <!-- Normal bubble -->
              <div
                v-else
                class="ch-bubble"
                :class="msg.role === 'user' ? 'ch-bubble--user' : 'ch-bubble--ai'"
                v-html="renderText(msg.text)"
              ></div>

              <!-- Sources -->
              <div class="ch-sources" v-if="msg.role === 'ai' && !msg.error && msg.sources?.length">
                <span class="ch-sources-lbl">Sources</span>
                <div class="ch-chips">
                  <span v-for="(src, si) in msg.sources.slice(0, 6)" :key="si" class="ch-chip" :title="src.chunk_type">
                    <b class="ch-chip-type">{{ sourceLabel(src.chunk_type) }}</b>
                    <span v-if="src.candidate_name && src.candidate_name !== '?'">{{ src.candidate_name }}</span>
                  </span>
                </div>
              </div>

              <!-- Meta: time + copy -->
              <div class="ch-meta" :class="msg.role === 'user' ? 'ch-meta--user' : ''">
                <span class="ch-time">{{ formatTime(msg.ts) }}</span>
                <span v-if="msg.role === 'ai' && msg.chunks" class="ch-chunks">{{ msg.chunks }} chunks · Turn {{ msg.turn }}</span>
                <button
                  v-if="msg.role === 'ai' && !msg.error"
                  class="ch-copy"
                  :class="{ 'ch-copy--done': msg.copying }"
                  @click="copyMessage(msg)"
                  title="Copy"
                >
                  <svg v-if="!msg.copying" width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2">
                    <rect x="9" y="9" width="13" height="13" rx="2"/><path d="M5 15H4a2 2 0 01-2-2V4a2 2 0 012-2h9a2 2 0 012 2v1"/>
                  </svg>
                  <svg v-else width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5">
                    <polyline points="20 6 9 17 4 12"/>
                  </svg>
                </button>
              </div>
            </div>

            <!-- User avatar -->
            <div v-if="msg.role === 'user'" class="ch-avatar ch-avatar--user">
              {{ getUserInitials() }}
            </div>
          </div>

          <!-- Thinking -->
          <div class="ch-msg ch-msg--ai" v-if="thinking">
            <div class="ch-avatar ch-avatar--ai">
              <svg width="16" height="16" viewBox="0 0 24 24" fill="none">
                <path d="M12 2l2.4 7.2L22 12l-7.6 2.8L12 22l-2.4-7.2L2 12l7.6-2.8z" fill="white"/>
              </svg>
            </div>
            <div class="ch-bubble ch-bubble--ai ch-bubble--thinking">
              <span class="ch-dot"></span><span class="ch-dot"></span><span class="ch-dot"></span>
            </div>
          </div>
        </template>
      </div>

      <!-- ── Input bar ─────────────────────────────────────────────────────────── -->
      <div class="ch-inputbar">
        <!-- Context pills -->
        <div class="ch-ctx" v-if="selectedJob || sessionId">
          <span v-if="selectedJob" class="ch-pill ch-pill--job">
            <svg width="9" height="9" viewBox="0 0 24 24" fill="currentColor"><rect x="2" y="7" width="20" height="14" rx="2"/></svg>
            {{ selectedJob.title }}
          </span>
          <span v-if="sessionId" class="ch-pill ch-pill--live">
            <span class="ch-live-dot"></span>Multi-turn
          </span>
        </div>

        <div class="ch-input-row">
          <!-- User avatar in input -->
          <div class="ch-input-avatar">{{ getUserInitials() }}</div>

          <div class="ch-textarea-shell">
            <textarea
              ref="inputEl"
              v-model="question"
              class="ch-textarea"
              placeholder="Ask about candidates, skills, rankings, fit…"
              rows="1"
              :disabled="thinking"
              @keydown="onKeydown"
              @input="e => { e.target.style.height = 'auto'; e.target.style.height = Math.min(e.target.scrollHeight, 140) + 'px'; }"
            ></textarea>
          </div>

          <button
            class="ch-send"
            :class="{ 'ch-send--on': canSend }"
            :disabled="!canSend"
            @click="send()"
            title="Send (Enter)"
          >
            <svg v-if="!thinking" width="17" height="17" viewBox="0 0 24 24" fill="currentColor">
              <path d="M2.01 21L23 12 2.01 3 2 10l15 2-15 2z"/>
            </svg>
            <svg v-else class="ch-spin" width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5">
              <path d="M12 2v4M12 18v4M4.93 4.93l2.83 2.83M16.24 16.24l2.83 2.83M2 12h4M18 12h4M4.93 19.07l2.83-2.83M16.24 7.76l2.83-2.83"/>
            </svg>
          </button>
        </div>

        <p class="ch-hint"><kbd>Enter</kbd> to send &nbsp;·&nbsp; <kbd>Shift+Enter</kbd> for new line</p>
      </div>
    </div>

    <!-- Toast -->
    <Transition name="toast">
      <div class="ch-toast" v-if="copyToast">
        <svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5">
          <polyline points="20 6 9 17 4 12"/>
        </svg>
        Copied to clipboard
      </div>
    </Transition>

  </div>
</template>

<style scoped>
/*
  ╔══════════════════════════════════════════════════════════════════════════╗
  ║  IMPORTANT: CSS variables MUST live on .ch-root, NOT :root.             ║
  ║  Inside <style scoped>, Vue transforms :root → :root[data-v-xxxx]       ║
  ║  which never matches the <html> element, so every var() resolves to     ║
  ║  nothing — making bubbles transparent and avatars invisible.             ║
  ║  Placing vars on .ch-root means they inherit to all child elements.      ║
  ╚══════════════════════════════════════════════════════════════════════════╝
*/
.ch-root {
  /* ── Brand palette ── */
  --p0:    #00236f;   /* deep navy  */
  --p1:    #1e3a8a;   /* mid blue   */
  --p2:    #3b60d9;   /* bright blue */
  --user:  #6366f1;   /* indigo     */
  --user2: #7c3aed;   /* violet     */

  /* ── Surfaces ── */
  --bg:      #f4f5fb;
  --card:    #ffffff;
  --soft:    #f0f1f9;
  --mid:     #e6e7f3;
  --border:  rgba(0,0,0,.07);

  /* ── Text ── */
  --tx:    #13141c;
  --txm:   #4e5068;
  --txf:   #9899b5;

  /* ── Feedback ── */
  --green: #10b981;
  --red:   #dc2626;
  --redbg: #fef2f2;
  --redtx: #991b1b;

  /* ── Shape ── */
  --r:   12px;
  --rlg: 18px;

  font-family: "Inter", system-ui, -apple-system, sans-serif;
  color: var(--tx);
  background: var(--bg);
  max-width: 1020px;
  display: flex;
  flex-direction: column;
  height: calc(100vh - 32px);
  position: relative;
  padding-bottom: 24px;
}

/* ── Header ──────────────────────────────────────────────────────────────────── */
.ch-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 16px;
  padding: 20px 0;
  flex-shrink: 0;
}
.ch-header-left  { display: flex; align-items: center; gap: 14px; }
.ch-header-icon  {
  width: 46px; height: 46px;
  border-radius: 15px;
  background: linear-gradient(135deg, var(--p0), var(--p2));
  display: flex; align-items: center; justify-content: center;
  box-shadow: 0 4px 18px rgba(0,35,111,.24);
  flex-shrink: 0;
}
.ch-eyebrow {
  font-size: 9.5px; font-weight: 700; letter-spacing: .14em;
  text-transform: uppercase; color: var(--txf); margin: 0 0 2px;
}
.ch-title {
  font-size: 1.5rem; font-weight: 800; letter-spacing: -.025em;
  color: var(--p0); margin: 0; line-height: 1.15;
}
.ch-header-right { display: flex; align-items: center; gap: 10px; flex-shrink: 0; }

.ch-session-badge {
  display: inline-flex; align-items: center; gap: 6px;
  padding: 5px 12px; background: #d1fae5; color: #065f46;
  border-radius: 9999px; font-size: 10px; font-weight: 800; letter-spacing: .08em;
}
.ch-session-dot {
  width: 6px; height: 6px; border-radius: 9999px; background: var(--green);
  animation: pulse 2s infinite;
}
@keyframes pulse { 0%,100%{opacity:1} 50%{opacity:.25} }

.ch-select-wrap { position: relative; display: flex; align-items: center; }
.ch-select-icon { position: absolute; left: 11px; color: var(--txf); pointer-events: none; }
.ch-select-caret { position: absolute; right: 10px; color: var(--txf); pointer-events: none; }
.ch-select {
  appearance: none;
  padding: 9px 28px 9px 30px;
  background: var(--card);
  border: 1.5px solid var(--border);
  border-radius: var(--r);
  font-size: 12.5px; font-weight: 600; color: var(--tx);
  min-width: 185px; cursor: pointer; outline: none;
  box-shadow: 0 1px 4px rgba(0,0,0,.06);
  transition: border-color .15s;
}
.ch-select:focus { border-color: var(--p1); }

.ch-btn-new {
  display: inline-flex; align-items: center; gap: 7px;
  padding: 9px 16px;
  background: var(--card); border: 1.5px solid var(--border);
  border-radius: var(--r); font-size: 12.5px; font-weight: 700;
  color: var(--p0); cursor: pointer; white-space: nowrap;
  box-shadow: 0 1px 4px rgba(0,0,0,.06);
  transition: background .15s, box-shadow .15s;
}
.ch-btn-new:hover:not(:disabled) { background: var(--soft); box-shadow: 0 4px 12px rgba(0,0,0,.09); }
.ch-btn-new:disabled { opacity: .35; cursor: default; }

/* ── Workspace ───────────────────────────────────────────────────────────────── */
.ch-workspace {
  flex: 1; display: flex; flex-direction: column;
  background: var(--card);
  border-radius: var(--rlg);
  border: 1.5px solid var(--border);
  box-shadow: 0 12px 48px rgba(0,35,111,.09);
  overflow: hidden; min-height: 0;
}

/* ── Feed ────────────────────────────────────────────────────────────────────── */
.ch-feed {
  flex: 1; overflow-y: auto;
  padding: 24px 24px 12px;
  display: flex; flex-direction: column; gap: 14px;
  scroll-behavior: smooth;
}
.ch-feed::-webkit-scrollbar { width: 4px; }
.ch-feed::-webkit-scrollbar-track { background: transparent; }
.ch-feed::-webkit-scrollbar-thumb { background: var(--mid); border-radius: 9999px; }

/* ── Empty ───────────────────────────────────────────────────────────────────── */
.ch-empty {
  display: flex; flex-direction: column; align-items: center;
  text-align: center; padding: 48px 24px 24px; gap: 10px;
  margin: auto; max-width: 480px;
}
.ch-orb {
  width: 70px; height: 70px; border-radius: 22px;
  background: linear-gradient(135deg, var(--p0), var(--p2));
  display: flex; align-items: center; justify-content: center;
  margin-bottom: 8px;
  box-shadow: 0 8px 30px rgba(0,35,111,.24);
}
.ch-empty-title {
  font-size: 1.3rem; font-weight: 800; letter-spacing: -.02em;
  color: var(--tx); margin: 0; line-height: 1.3;
}
.ch-empty-accent { color: var(--p0); }
.ch-empty-sub { font-size: 13px; color: var(--txm); line-height: 1.65; margin: 0 0 12px; }

.ch-suggestions { display: flex; flex-direction: column; gap: 8px; width: 100%; }
.ch-suggestion {
  display: flex; align-items: center; gap: 10px;
  padding: 11px 16px;
  background: var(--soft); border: 1.5px solid var(--border); border-radius: var(--r);
  font-size: 13px; font-weight: 500; color: var(--tx);
  cursor: pointer; text-align: left;
  transition: background .14s, border-color .14s, transform .12s;
}
.ch-suggestion:hover { background: var(--mid); border-color: rgba(0,35,111,.12); transform: translateX(3px); }
.ch-sug-icon { font-size: 16px; flex-shrink: 0; }

/* ── Messages ────────────────────────────────────────────────────────────────── */
.ch-msg {
  display: flex; align-items: flex-end; gap: 10px;
  max-width: 80%; animation: msgIn .2s ease;
}
@keyframes msgIn { from{opacity:0;transform:translateY(8px)} to{opacity:1;transform:translateY(0)} }
.ch-msg--ai   { align-self: flex-start; }
.ch-msg--user { align-self: flex-end; flex-direction: row-reverse; }

/* ── Avatars ─────────────────────────────────────────────────────────────────── */
.ch-avatar {
  width: 36px; height: 36px; border-radius: 50%;
  display: flex; align-items: center; justify-content: center;
  flex-shrink: 0; font-size: 13px; font-weight: 800;
  letter-spacing: -.01em; user-select: none;
}
.ch-avatar--ai {
  /* Gradient background so the sparkle SVG appears on a coloured circle */
  background: linear-gradient(135deg, var(--p0), var(--p2));
  box-shadow: 0 2px 12px rgba(0,35,111,.28);
}
.ch-avatar--user {
  /* Indigo/violet gradient for the user initials */
  background: linear-gradient(135deg, var(--user), var(--user2));
  color: #ffffff;
  box-shadow: 0 2px 12px rgba(99,102,241,.3);
}

/* Input area avatar mirrors the user avatar exactly */
.ch-input-avatar {
  width: 36px; height: 36px; border-radius: 50%;
  background: linear-gradient(135deg, var(--user), var(--user2));
  color: #ffffff;
  display: flex; align-items: center; justify-content: center;
  font-size: 13px; font-weight: 800; flex-shrink: 0;
  box-shadow: 0 2px 12px rgba(99,102,241,.3);
  user-select: none;
}

/* ── Bubble column ───────────────────────────────────────────────────────────── */
.ch-col { display: flex; flex-direction: column; gap: 5px; min-width: 0; max-width: 100%; }

/* ── Bubbles ─────────────────────────────────────────────────────────────────── */
.ch-bubble {
  padding: 12px 16px; border-radius: 18px;
  font-size: 14px; line-height: 1.65; word-break: break-word;
}
.ch-bubble--user {
  /* Solid gradient so white text is always readable */
  background: linear-gradient(135deg, var(--p0), var(--p1));
  color: #ffffff;
  border-bottom-right-radius: 5px;
  box-shadow: 0 2px 14px rgba(0,35,111,.22);
}
.ch-bubble--ai {
  background: var(--soft);
  color: var(--tx);
  border: 1.5px solid var(--border);
  border-bottom-left-radius: 5px;
}
.ch-bubble--thinking { display: flex; align-items: center; gap: 6px; padding: 14px 18px; }

/* Markdown inside AI bubble */
.ch-bubble--ai :deep(ul)       { margin: 8px 0 8px 20px; padding: 0; }
.ch-bubble--ai :deep(li)       { margin-bottom: 5px; }
.ch-bubble--ai :deep(strong)   { font-weight: 700; color: var(--p1); }
.ch-bubble--ai :deep(.md-h)    { display: block; font-size: 14px; font-weight: 700; margin: 12px 0 4px; }
.ch-bubble--ai :deep(code)     { font-family: "Menlo","Consolas",monospace; font-size: 12px; padding: 2px 6px; background: rgba(0,35,111,.06); border-radius: 5px; color: var(--p1); }
/* User bubble markdown */
.ch-bubble--user :deep(strong) { font-weight: 700; color: rgba(255,255,255,.9); }
.ch-bubble--user :deep(code)   { background: rgba(255,255,255,.18); border-radius: 4px; padding: 1px 5px; font-size: 12px; font-family: monospace; }

/* Error banner */
.ch-error {
  display: flex; align-items: flex-start; gap: 10px;
  padding: 12px 14px;
  background: var(--redbg); border: 1.5px solid rgba(220,38,38,.15); border-radius: var(--r);
  color: var(--redtx); font-size: 13px; line-height: 1.55;
}
.ch-error span { flex: 1; }
.ch-retry {
  display: inline-flex; align-items: center; gap: 5px;
  padding: 4px 10px; border: 1.5px solid rgba(220,38,38,.25);
  border-radius: 9999px; background: white; color: var(--redtx);
  font-size: 11px; font-weight: 700; cursor: pointer; white-space: nowrap; flex-shrink: 0;
  transition: background .15s;
}
.ch-retry:hover:not(:disabled) { background: var(--redbg); }
.ch-retry:disabled { opacity: .4; cursor: default; }

/* Thinking dots */
.ch-dot {
  width: 7px; height: 7px; border-radius: 9999px;
  background: var(--txf); animation: blink 1.4s infinite;
}
.ch-dot:nth-child(2) { animation-delay: .18s; }
.ch-dot:nth-child(3) { animation-delay: .36s; }
@keyframes blink { 0%,80%,100%{opacity:.2;transform:scale(.75)} 40%{opacity:1;transform:scale(1)} }

/* ── Sources ─────────────────────────────────────────────────────────────────── */
.ch-sources { display: flex; flex-direction: column; gap: 5px; }
.ch-sources-lbl { font-size: 9px; font-weight: 800; letter-spacing: .1em; text-transform: uppercase; color: var(--txf); }
.ch-chips { display: flex; flex-wrap: wrap; gap: 4px; }
.ch-chip {
  display: inline-flex; align-items: center; gap: 4px;
  padding: 3px 10px;
  background: rgba(0,35,111,.05); border: 1px solid rgba(0,35,111,.08);
  border-radius: 9999px; font-size: 10.5px; font-weight: 600; color: var(--p1);
  max-width: 180px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap;
}
.ch-chip-type { opacity: .55; font-size: 9px; font-weight: 800; text-transform: uppercase; letter-spacing: .06em; }

/* ── Meta row ────────────────────────────────────────────────────────────────── */
.ch-meta {
  display: flex; align-items: center; gap: 8px; padding: 0 2px;
}
.ch-meta--user { flex-direction: row-reverse; }
.ch-time   { font-size: 10px; color: var(--txf); font-weight: 500; }
.ch-chunks { font-size: 10px; color: var(--txf); }
.ch-copy {
  display: inline-flex; align-items: center;
  padding: 3px 7px; border: none; border-radius: 6px;
  font-size: 10px; color: var(--txf); background: transparent;
  cursor: pointer; transition: background .12s, color .12s; margin-left: auto;
}
.ch-copy:hover { background: var(--mid); color: var(--txm); }
.ch-copy--done { color: var(--green); }

/* ── Input bar ───────────────────────────────────────────────────────────────── */
.ch-inputbar {
  padding: 14px 18px 16px;
  background: var(--card);
  border-top: 1.5px solid var(--border);
  flex-shrink: 0;
}
.ch-ctx { display: flex; gap: 6px; margin-bottom: 10px; flex-wrap: wrap; }
.ch-pill {
  display: inline-flex; align-items: center; gap: 5px;
  padding: 3px 10px; border-radius: 9999px;
  font-size: 10px; font-weight: 700; letter-spacing: .04em;
}
.ch-pill--job  { background: rgba(0,35,111,.07); color: var(--p1); }
.ch-pill--live { background: #d1fae5; color: #065f46; }
.ch-live-dot   { width: 5px; height: 5px; border-radius: 9999px; background: var(--green); }

.ch-input-row { display: flex; align-items: flex-end; gap: 10px; }

.ch-textarea-shell {
  flex: 1; min-width: 0;
  background: var(--soft);
  border: 1.5px solid var(--border);
  border-radius: var(--r);
  transition: border-color .15s, box-shadow .15s;
}
.ch-textarea-shell:focus-within {
  border-color: rgba(0,35,111,.22);
  box-shadow: 0 0 0 3px rgba(0,35,111,.06);
}
.ch-textarea {
  display: block; width: 100%; box-sizing: border-box;
  resize: none; border: none; outline: none; background: transparent;
  padding: 12px 14px; font-family: inherit; font-size: 14px;
  color: var(--tx); line-height: 1.55;
  min-height: 46px; max-height: 140px;
}
.ch-textarea::placeholder { color: var(--txf); }
.ch-textarea:disabled      { opacity: .5; cursor: not-allowed; }

.ch-send {
  width: 46px; height: 46px; border: none; border-radius: var(--r);
  background: var(--mid); color: var(--txf);
  cursor: not-allowed; display: flex; align-items: center; justify-content: center;
  flex-shrink: 0;
  transition: background .15s, color .15s, transform .1s, box-shadow .15s;
}
.ch-send--on {
  background: linear-gradient(135deg, var(--p0), var(--p1));
  color: #ffffff; cursor: pointer;
  box-shadow: 0 4px 16px rgba(0,35,111,.28);
}
.ch-send--on:hover  { transform: translateY(-1px); box-shadow: 0 6px 22px rgba(0,35,111,.32); }
.ch-send--on:active { transform: translateY(0); }

.ch-hint { margin: 9px 0 0; font-size: 10.5px; color: var(--txf); font-weight: 500; }
.ch-hint kbd {
  font-family: inherit; font-size: 10px; font-weight: 700;
  padding: 1px 6px; background: var(--mid); border-radius: 5px; color: var(--txm);
}

/* ── Toast ───────────────────────────────────────────────────────────────────── */
.ch-toast {
  position: fixed; bottom: 36px; left: 50%; transform: translateX(-50%);
  display: flex; align-items: center; gap: 7px;
  padding: 9px 20px; background: var(--p0); color: #fff;
  border-radius: 9999px; font-size: 12.5px; font-weight: 700; letter-spacing: .03em;
  box-shadow: 0 8px 28px rgba(0,35,111,.3); pointer-events: none; z-index: 999;
}
.toast-enter-active, .toast-leave-active { transition: opacity .2s, transform .2s; }
.toast-enter-from, .toast-leave-to { opacity: 0; transform: translateX(-50%) translateY(10px); }

/* ── Spinner ──────────────────────────────────────────────────────────────────── */
@keyframes spin { to{transform:rotate(360deg)} }
.ch-spin { animation: spin .75s linear infinite; }
</style>