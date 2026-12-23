import { createRouter, createWebHistory } from "vue-router";
import DashboardPage from "./pages/DashboardPage.vue";
import ShapeJourneyPage from "./pages/ShapeJourneyPage.vue";
import FilesPage from "./pages/FilesPage.vue";
import JobsPage from "./pages/JobsPage.vue";
import ManualControlPage from "./pages/ManualControlPage.vue";
import SettingsPage from "./pages/SettingsPage.vue";

export const routes = [
  { path: "/", name: "Dashboard", component: DashboardPage },
  { path: "/shape-journey", name: "Shape Buddy", component: ShapeJourneyPage },
  { path: "/jobs", name: "Jobs", component: JobsPage },
  { path: "/files", name: "Files", component: FilesPage },
  { path: "/manual", name: "Manual Control", component: ManualControlPage },
  { path: "/settings", name: "Settings", component: SettingsPage },
];

export default createRouter({ history: createWebHistory(), routes });
