import { createApp } from "vue";
import App from "./App.vue";
import router from "./router";
import "./styles.css";
import { loadProfile, logout } from "./services/auth";

const app = createApp(App);
app.use(router);

loadProfile().catch(() => {
  // Clear expired/invalid session state so guards send user to login.
  logout();
});

app.mount("#app");
