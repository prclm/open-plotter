<script setup lang="ts">
import { computed } from "vue";
import { api } from "../api/client";
import DashboardWidget from "../components/DashboardWidget.vue";
import ShapeJourneyPrompt from "../components/ShapeJourneyPrompt.vue";
import ProgressBar from "../components/ProgressBar.vue";
import StatusBadge from "../components/StatusBadge.vue";
import { usePlotterStore } from "../stores/plotter";

const store = usePlotterStore();
const s = computed(() => store.status);
const active = computed(() => store.queue.active);
async function act(fn: () => Promise<unknown>) {
  try { await fn(); } catch (e) { store.error = (e as Error).message; }
}
</script>

<template>
  <div class="space-y-4">
    <ShapeJourneyPrompt />
    <div class="grid grid-cols-2 gap-4 lg:grid-cols-3">
      <DashboardWidget title="Plotter" :hint="s ? `${s.model}${s.port ? ' on ' + s.port : ''}` : ''">
        <StatusBadge :ok="!!s?.connected" />
      </DashboardWidget>
      <DashboardWidget title="Current speed" :value="s?.speed" hint="last VS sent" />
      <DashboardWidget title="Current pressure" :value="s?.force" hint="last FS sent" />
      <DashboardWidget title="Active job" :value="active?.name ?? 'idle'">
        <template v-if="active">
          {{ active.name }}<ProgressBar class="mt-2" :value="active.progress" :total="active.total" />
          <div class="mt-2 flex flex-wrap gap-2">
            <button v-if="active.state === 'running'" class="btn btn-ghost" @click="act(api.pause)">Pause</button>
            <button v-if="active.state === 'paused'" class="btn" @click="act(api.resume)">Resume</button>
            <button class="btn btn-danger" @click="act(api.cancel)">Stop</button>
          </div>
        </template>
      </DashboardWidget>
      <DashboardWidget title="Last job" :value="s?.last_job ?? store.queue.last?.name" :hint="store.queue.last?.state" />
      <DashboardWidget title="Queue length" :value="s?.queue_length ?? store.queue.queued.length" />
    </div>

    <p v-if="s?.last_error" class="text-sm text-rose-400">Last error: {{ s.last_error }}</p>
  </div>
</template>
