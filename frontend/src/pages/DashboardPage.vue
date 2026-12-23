<script setup lang="ts">
import { computed } from "vue";
import { useRouter } from "vue-router";
import DashboardWidget from "../components/DashboardWidget.vue";
import ProgressBar from "../components/ProgressBar.vue";
import StatusBadge from "../components/StatusBadge.vue";
import { api } from "../api/client";
import { usePlotterStore } from "../stores/plotter";

const store = usePlotterStore();
const router = useRouter();
const s = computed(() => store.status);
const active = computed(() => store.queue.active);
const backendConnected = computed(() => store.wsConnected);
const plotterConnected = computed(() => store.status?.connected);

async function stop() {
  try { await api.cancel(); } catch (e) { store.error = (e as Error).message; }
}
</script>

<template>
  <div class="space-y-4">
    <div class="grid grid-cols-2 gap-4 lg:grid-cols-3">
      <DashboardWidget title="Status" :hint="s ? `${s.model ?? 'HELO HSP-720'}${s.port ? ' on ' + s.port : ''}` : ''">
        <div class="flex flex-wrap gap-2">
          <StatusBadge :ok="backendConnected" okText="Backend online" offText="Backend offline" />
          <StatusBadge :ok="plotterConnected" okText="Plotter connected" offText="Plotter disconnected" />
        </div>
      </DashboardWidget>
      <DashboardWidget title="Speed / Pressure" :value="s?.speed">
        <div class="text-sm text-slate-400">
          <div>Speed: {{ s?.speed ?? '-' }} (last VS sent)</div>
          <div class="mt-1">Pressure: {{ s?.force ?? '-' }} (last FS sent)</div>
        </div>
      </DashboardWidget>
      <DashboardWidget title="Active job" :value="active?.name ?? 'idle'">
        <template v-if="active">{{ active.name }}<ProgressBar class="mt-2" :value="active.progress" :total="active.total" /></template>
      </DashboardWidget>
      <DashboardWidget title="Last job" :value="s?.last_job ?? store.queue.last?.name" :hint="store.queue.last?.state" />
      <DashboardWidget title="Queue length" :value="s?.queue_length ?? store.queue.queued.length" />
    </div>
    <div class="card">
      <h3 class="font-semibold">Emergency Stop</h3>
      <p class="text-sm text-rose-400 mt-1">Stop all machine movement immediately.</p>
      <button class="btn btn-danger mt-3" @click="stop">NOT AUS (Software Stop)</button>
    </div>
    <div class="card">
      <h3 class="font-semibold">AI Creator</h3>
      <p class="text-sm text-slate-400 mt-1">Create and design with AI-powered tools.</p>
      <button class="btn mt-3" @click="router.push('/ai-creator')">Go to AI Creator</button>
    </div>
    <p v-if="s?.last_error" class="text-sm text-rose-400">Last error: {{ s.last_error }}</p>
  </div>
</template>
