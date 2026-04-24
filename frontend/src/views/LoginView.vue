<script setup>
import { ref } from "vue";
import { useRouter } from "vue-router";
import { login } from "../services/auth";

const router = useRouter();
const form = ref({ email: "", password: "" });
const loading = ref(false);
const error = ref("");

async function onSubmit() {
  loading.value = true;
  error.value = "";

  try {
    await login({
      email: form.value.email.trim(),
      password: form.value.password,
    });
    router.push("/");
  } catch (e) {
    error.value = e.response?.data?.error || "Unable to sign in.";
  } finally {
    loading.value = false;
  }
}
</script>

<template>
  <div class="login-page">
    <main class="login-container">
      <section class="login-card">
        <div class="login-brand">
          <span class="material-symbols-outlined login-brand-icon">network_intelligence</span>
          <h1>Umurava AI</h1>
          <p>The Intelligent Curator</p>
        </div>

        <form class="login-form" @submit.prevent="onSubmit">
          <label for="email">Email Address</label>
          <div class="auth-input-wrap">
            <span class="material-symbols-outlined">mail</span>
            <input id="email" v-model="form.email" type="email" placeholder="name@company.com" required />
          </div>

          <div class="login-password-row">
            <label for="password">Password</label>
            <a href="#" @click.prevent>Forgot Password?</a>
          </div>
          <div class="auth-input-wrap">
            <span class="material-symbols-outlined">lock</span>
            <input id="password" v-model="form.password" type="password" placeholder="••••••••" required />
          </div>

          <p v-if="error" class="error">{{ error }}</p>

          <button class="primary login-submit" :disabled="loading">
            {{ loading ? "Signing in..." : "Sign In" }}
          </button>
        </form>

        <div class="login-divider"><span>Or continue with</span></div>

        <div class="login-socials">
          <button type="button">Google</button>
          <button type="button">LinkedIn</button>
        </div>

        <p class="login-footer">
          Don't have an account?
          <router-link to="/register">Request Access</router-link>
        </p>
      </section>
    </main>
  </div>
</template>
