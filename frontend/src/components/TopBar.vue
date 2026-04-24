<script setup>
const props = defineProps({
  title: { type: String, default: "Recruiter Workspace" },
});

const emit = defineEmits(["logout"]);
</script>

<template>
  <header class="top-bar">
    <input class="search" placeholder="Search applicants or jobs..." />
    <div class="top-right">
      <strong>{{ props.title }}</strong>
      <button class="text-btn">Help</button>
      <button class="text-btn" @click="emit('logout')">Logout</button>
    </div>
  </header>
</template>
