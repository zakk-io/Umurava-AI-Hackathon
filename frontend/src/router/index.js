import { createRouter, createWebHistory } from "vue-router";
import AppLayout from "../layouts/AppLayout.vue";
import DashboardView from "../views/DashboardView.vue";
import JobsView from "../views/JobsView.vue";
import ApplicantsView from "../views/ApplicantsView.vue";
import ShortlistsView from "../views/ShortlistsView.vue";
import ChatView from "../views/ChatView.vue";
import LoginView from "../views/LoginView.vue";
import RegisterView from "../views/RegisterView.vue";
import { useAuth } from "../services/auth";

const routes = [
  { path: "/auth", redirect: "/login" },
  { path: "/login",    name: "login",    component: LoginView },
  { path: "/register", name: "register", component: RegisterView },
  {
    path: "/",
    component: AppLayout,
    children: [
      { path: "",            name: "dashboard",  component: DashboardView  },
      { path: "jobs",        name: "jobs",        component: JobsView       },
      { path: "applicants",  name: "applicants",  component: ApplicantsView },
      { path: "shortlists",  name: "shortlists",  component: ShortlistsView },
      { path: "chat",        name: "chat",        component: ChatView       },
    ],
  },
];

const router = createRouter({
  history: createWebHistory(),
  routes,
});

router.beforeEach((to, from, next) => {
  const { isAuthenticated } = useAuth();
  const isPublic = ["/login", "/register", "/auth"].includes(to.path);

  if (!isPublic && !isAuthenticated.value) return next("/login");
  if (isPublic && isAuthenticated.value) return next("/");
  return next();
});

export default router;