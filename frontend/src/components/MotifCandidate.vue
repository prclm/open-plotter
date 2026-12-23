<script setup lang="ts">
import { computed, onUnmounted, ref, watch } from "vue";
import { api } from "../api/client";
import { motifs, type Artifact, type Candidate } from "../api/motifs";
import type { Material, Preview } from "../api/types";
import ImageViewer from "./ImageViewer.vue";
import SvgPreview from "./SvgPreview.vue";

const props = defineProps<{ candidate: Candidate; sessionId: string; generationId: string; revision: number; title: string; busy: boolean; materials: Material[] }>();
const emit = defineEmits<{ reprocess: [candidateId: string] }>();
const selectedRunId = ref("");
watch(() => props.candidate.processing_runs.map((item) => item.id).join(","), () => {
  const runs = props.candidate.processing_runs;
  if (!runs.some((item) => item.id === selectedRunId.value)) selectedRunId.value = runs[runs.length - 1]?.id ?? "";
}, { immediate: true });
const run = computed(() => props.candidate.processing_runs.find((item) => item.id === selectedRunId.value));
const runNumber = computed(() => props.candidate.processing_runs.findIndex((item) => item.id === selectedRunId.value) + 1);
const runValid = computed(() => !run.value || (
  run.value.session_id === props.sessionId && run.value.generation_id === props.generationId
  && run.value.candidate_id === props.candidate.id && run.value.brief_revision === props.revision
));
function belongs(item: Artifact, runId: string | null): boolean {
  return item.session_id === props.sessionId && item.generation_id === props.generationId
    && item.candidate_id === props.candidate.id && item.run_id === runId && item.brief_revision === props.revision;
}
const associationsValid = computed(() => {
  const current = run.value;
  return props.candidate.generation_id === props.generationId && runValid.value
    && (!props.candidate.raw_image || belongs(props.candidate.raw_image, null))
    && (!current || (current.artifacts.every((item) => belongs(item, current.id))
      && (!current.diagnostic.artifact || belongs(current.diagnostic.artifact, current.id))));
});
const rawImage = computed(() => associationsValid.value ? props.candidate.raw_image : null);
const images = ref<Record<string, string>>({});
const imageErrors = ref<Record<string, string>>({});
const diagnosticsOpen = ref(false);
const view = ref<"filled" | "outline">("filled");
const viewing = ref<{ kind: "filled" | "outline" | "image"; label: string; id?: string } | null>(null);
const preview = ref<Preview | null>(null);
const svg = ref("");
const svgUrl = ref("");
const previewArtifactId = ref("");
const previewError = ref("");
const materialId = ref<number | null>(null);
const color = ref("#000000");
const previewBackground = computed(() => {
  const value = Number.parseInt(color.value.slice(1), 16);
  const brightness = ((value >> 16) * 299 + ((value >> 8) & 255) * 587 + (value & 255) * 114) / 1000;
  return brightness < 140 ? "#ffffff" : "#1e293b";
});
const filename = ref("");
const saving = ref(false);
const showSave = ref(false);
const loading = ref(false);
const error = ref("");
const saved = ref("");
let request = 0;
const urls = new Set<string>();
let previewPromise: Promise<void> | null = null;
let loadingArtifactId = "";

function artifact(kind: string): Artifact | undefined {
  return associationsValid.value ? run.value?.artifacts.find((item) => item.kind === kind && item.state === "available") : undefined;
}

async function image(item: Artifact | null | undefined) {
  if (!item || item.state !== "available" || images.value[item.id] || imageErrors.value[item.id]) return;
  const generation = request;
  try {
    const blob = await motifs.artifact(item.id);
    if (blob.type.split(";")[0] !== "image/png") throw new Error("The image artifact is not a PNG.");
    if (generation !== request) return;
    const url = URL.createObjectURL(blob);
    urls.add(url);
    images.value = { ...images.value, [item.id]: url };
  } catch (e) {
    if (generation === request) imageErrors.value = { ...imageErrors.value, [item.id]: (e as Error).message };
  }
}

