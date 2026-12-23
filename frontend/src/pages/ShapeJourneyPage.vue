<script setup lang="ts">
import { ref, watch } from "vue";
import { RouterLink } from "vue-router";
import DashboardChat from "../components/DashboardChat.vue";
import ShapeJourneyExample from "../components/ShapeJourneyExample.vue";
import { useShapeJourneyStore } from "../stores/shapeJourney";

const journey = useShapeJourneyStore();
const draft = ref(journey.idea);
watch(() => journey.idea, (idea) => { draft.value = idea; });

function keepIdea() {
  const value = draft.value.trim();
  if (value) journey.idea = value;
}
</script>

<template>
  <main class="mx-auto max-w-5xl space-y-5">
    <header>
      <p class="text-xs font-semibold uppercase tracking-wider text-slate-400">Idea to cut path</p>
      <h2 class="mt-1 text-2xl font-semibold">Shape Buddy</h2>
      <p class="mt-1 text-sm text-slate-400">Explore your idea, review the results and choose what to save.</p>
    </header>

    <div class="rounded-lg border border-amber-500/40 bg-amber-900/20 p-4 text-sm" role="status">
      <strong>Preview only:</strong> Shape Buddy is not connected yet. No ideas are sent or designs generated.
      <RouterLink class="underline underline-offset-2" to="/files">Upload or paste an SVG in Files</RouterLink>.
    </div>

    <section class="space-y-4" aria-label="Shape Buddy conversation">
      <div class="max-w-3xl rounded-xl border border-slate-600 bg-slate-800 p-4">
        <p class="text-sm font-semibold">Shape Buddy</p>
        <p class="mt-2 text-sm">What would you like to create? Start with an idea, then refine your brief before generating candidates.</p>
      </div>
      <div v-if="journey.idea" class="ml-auto max-w-3xl rounded-xl bg-slate-700 p-4">
        <p class="text-sm font-semibold">Your idea</p>
        <p class="mt-2 whitespace-pre-wrap break-words text-sm">{{ journey.idea }}</p>
      </div>
      <form class="card space-y-2" @submit.prevent="keepIdea">
        <label for="journey-idea" class="block text-sm font-medium">Your motif idea</label>
        <textarea id="journey-idea" v-model="draft" maxlength="4000" rows="3" class="input w-full resize-y"
                  placeholder="Describe your idea"></textarea>
        <div class="flex flex-wrap items-center justify-between gap-2">
          <p class="text-xs text-slate-400">Kept in this tab only; lost on reload. Do not enter sensitive information.</p>
          <button class="btn" :disabled="!draft.trim() || draft.trim() === journey.idea">Keep idea in preview</button>
        </div>
      </form>
      <ShapeJourneyExample />
    </section>

    <details>
      <summary class="cursor-pointer text-sm text-slate-400 underline underline-offset-2">Open previous AI design chat</summary>
      <p class="my-2 text-sm text-slate-400">The existing chat and its locally stored history remain available separately from Shape Buddy.</p>
      <DashboardChat />
    </details>
  </main>
</template>
