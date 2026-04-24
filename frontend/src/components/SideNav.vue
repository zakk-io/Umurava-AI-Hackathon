<script setup>
const props = defineProps({
  active: { type: String, required: true },
});

const items = [
  { key: "jobs",       label: "Jobs",       to: "/jobs",       icon: "work"          },
  { key: "applicants", label: "Applicants", to: "/applicants", icon: "group"         },
  { key: "shortlists", label: "Shortlists", to: "/shortlists", icon: "list"          },
  { key: "chat",       label: "AI Chat",    to: "/chat",       icon: "smart_toy"     },
];
</script>

<template>
  <aside class="side-nav">
    <div class="brand">
      <div class="brand-icon">U</div>
      <div>
        <h2>Umurava AI</h2>
        <p>Talent Curator</p>
      </div>
    </div>

    <nav>
      <router-link
        v-for="item in items"
        :key="item.key"
        :to="item.to"
        class="nav-link"
        :class="{ active: active === item.key }"
      >
        <span class="material-symbols-outlined">{{ item.icon }}</span>
        <span>{{ item.label }}</span>
      </router-link>
    </nav>

    <router-link class="cta" to="/jobs">+ Create Job</router-link>
  </aside>
</template>