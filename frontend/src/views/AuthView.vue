<script setup>
import { ref } from "vue";
import { useRouter } from "vue-router";
import { authApi } from "../services/api";

const router = useRouter();
const mode = ref("login");
const form = ref({ name: "", email: "", password: "" });
const error = ref("");
const loading = ref(false);

async function submit() {
  loading.value = true;
  error.value = "";
  try {
    const payload =
      mode.value === "register"
        ? form.value
        : { email: form.value.email, password: form.value.password };
    const { data } =
      mode.value === "register"
        ? await authApi.register(payload)
        : await authApi.login(payload);
    localStorage.setItem("umurava_token", data.token);
    router.push("/");
  } catch (e) {
    error.value = e.response?.data?.error || "Authentication failed";
  } finally {
    loading.value = false;
  }
}
</script>

<template>
  <div class="auth-wrap">
    <form class="auth-card" @submit.prevent="submit">
      <h1>Umurava AI</h1>
      <p>Recruiter workspace access</p>
      <div class="switch">
        <button type="button" :class="{ on: mode === 'login' }" @click="mode = 'login'">
          Login
        </button>
        <button type="button" :class="{ on: mode === 'register' }" @click="mode = 'register'">
          Register
        </button>
      </div>
      <input v-if="mode === 'register'" v-model="form.name" placeholder="Name" />
      <input v-model="form.email" placeholder="Email" type="email" />
      <input v-model="form.password" placeholder="Password" type="password" />
      <p class="error" v-if="error">{{ error }}</p>
      <button class="primary" :disabled="loading">
        {{ loading ? "Please wait..." : mode === "login" ? "Sign in" : "Create account" }}
      </button>
    </form>
  </div>
</template>