function reset() {
  request++;
  for (const url of urls) URL.revokeObjectURL(url);
  urls.clear();
  images.value = {};
  imageErrors.value = {};
  viewing.value = null;
  preview.value = null;
  svg.value = "";
  svgUrl.value = "";
  previewArtifactId.value = "";
  previewError.value = "";
  previewPromise = null;
  loadingArtifactId = "";
  saved.value = "";
  error.value = "";
  showSave.value = false;
  loading.value = false;
}

watch(() => run.value?.id, reset);
watch(() => [rawImage.value?.id, run.value?.id], () => {
  void image(rawImage.value);
}, { immediate: true });

function selectMaterial() {
  const material = props.materials.find((item) => item.id === materialId.value);
  color.value = material?.color && /^#[0-9a-f]{6}$/i.test(material.color) ? material.color : "#000000";
}

function showDiagnostics(event: Event) {
  diagnosticsOpen.value = (event.target as HTMLDetailsElement).open;
}

watch(() => [diagnosticsOpen.value, run.value?.id, artifact("mask")?.id, run.value?.diagnostic.artifact?.id], () => {
  if (diagnosticsOpen.value && associationsValid.value) {
    void image(artifact("mask"));
    void image(run.value?.diagnostic.artifact);
  }
});

async function loadPreview() {
  const item = artifact("svg");
  if (!item || previewArtifactId.value === item.id) return;
  if (previewPromise) {
    if (loadingArtifactId === item.id) return previewPromise;
    await previewPromise;
    return loadPreview();
  }
  const current = request;
  loading.value = true;
  previewError.value = "";
  const promise = (async () => {
    try {
      const blob = await motifs.artifact(item.id);
      if (blob.type.split(";")[0] !== "image/svg+xml") throw new Error("The design artifact is not an SVG.");
      const code = await blob.text();
      const result = await api.previewCode(code);
      if (current !== request || artifact("svg")?.id !== item.id) return;
      const url = URL.createObjectURL(blob);
      urls.add(url);
      svg.value = code;
      svgUrl.value = url;
      previewArtifactId.value = item.id;
      preview.value = result;
    } catch (e) {
      if (current === request) previewError.value = (e as Error).message || "Could not prepare the SVG preview.";
    } finally {
      if (current === request) loading.value = false;
    }
  })();
  loadingArtifactId = item.id;
  previewPromise = promise;
  await promise;
  if (previewPromise === promise) {
    previewPromise = null;
    loadingArtifactId = "";
  }
}

watch(() => artifact("svg")?.id, () => { void loadPreview(); }, { immediate: true });

async function prepareSave() {
  if (saving.value) return;
  error.value = "";
  saved.value = "";
  await loadPreview();
  if (!preview.value || !svg.value || artifact("svg")?.id !== previewArtifactId.value) return;
  filename.value = `${props.title.trim() || `candidate-${props.candidate.ordinal}`}.svg`;
  showSave.value = true;
}

async function save() {
  if (!preview.value || !svg.value || artifact("svg")?.id !== previewArtifactId.value || !filename.value.trim() || saving.value) return;
  saving.value = true;
  error.value = "";
  try {
    const file = await api.createFileFromCode(filename.value.trim(), svg.value);
    saved.value = `Saved ${file.name}. Find it in Files.`;
    showSave.value = false;
  } catch (e) {
    error.value = (e as Error).message || "Could not save this design.";
  } finally {
    saving.value = false;
  }
}

function finding(value: unknown): string {
  return typeof value === "string" ? value : JSON.stringify(value);
}

onUnmounted(reset);
</script>

