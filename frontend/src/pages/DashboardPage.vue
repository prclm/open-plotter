<script setup lang="ts">
import { computed, ref, watch } from "vue";
import { api } from "../api/client";
import DashboardWidget from "../components/DashboardWidget.vue";
import DashboardChat from "../components/DashboardChat.vue";
import ManualControls from "../components/ManualControls.vue";
import ProgressBar from "../components/ProgressBar.vue";
import StatusBadge from "../components/StatusBadge.vue";
import SvgPreview from "../components/SvgPreview.vue";
import type { Preview } from "../api/types";
import { usePlotterStore } from "../stores/plotter";

const store = usePlotterStore();
const s = computed(() => store.status);
const active = computed(() => store.queue.active);
const preview = ref<Preview | null>(null);
const previewError = ref("");
const loadingPreview = ref(false);
const resultOverlay = ref(0);
let previewRequest = 0;

watch(() => active.value?.id, async () => {
  const request = ++previewRequest;
  const job = active.value;
  preview.value = null;
  previewError.value = "";
  resultOverlay.value = 0;
  if (!job?.file_id) {
    loadingPreview.value = false;
    return;
  }

  loadingPreview.value = true;
  try {
    const result = await api.preview(job.file_id, job.params);
    if (request === previewRequest) preview.value = result;
  } catch (e) {
    if (request === previewRequest) previewError.value = (e as Error).message;
  } finally {
    if (request === previewRequest) loadingPreview.value = false;
  }
}, { immediate: true });

const progressPreview = computed<Preview | null>(() => {
  const job = active.value;
  if (!preview.value || !job) return null;
  const totalSegments = preview.value.paths.reduce((total, path) => total + Math.max(0, path.length - 1), 0);
  let segmentsLeft = job.total ? Math.floor(totalSegments * Math.min(1, job.progress / job.total)) : 0;
  const paths = preview.value.paths.flatMap((path) => {
    const segments = Math.min(segmentsLeft, Math.max(0, path.length - 1));
    segmentsLeft -= segments;
    return segments ? [path.slice(0, segments + 1)] : [];
  });
  return { ...preview.value, paths };
});

const progressPercent = computed(() => active.value?.total
  ? Math.min(100, Math.round(active.value.progress / active.value.total * 100))
  : 0);
</script>

<template>
  <div class="space-y-4">
    <div class="grid grid-cols-2 gap-4 lg:grid-cols-3">
      <DashboardWidget title="Plotter" :hint="s ? `${s.model}${s.port ? ' on ' + s.port : ''}` : ''">
        <StatusBadge :ok="!!s?.connected" />
      </DashboardWidget>
      <DashboardWidget title="Current speed" :value="s?.speed" hint="last VS sent" />
      <DashboardWidget title="Current pressure" :value="s?.force" hint="last FS sent" />
      <DashboardWidget title="Active job" :value="active?.name ?? 'idle'">
        <template v-if="active">{{ active.name }}<ProgressBar class="mt-2" :value="active.progress" :total="active.total" /></template>
      </DashboardWidget>
      <DashboardWidget title="Last job" :value="s?.last_job ?? store.queue.last?.name" :hint="store.queue.last?.state" />
      <DashboardWidget title="Queue length" :value="s?.queue_length ?? store.queue.queued.length" />
    </div>
    <section v-if="active" class="card space-y-3">
      <div>
        <h2 class="font-semibold">Current job preview</h2>
        <p class="text-xs text-slate-400">Estimated plotted trace: {{ progressPercent }}%</p>
      </div>
      <div v-if="progressPreview" class="relative">
        <SvgPreview :preview="progressPreview" stroke="#0284c7" />
        <div class="pointer-events-none absolute inset-0 overflow-hidden"
             :style="{ clipPath: `inset(0 ${100 - resultOverlay}% 0 0)` }">
          <SvgPreview class="h-72 w-full" :preview="preview" stroke="#0f172a" />
        </div>
      </div>
      <p v-else-if="loadingPreview" class="text-sm text-slate-400">Loading job preview…</p>
      <p v-else-if="previewError" class="text-sm text-rose-400">{{ previewError }}</p>
      <p v-else class="text-sm text-slate-400">A file preview is not available for this job.</p>
      <label v-if="preview" class="flex items-center gap-3 text-sm">
        <span class="shrink-0">Complete result overlay</span>
        <input v-model.number="resultOverlay" class="w-full accent-sky-500" type="range" min="0" max="100"
               aria-label="Complete result overlay" />
        <span class="w-10 text-right tabular-nums">{{ resultOverlay }}%</span>
      </label>
    </section>
    <ManualControls />
    <DashboardChat />
    <p v-if="s?.last_error" class="text-sm text-rose-400">Last error: {{ s.last_error }}</p>
  </div>
</template>
