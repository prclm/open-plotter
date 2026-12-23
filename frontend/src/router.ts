import { createRouter, createWebHistory } from "vue-router";
import DashboardPage from "./pages/DashboardPage.vue";
import FilesPage from "./pages/FilesPage.vue";
import JobsPage from "./pages/JobsPage.vue";
import ManualControlPage from "./pages/ManualControlPage.vue";
import MaterialsPage from "./pages/MaterialsPage.vue";
import SettingsPage from "./pages/SettingsPage.vue";
import AICreatorPage from "./pages/AICreatorPage.vue";

export const routes = [
  { path: "/", name: "Dashboard", component: DashboardPage },
  { path: "/jobs", name: "Jobs", component: JobsPage },
  { path: "/files", name: "Files", component: FilesPage },
  { path: "/materials", name: "Materials", component: MaterialsPage },
  { path: "/manual", name: "Manual Control", component: ManualControlPage },
  { path: "/settings", name: "Settings", component: SettingsPage },
  { path: "/ai-creator", name: "AI Creator", component: AICreatorPage },
];

export default createRouter({ history: createWebHistory(), routes });
