<script setup lang="ts">
import { onMounted, reactive, ref, watch } from "vue";
import { api } from "../api/client";
import type { ConvertParams, FileRecord, Material, Preview } from "../api/types";
import SvgPreview from "../components/SvgPreview.vue";
import TransformForm from "../components/TransformForm.vue";
import { usePlotterStore } from "../stores/plotter";

const store = usePlotterStore();
const files = ref<FileRecord[]>([]);
const materials = ref<Material[]>([]);
const selected = ref<FileRecord | null>(null);
const preview = ref<Preview | null>(null);
const msg = ref("");
const err = ref("");
const pastedName = ref("pasted.svg");
const svgCode = ref("");
let previewRequest = 0;
const params = reactive<ConvertParams>({
  scale: 1, rotate_deg: 0, mirror_x: false, mirror_y: false, offset_x_mm: 0, offset_y_mm: 0,
  speed: 30, force: 100, material_id: null, overcut_mm: 0,
});

const materialWidth = () => materials.value.find((m) => m.id === params.material_id)?.width_mm ?? null;
const materialColor = () => materials.value.find((m) => m.id === params.material_id)?.color ?? null;

async function load() { [files.value, materials.value] = await Promise.all([api.files(), api.materials()]); }

function loadJobSource() {
  const job = store.sourceJob;
  if (!job) return;
  store.sourceJob = null;
  const file = files.value.find((f) => f.id === job.file_id);
  if (!file) {
    err.value = "The source file for this job is no longer available.";
    return;
  }
  selected.value = file;
  msg.value = `Settings loaded from job #${job.id}. Review them before plotting.`;
  Object.assign(params, {
    scale: 1, rotate_deg: 0, mirror_x: false, mirror_y: false, offset_x_mm: 0, offset_y_mm: 0,
    speed: 30, force: 100, material_id: null, overcut_mm: 0,
  }, job.params);
}

async function upload(e: Event) {
  const f = (e.target as HTMLInputElement).files?.[0];
  if (!f) return;
  err.value = "";
  try { selected.value = await api.upload(f); await load(); } catch (x) { err.value = (x as Error).message; }
}

async function savePastedSvg() {
  err.value = msg.value = "";
  try {
    selected.value = await api.createFileFromCode(pastedName.value.trim() || "pasted.svg", svgCode.value);
    svgCode.value = "";
    await load();
  } catch (x) { err.value = (x as Error).message; }
}

async function refreshPreview() {
  const request = ++previewRequest;
  const file = selected.value;
  preview.value = null;
  err.value = "";
  if (!file) return;
  try {
    const result = await api.preview(file.id, params);
    if (request === previewRequest) preview.value = result;
  } catch (x) {
    if (request === previewRequest) err.value = (x as Error).message;
  }
}

async function plot() {
  if (!selected.value) return;
  err.value = msg.value = "";
  try { const j = await api.createJob(selected.value.id, params); msg.value = `Queued job #${j.id}`; await store.refreshQueue(); }
  catch (x) { err.value = (x as Error).message; }
}

async function remove(f: FileRecord) {
  err.value = "";
  try {
    await api.deleteFile(f.id);
    if (selected.value?.id === f.id) { selected.value = null; preview.value = null; }
    await load();
  } catch (x) { err.value = (x as Error).message; }
}

watch([selected, () => ({ ...params })], refreshPreview, { deep: true });
onMounted(() => load().then(loadJobSource).catch((x) => { err.value = (x as Error).message; }));
</script>

<template>
  <div class="grid gap-4 lg:grid-cols-3">
    <section class="card space-y-3">
      <h2 class="font-semibold">Files</h2>
      <input type="file" accept=".svg,image/svg+xml" class="max-w-full text-sm" @change="upload" />
      <div class="space-y-2 border-t border-slate-700 pt-3">
        <h3 class="text-sm font-medium">Paste SVG code</h3>
        <input v-model="pastedName" class="input w-full" aria-label="Pasted SVG file name" placeholder="pasted.svg" />
        <textarea v-model="svgCode" class="input min-h-32 w-full font-mono text-xs"
                  aria-label="SVG code" placeholder="&lt;svg ...&gt;"></textarea>
        <button class="btn" :disabled="!svgCode.trim()" @click="savePastedSvg">Save SVG</button>
      </div>
      <ul class="space-y-1 text-sm">
        <li v-for="f in files" :key="f.id" class="flex items-center justify-between rounded px-2 py-1"
            :class="selected?.id === f.id ? 'bg-slate-700' : 'hover:bg-slate-700/50'">
          <button class="flex-1 text-left" @click="selected = f">{{ f.name }}
            <span class="text-xs text-slate-400">{{ f.width_mm.toFixed(0) }}x{{ f.height_mm.toFixed(0) }} mm</span></button>
          <button class="text-rose-400" aria-label="Delete file" @click="remove(f)">x</button>
        </li>
        <li v-if="!files.length" class="text-slate-500">No files yet.</li>
      </ul>
    </section>
    <section class="card space-y-3 lg:col-span-2">
      <h2 class="font-semibold">{{ selected ? selected.name : "Select a file" }}</h2>
      <template v-if="selected">
        <SvgPreview :preview="preview" :material-width-mm="materialWidth()" :material-color="materialColor()" />
        <p v-if="preview" class="text-xs text-slate-400">{{ preview.width_mm.toFixed(1) }} x {{ preview.height_mm.toFixed(1) }} mm</p>
        <TransformForm :model-value="params" :materials="materials" />
        <div class="flex items-center gap-3">
          <button class="btn" :disabled="!preview || !store.status?.connected" @click="plot">Plot</button>
          <span v-if="!store.status?.connected" class="text-xs text-amber-400">Connect the plotter first</span>
          <span v-if="msg" class="text-sm text-emerald-400">{{ msg }}</span>
        </div>
      </template>
      <p v-if="err" class="text-sm text-rose-400">{{ err }}</p>
    </section>
  </div>
</template>
