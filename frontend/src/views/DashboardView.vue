<script setup>
import { computed, onMounted, ref } from "vue";
import { docsApi, jobsApi } from "../services/api";

const jobs = ref([]);
const docs = ref([]);

const activeJobs = computed(() => jobs.value.filter((j) => j.status === "active").length);
const totalApplicants = computed(() => docs.value.length);

onMounted(async () => {
  const [jobsRes, docsRes] = await Promise.all([jobsApi.list("", 1, 50), docsApi.list("", 1, 100)]);
  jobs.value = jobsRes.data.jobs || [];
  docs.value = docsRes.data.docs || [];
});
</script>

<template>
  <div>
    <h1 class="hero-title">Good morning, Alex.</h1>
    <p class="hero-sub">Here is your curated screening update for today.</p>

    <div class="grid three">
      <article class="card stat">
        <small>ACTIVE JOBS</small>
        <h2>{{ activeJobs }}</h2>
      </article>
      <article class="card stat">
        <small>TOTAL APPLICANTS</small>
        <h2>{{ totalApplicants }}</h2>
      </article>
      <article class="card stat highlighted">
        <small>SCREENED TODAY</small>
        <h2>{{ docs.filter((d) => d.analysis?.status === "done").length }}</h2>
      </article>
    </div>

    <div class="grid two">
      <article class="card">
        <h3>Talent Inflow Pipeline</h3>
        <p class="muted">Top active roles by applicant volume</p>
        <div v-for="job in jobs.slice(0, 4)" :key="job._id" class="row spread">
          <span>{{ job.title }}</span>
          <strong>{{ job.candidateDocs?.length || 0 }} applicants</strong>
        </div>
      </article>
      <article class="card dark">
        <h3>Curator Tip</h3>
        <p>
          Use "Run AI Screening" on jobs with pending CVs to generate shortlists faster and compare
          candidates with a consistent scoring model.
        </p>
      </article>
    </div>
  </div>
</template>
