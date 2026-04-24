<script setup>
import { ref } from "vue";
import { useRouter } from "vue-router";
import { register } from "../services/auth";

const router = useRouter();
const form = ref({
  name: "",
  email: "",
  companyName: "",
  password: "",
  agree: false,
});
const loading = ref(false);
const error = ref("");

async function onSubmit() {
  if (!form.value.agree) {
    error.value = "You must agree to the terms to continue.";
    return;
  }

  loading.value = true;
  error.value = "";

  try {
    await register({
      name: form.value.name.trim(),
      email: form.value.email.trim(),
      password: form.value.password,
    });
    router.push("/");
  } catch (e) {
    error.value = e.response?.data?.error || "Unable to create account.";
  } finally {
    loading.value = false;
  }
}
</script>

<template>
  <div class="register-page">
    <aside class="register-left">
      <div class="register-overlay"></div>
      <div class="register-copy">
        <h1>AI Curator</h1>
        <h2>The future of talent is curated.</h2>
        <blockquote>
          "Umurava's AI doesn't just scan resumes; it understands the kinetic potential of every
          candidate, providing us with a curated shortlist that feels hand-picked by an expert."
        </blockquote>
        <p>Join 500+ leading recruitment teams</p>
      </div>
    </aside>

    <main class="register-right">
      <section class="register-form-wrap">
        <header>
          <h2>Create Recruiter Account</h2>
          <p>Start automating your talent pipeline with intelligent screening.</p>
        </header>

        <form class="register-form" @submit.prevent="onSubmit">
          <label for="name">Full Name</label>
          <div class="auth-input-wrap">
            <span class="material-symbols-outlined">person</span>
            <input id="name" v-model="form.name" type="text" placeholder="John Doe" required />
          </div>

          <label for="workEmail">Work Email</label>
          <div class="auth-input-wrap">
            <span class="material-symbols-outlined">mail</span>
            <input
              id="workEmail"
              v-model="form.email"
              type="email"
              placeholder="john@company.com"
              required
            />
          </div>

          <label for="companyName">Company Name</label>
          <div class="auth-input-wrap">
            <span class="material-symbols-outlined">business</span>
            <input
              id="companyName"
              v-model="form.companyName"
              type="text"
              placeholder="Acme Inc."
              required
            />
          </div>

          <label for="registerPassword">Password</label>
          <div class="auth-input-wrap">
            <span class="material-symbols-outlined">lock</span>
            <input
              id="registerPassword"
              v-model="form.password"
              type="password"
              placeholder="••••••••"
              required
            />
          </div>

          <label class="terms-check">
            <input v-model="form.agree" type="checkbox" />
            <span>I agree to the Terms of Service and Privacy Policy.</span>
          </label>

          <p v-if="error" class="error">{{ error }}</p>

          <button class="primary register-submit" :disabled="loading">
            {{ loading ? "Creating Account..." : "Create Account" }}
          </button>
        </form>

        <p class="register-footer">
          Already have an account?
          <router-link to="/login">Log in</router-link>
        </p>
      </section>
    </main>
  </div>
</template>