<template>
  <article class="card min-w-0 space-y-3">
    <div>
      <h3 class="font-semibold">Candidate {{ candidate.ordinal }}</h3>
      <p class="text-xs text-slate-400">Status: {{ candidate.state }}<span v-if="run"> · Run {{ runNumber }} · Brief {{ run.brief_revision }}</span></p>
      <p v-if="candidate.error_message" class="text-sm text-rose-400" role="alert">{{ candidate.error_message }}</p>
    </div>
    <p v-if="!associationsValid" class="text-sm text-rose-400" role="alert">Artifact or processing-run association is invalid; preview and save are disabled.</p>
    <label v-if="candidate.processing_runs.length > 1" class="block text-sm">Processing run
      <select v-model="selectedRunId" class="input ml-2">
        <option v-for="(item, index) in candidate.processing_runs" :key="item.id" :value="item.id">Run {{ index + 1 }} · {{ item.state }}</option>
      </select>
    </label>
    <div class="flex flex-wrap gap-2">
      <button v-for="item in (['filled', 'outline'] as const)" :key="item" type="button" class="btn capitalize"
              :class="view === item ? 'ring-2 ring-sky-300 ring-offset-2 ring-offset-slate-800' : 'btn-ghost'"
              :aria-pressed="view === item" @click="view = item">{{ item === 'filled' ? 'Filled design' : 'Cut paths' }}</button>
    </div>
    <p class="text-sm font-medium">{{ view === 'filled' ? 'Filled SVG' : 'Open Plotter cut paths' }}</p>
    <div class="flex aspect-square items-center justify-center rounded border border-slate-600 p-2 text-slate-800" :style="{ backgroundColor: previewBackground }">
      <button v-if="svgUrl && preview && artifact('svg')?.id === previewArtifactId" type="button"
              class="flex h-full w-full items-center justify-center rounded focus-visible:outline focus-visible:outline-2 focus-visible:outline-sky-600"
              :aria-label="`Open candidate ${candidate.ordinal} ${view === 'filled' ? 'filled design' : 'cut paths'} full screen`"
              @click="viewing = { kind: view, label: `Candidate ${candidate.ordinal} ${view === 'filled' ? 'filled design' : 'cut paths'}` }">
        <div v-if="view === 'filled'" class="h-full w-full"
             :style="{ backgroundColor: color, maskImage: `url('${svgUrl}')`, maskSize: 'contain', maskPosition: 'center', maskRepeat: 'no-repeat' }"></div>
        <SvgPreview v-else :preview="preview" :stroke-color="color" class="h-full w-full border-0" :style="{ backgroundColor: previewBackground }" />
      </button>
      <span v-else class="rounded bg-white px-2 text-sm">{{ loading ? 'Preparing SVG preview…' : 'SVG preview unavailable' }}</span>
    </div>
    <p v-if="previewError" class="text-sm text-rose-400" role="alert">{{ previewError }}
      <button type="button" class="underline" :disabled="loading" @click="loadPreview">Retry preview</button>
    </p>
    <div class="flex flex-wrap items-end gap-3 text-sm">
      <label>Material
        <select v-model="materialId" class="input ml-1" @change="selectMaterial">
          <option :value="null">Custom color</option>
          <option v-for="material in materials" :key="material.id" :value="material.id">
            {{ material.name }}{{ material.color ? '' : ' (no color)' }}
          </option>
        </select>
      </label>
      <label>Preview color
        <input v-model="color" type="color" :aria-label="`Preview color for candidate ${candidate.ordinal}`" @input="materialId = null" />
      </label>
    </div>
    <p v-if="materialId !== null && !materials.find((item) => item.id === materialId)?.color" class="text-xs text-slate-400">
      This material has no color; black is shown. Set a color in Settings.
    </p>
    <p class="text-xs text-slate-400">Color is for preview only; it does not change the saved SVG or cut settings.</p>
    <details v-if="run && associationsValid" @toggle="showDiagnostics">
      <summary class="cursor-pointer text-sm text-amber-400">
        {{ run.findings.issues.length }} issues · {{ run.findings.warnings.length }} warnings · {{ run.check_status }}
      </summary>
      <div class="mt-2 space-y-2 text-sm">
        <p>Findings and measurements are approximate, not a guarantee of cuttability.</p>
        <ul class="list-disc space-y-1 pl-5">
          <li v-for="(item, i) in run.findings.issues" :key="`i${i}`">Issue: {{ finding(item) }}</li>
          <li v-for="(item, i) in run.findings.warnings" :key="`w${i}`">Warning: {{ finding(item) }}</li>
        </ul>
        <p v-if="run.error_message" role="alert">{{ run.error_message }}</p>
        <div class="flex flex-wrap gap-2">
          <button v-if="rawImage && images[rawImage.id]" type="button" class="btn btn-ghost"
                  @click="viewing = { kind: 'image', id: rawImage.id, label: `Original image for candidate ${candidate.ordinal}` }">Original image</button>
          <button v-if="artifact('mask') && images[artifact('mask')!.id]" type="button" class="btn btn-ghost"
                  @click="viewing = { kind: 'image', id: artifact('mask')!.id, label: `Mask for candidate ${candidate.ordinal}` }">Mask</button>
        </div>
        <p v-if="rawImage && imageErrors[rawImage.id]" role="alert">{{ imageErrors[rawImage.id] }}</p>
        <p v-if="artifact('mask') && imageErrors[artifact('mask')!.id]" role="alert">{{ imageErrors[artifact('mask')!.id] }}</p>
        <p>Diagnostic: {{ run.diagnostic.state }}<span v-if="run.diagnostic.reason"> — {{ run.diagnostic.reason }}</span></p>
        <button v-if="run.diagnostic.artifact && images[run.diagnostic.artifact.id]" type="button"
                class="block w-full rounded focus-visible:outline focus-visible:outline-2 focus-visible:outline-sky-400"
                :aria-label="`Open diagnostic for candidate ${candidate.ordinal} full screen`"
                @click="viewing = { kind: 'image', id: run.diagnostic.artifact.id, label: `Diagnostic for candidate ${candidate.ordinal}` }">
          <img :src="images[run.diagnostic.artifact.id]" :alt="`Diagnostic for candidate ${candidate.ordinal}`" class="w-full rounded bg-white" />
        </button>
        <p v-if="run.diagnostic.artifact && imageErrors[run.diagnostic.artifact.id]" role="alert">{{ imageErrors[run.diagnostic.artifact.id] }}</p>
      </div>
    </details>
    <button v-if="rawImage" type="button" class="btn btn-ghost" :disabled="busy || loading || saving"
            @click="emit('reprocess', candidate.id)">Reprocess locally</button>
    <button v-if="artifact('svg') && !showSave" type="button" class="btn" :disabled="loading || saving" @click="prepareSave">
      {{ loading ? 'Preparing preview…' : 'Save' }}
    </button>
    <p v-if="showSave && artifact('svg')?.id !== previewArtifactId" class="text-sm text-rose-400" role="alert">
      This artifact is no longer available or associated with this run. Saving is disabled.
    </p>
    <div v-if="showSave && preview && artifact('svg')?.id === previewArtifactId" class="space-y-2 border-t border-slate-600 pt-3">
      <p class="text-sm font-semibold">Open Plotter cut-path preview</p>
      <SvgPreview :preview="preview" />
      <p class="text-xs text-slate-400">{{ preview.width_mm.toFixed(1) }} × {{ preview.height_mm.toFixed(1) }} mm. Inspect before cutting.</p>
      <label :for="`filename-${candidate.id}`" class="block text-sm">File name</label>
      <input :id="`filename-${candidate.id}`" v-model="filename" class="input w-full" maxlength="255" />
      <div class="flex gap-2">
        <button class="btn" :disabled="saving || !filename.trim()" @click="save">Confirm save</button>
        <button class="btn btn-ghost" :disabled="saving" @click="showSave = false">Cancel</button>
      </div>
    </div>
    <p v-if="saved" class="text-sm" role="status">{{ saved }}</p>
    <p v-if="error" class="text-sm text-rose-400" role="alert">{{ error }}</p>
    <ImageViewer v-if="viewing?.kind === 'filled' && associationsValid && svgUrl" :src="svgUrl" :mask-color="color"
                 :background="previewBackground" :label="viewing.label" @close="viewing = null" />
    <ImageViewer v-else-if="viewing?.kind === 'outline' && associationsValid && preview" :preview="preview" :stroke-color="color"
                 :background="previewBackground" :label="viewing.label" @close="viewing = null" />
    <ImageViewer v-else-if="viewing?.kind === 'image' && viewing.id && associationsValid && images[viewing.id]" :src="images[viewing.id]"
                 :label="viewing.label" @close="viewing = null" />
  </article>
</template>
