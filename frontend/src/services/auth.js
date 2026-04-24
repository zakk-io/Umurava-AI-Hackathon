import { computed, ref } from "vue";
import { authApi } from "./api";

const TOKEN_KEY = "umurava_token";
const USER_KEY = "umurava_user";

const token = ref(localStorage.getItem(TOKEN_KEY) || "");
const user = ref(JSON.parse(localStorage.getItem(USER_KEY) || "null"));

const isAuthenticated = computed(() => Boolean(token.value));

function persistAuth(nextToken, nextUser) {
  token.value = nextToken || "";
  user.value = nextUser || null;

  if (token.value) localStorage.setItem(TOKEN_KEY, token.value);
  else localStorage.removeItem(TOKEN_KEY);

  if (user.value) localStorage.setItem(USER_KEY, JSON.stringify(user.value));
  else localStorage.removeItem(USER_KEY);
}

export async function login(payload) {
  const { data } = await authApi.login(payload);
  persistAuth(data.token, data.user);
  return data;
}

export async function register(payload) {
  const { data } = await authApi.register(payload);
  persistAuth(data.token, data.user);
  return data;
}

export function logout() {
  persistAuth("", null);
}

export async function loadProfile() {
  if (!token.value) return null;
  const { data } = await authApi.profile();
  if (data?.user) user.value = data.user;
  localStorage.setItem(USER_KEY, JSON.stringify(user.value));
  return data?.user || null;
}

export function useAuth() {
  return {
    token,
    user,
    isAuthenticated,
    login,
    register,
    logout,
    loadProfile,
  };
}
