<script setup lang="ts">
import { RouterLink, RouterView } from "vue-router";
import { onMounted, onUnmounted, ref } from "vue";
import StatusBadge from "./components/StatusBadge.vue";
import { routes } from "./router";
import { usePlotterStore } from "./stores/plotter";

const store = usePlotterStore();
store.start();
const online = ref(navigator.onLine);
const updateOnline = () => { online.value = navigator.onLine; };
onMounted(() => {
  window.addEventListener("online", updateOnline);
  window.addEventListener("offline", updateOnline);
});
onUnmounted(() => {
  window.removeEventListener("online", updateOnline);
  window.removeEventListener("offline", updateOnline);
});
</script>

<template>
  <div class="mx-auto max-w-6xl p-4">
    <header class="mb-4 flex flex-wrap items-center justify-between gap-3">
      <h1 class="text-xl font-bold">Kutsail <span class="text-sm font-normal text-slate-400">{{ store.status?.model }}</span></h1>
      <nav class="flex flex-wrap gap-1 text-sm" aria-label="Main navigation">
        <RouterLink v-for="r in routes" :key="r.path" :to="r.path" class="rounded px-3 py-3 hover:bg-slate-700 sm:py-1.5"
                    active-class="bg-slate-700 font-medium">{{ r.name }}</RouterLink>
      </nav>
      <StatusBadge :ok="store.wsConnected" ok-text="Backend online" off-text="Backend offline" />
    </header>
    <p v-if="!online" class="mb-3 rounded bg-amber-900 p-3 text-sm" role="alert">
      Your device is offline. Plotter control requires a network connection.
    </p>
    <p v-if="store.error" class="mb-3 rounded bg-rose-900 p-2 text-sm" role="alert" @click="store.error = null">{{ store.error }}</p>
    <RouterView />
  </div>
</template>
