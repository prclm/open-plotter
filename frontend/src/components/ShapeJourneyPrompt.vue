<script setup lang="ts">
import { ref } from "vue";
import { useRouter } from "vue-router";
import { useShapeJourneyStore } from "../stores/shapeJourney";

const idea = ref("");
const router = useRouter();
const journey = useShapeJourneyStore();

async function openJourney() {
  const value = idea.value.trim();
  if (!value) return;
  journey.idea = value;
  await router.push("/shape-journey");
}
</script>

<template>
  <section class="buddy-card" aria-labelledby="create-design-title">
    <div class="flex items-start gap-4">
      <div class="buddy-icon" aria-hidden="true">
        <svg viewBox="0 0 32 32" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round">
          <path d="M16 4l1.8 5.2L23 11l-5.2 1.8L16 18l-1.8-5.2L9 11l5.2-1.8L16 4z" />
          <path d="M7.5 18l1 2.5L11 21.5l-2.5 1L7.5 25l-1-2.5L4 21.5l2.5-1 1-2.5zM24.5 19l.8 2.2 2.2.8-2.2.8-.8 2.2-.8-2.2-2.2-.8 2.2-.8.8-2.2z" />
        </svg>
      </div>
      <div class="min-w-0">
        <p class="text-xs font-semibold uppercase tracking-wider text-slate-400">Shape Buddy · Preview</p>
        <h2 id="create-design-title" class="mt-1 text-xl font-semibold">What would you like to create?</h2>
        <p class="mt-1 text-sm text-slate-400">Every great motif starts with an idea. Let's explore yours.</p>
      </div>
    </div>
    <form class="buddy-composer" @submit.prevent="openJourney">
      <label class="sr-only" for="dashboard-idea">Describe your motif</label>
      <textarea id="dashboard-idea" v-model="idea" maxlength="4000" rows="2"
                class="buddy-input" placeholder="Describe your idea, for example a playful fox"></textarea>
      <div class="flex justify-end">
        <button class="btn buddy-submit" :disabled="!idea.trim()">
          Explore idea <span aria-hidden="true">&rarr;</span>
        </button>
      </div>
    </form>
    <p class="text-xs text-slate-400">Preview only: Shape Buddy is not connected yet. Your idea stays in this tab until it is reloaded.</p>
  </section>
</template>

<style scoped>
.buddy-card {
  display: grid;
  gap: 1rem;
  min-width: 0;
  padding: clamp(1rem, 3vw, 1.5rem);
  border: 1px solid var(--app-border);
  border-radius: 0.875rem;
  background: var(--app-surface);
  background: linear-gradient(120deg, color-mix(in srgb, var(--app-accent) 9%, var(--app-surface)), var(--app-surface) 65%);
}

.buddy-icon {
  flex: none;
  width: 3rem;
  padding: 0.55rem;
  border: 1px solid var(--app-border);
  border-radius: 0.875rem;
  color: var(--app-text);
  background: var(--app-surface-raised);
}

.buddy-composer {
  display: grid;
  gap: 0.5rem;
  padding: 0.75rem;
  border: 1px solid var(--app-border);
  border-radius: 0.75rem;
  background: var(--app-bg);
}

.buddy-composer:focus-within {
  outline: 2px solid var(--app-text);
  outline-offset: 2px;
}

.buddy-input {
  width: 100%;
  min-height: 3.5rem;
  resize: vertical;
  border: 0;
  padding: 0.25rem;
  color: var(--app-text);
  background: transparent;
  outline: none;
}

.buddy-input::placeholder { color: var(--app-muted); opacity: 1; }
.buddy-submit { display: inline-flex; align-items: center; gap: 0.5rem; }

@media (prefers-reduced-motion: no-preference) {
  .buddy-icon { animation: buddy-appear 450ms ease-out both; }
  .buddy-submit { transition: transform 160ms ease; }
  .buddy-submit:not(:disabled):hover { transform: translateY(-2px); }
  @keyframes buddy-appear {
    from { opacity: 0; transform: translateY(3px); }
    to { opacity: 1; transform: translateY(0); }
  }
}
</style>
