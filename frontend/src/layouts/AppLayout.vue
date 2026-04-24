<script setup>
import { computed } from "vue";
import { useRoute, useRouter } from "vue-router";
import SideNav from "../components/SideNav.vue";
import TopBar from "../components/TopBar.vue";
import { logout, useAuth } from "../services/auth";

const route = useRoute();
const router = useRouter();
const { user } = useAuth();

const activeTab = computed(() => route.name || "dashboard");

function onLogout() {
  logout();
  router.push("/login");
}
</script>

<template>
  <div class="app-shell">
    <SideNav :active="String(activeTab)" />
    <main class="main-pane">
      <TopBar :title="user?.name || 'Recruiter Workspace'" @logout="onLogout" />
      <section class="content">
        <router-view />
      </section>
    </main>
  </div>
</template>
