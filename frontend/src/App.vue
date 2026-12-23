<script setup lang="ts">
import { RouterLink, RouterView, useRoute } from "vue-router";
import { onMounted, onUnmounted, ref, computed } from "vue";
import StatusBadge from "./components/StatusBadge.vue";
import { routes } from "./router";
import { usePlotterStore } from "./stores/plotter";
import { getAppName } from "./api/client";

const store = usePlotterStore();
store.start();
const route = useRoute();
const online = ref(navigator.onLine);
const showDropdown = ref(false);
const app_name = ref(getAppName());
const updateOnline = () => { online.value = navigator.onLine; };

onMounted(() => {
  window.addEventListener("online", updateOnline);
  window.addEventListener("offline", updateOnline);
  window.addEventListener("storage", (e) => {
    if (e.key === "kutsail.appName") {
      app_name.value = getAppName();
    }
  });
});
onUnmounted(() => {
  window.removeEventListener("online", updateOnline);
  window.removeEventListener("offline", updateOnline);
  window.removeEventListener("storage", (e) => {
    if (e.key === "kutsail.appName") {
      app_name.value = getAppName();
    }
  });
});

const currentRouteName = computed(() => route.name);
const isMobile = computed(() => window.innerWidth < 640);

const toggleDropdown = () => {
  showDropdown.value = !showDropdown.value;
};

const closeDropdown = () => {
  showDropdown.value = false;
};
</script>

<template>
  <div class="mx-auto max-w-6xl p-4">
    <header class="mb-4 flex flex-wrap items-center justify-between gap-3">
      <h1 class="text-xl font-bold">{{ app_name }} <span class="text-sm font-normal text-slate-400">{{ store.status?.model }}</span></h1>
      <div class="relative flex-1 justify-end">
        <nav class="flex flex-wrap items-center gap-1 text-sm" aria-label="Main navigation" :class="{ 'justify-end': !isMobile }">
          <RouterLink v-for="r in routes" :key="r.path" v-show="!isMobile || showDropdown" :to="r.path"
                      class="rounded px-3 py-3 hover:bg-slate-700 sm:py-1.5"
                      active-class="bg-slate-700 font-medium" @click="closeDropdown">{{ r.name }}</RouterLink>
        </nav>
        <button v-if="isMobile" @click="toggleDropdown"
                class="ml-3 rounded px-3 py-2 text-sm hover:bg-slate-700 sm:py-1.5"
                :class="{ 'bg-slate-700': showDropdown }" aria-label="Toggle navigation menu">
          {{ currentRouteName || "Menu" }}
          <span class="ml-1">▼</span>
        </button>
      </div>
      <StatusBadge :ok="store.wsConnected" ok-text="Backend online" off-text="Backend offline" />
    </header>
    <p v-if="!online" class="mb-3 rounded bg-amber-900 p-3 text-sm" role="alert">
      Your device is offline. Plotter control requires a network connection.
    </p>
    <p v-if="store.error" class="mb-3 rounded bg-rose-900 p-2 text-sm" role="alert" @click="store.error = null">{{ store.error }}</p>
    <RouterView />
  </div>
</template>
