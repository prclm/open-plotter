<script setup lang="ts">
import { reactive, ref } from "vue";

type View = "image" | "mask" | "paths";
const views: { id: View; label: string }[] = [
  { id: "image", label: "Image" },
  { id: "mask", label: "Mask" },
  { id: "paths", label: "Cut paths" },
];
const candidates = reactive([
  { id: 1, title: "Playful fox", saving: false, view: "image" as View, filename: "playful-fox-1.svg", issues: [] as string[], warnings: ["Small cutout: approximately 0.24 mm.", "Inspect the design before cutting."] },
  { id: 2, title: "Curious fox", saving: false, view: "image" as View, filename: "curious-fox-2.svg", issues: ["Separate parts detected."], warnings: ["Inspect the design before cutting."] },
  { id: 3, title: "Sitting fox", saving: false, view: "image" as View, filename: "sitting-fox-3.svg", issues: [] as string[], warnings: ["Inspect the design before cutting."] },
]);
const visible = ref(false);
</script>

<template>
  <section class="space-y-4 rounded-xl border border-slate-600 bg-slate-800 p-4 sm:p-5" aria-labelledby="example-title">
    <div class="flex flex-wrap items-start justify-between gap-3">
      <div>
        <h3 id="example-title" class="font-semibold">See how candidate review could work</h3>
        <p class="mt-1 text-sm text-slate-400">Explore a sample conversation and candidate cards while the service is being developed.</p>
      </div>
      <button type="button" class="btn btn-ghost" :aria-expanded="visible" aria-controls="journey-example"
              @click="visible = !visible">{{ visible ? "Hide example" : "Show example" }}</button>
    </div>
    <div v-if="visible" id="journey-example" class="space-y-5">
      <p class="rounded-lg border border-slate-600 bg-slate-900 p-3 text-sm" role="note">
        <strong>Illustrative example.</strong> These are placeholder drawings and sample findings, not generated designs or real validation results. No files are saved.
      </p>
      <div class="ml-auto max-w-xl rounded-xl bg-slate-700 p-3 text-sm">
        <p class="font-semibold">You</p>
        <p class="mt-1">A playful sitting fox</p>
      </div>
      <div class="space-y-2 text-sm">
        <p class="font-semibold">Shape Buddy <span class="font-normal text-slate-400">· example</span></p>
        <p>Here are three directions to explore. Compare the image, mask and cut paths for each candidate, then save any you like individually.</p>
      </div>
      <div class="grid gap-3 md:grid-cols-3">
        <article v-for="candidate in candidates" :key="candidate.id"
                 class="min-w-0 rounded-xl border border-slate-600 bg-slate-900 p-3">
          <div class="mb-3">
            <div>
              <h4 class="font-semibold">{{ candidate.title }}</h4>
              <p class="text-xs text-slate-400">Candidate {{ candidate.id }} · example</p>
            </div>
          </div>
          <div class="flex flex-wrap gap-1" :aria-label="`Views for ${candidate.title}`">
            <button v-for="view in views" :key="view.id" type="button"
                    class="rounded px-2 py-1 text-xs focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2"
                    :class="candidate.view === view.id ? 'bg-slate-700 font-semibold' : 'hover:bg-slate-700/50'"
                    :aria-pressed="candidate.view === view.id" @click="candidate.view = view.id">{{ view.label }}</button>
          </div>
          <div class="my-3 flex aspect-square items-center justify-center rounded-lg border border-slate-600 bg-white p-4">
            <svg viewBox="0 0 120 120" role="img" :aria-label="`${candidate.title}: example ${views.find((view) => view.id === candidate.view)?.label}`" class="h-full w-full">
              <path d="M25 92 Q16 77 25 62 L20 25 L42 39 Q60 31 78 39 L100 25 L95 62 Q104 78 95 92 Q85 108 60 108 Q35 108 25 92 Z"
                    :fill="candidate.view === 'paths' ? 'none' : candidate.view === 'mask' ? '#111827' : '#c67c46'"
                    stroke="#111827" :stroke-width="candidate.view === 'paths' ? 1.5 : 2" />
              <path d="M43 69 Q60 83 77 69 Q75 92 60 96 Q45 92 43 69 Z"
                    :fill="candidate.view === 'paths' ? 'none' : candidate.view === 'mask' ? '#fff' : '#fff1de'"
                    stroke="#111827" stroke-width="1.5" />
              <circle cx="45" cy="58" r="2" fill="#111827" />
              <circle cx="75" cy="58" r="2" fill="#111827" />
              <path d="M56 77 L64 77 L60 81 Z" fill="#111827" />
            </svg>
          </div>
          <details class="text-sm">
            <summary class="cursor-pointer rounded text-amber-400 focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2">
              {{ candidate.issues.length }} issues · {{ candidate.warnings.length }} warnings
            </summary>
            <div class="mt-2 space-y-2">
              <p class="text-xs text-slate-400">Example diagnostic image unavailable. Findings and measurements are illustrative and approximate.</p>
              <ul class="list-disc space-y-1 pl-5">
                <li v-for="issue in candidate.issues" :key="issue">Issue: {{ issue }}</li>
                <li v-for="warning in candidate.warnings" :key="warning">Warning: {{ warning }}</li>
              </ul>
            </div>
          </details>
          <button v-if="!candidate.saving" class="btn btn-ghost mt-3 w-full" type="button"
                  :aria-label="`Save ${candidate.title}`" @click="candidate.saving = true">Save</button>
          <div v-else class="mt-3 space-y-2 border-t border-slate-600 pt-3">
            <label :for="`example-name-${candidate.id}`" class="block text-xs text-slate-400">Suggested file name</label>
            <input :id="`example-name-${candidate.id}`" v-model="candidate.filename" class="input w-full" maxlength="255" />
            <p class="text-xs text-slate-400">Saving is unavailable in this example.</p>
            <div class="flex flex-wrap gap-2">
              <button class="btn" type="button" disabled>Confirm save</button>
              <button class="btn btn-ghost" type="button" @click="candidate.saving = false">Cancel</button>
            </div>
          </div>
        </article>
      </div>
      <p class="text-xs text-slate-400">Real diagnostics will be shown on demand when available. A report cannot guarantee a design is safe or suitable to cut.</p>
    </div>
  </section>
</template>
