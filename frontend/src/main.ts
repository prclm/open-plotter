import { createPinia } from "pinia";
import { createApp } from "vue";
import App from "./App.vue";
import router from "./router";
import "./style.css";
import { applyTheme, loadTheme } from "./theme";

applyTheme(loadTheme());
createApp(App).use(createPinia()).use(router).mount("#app");

if ("serviceWorker" in navigator && import.meta.env.PROD) {
  navigator.serviceWorker.register("/service-worker.js").catch((error: unknown) => {
    console.error("Service worker registration failed:", error);
  });
}
