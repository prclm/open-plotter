<script setup lang="ts">
import { api } from "../api/client";
import JobTable from "../components/JobTable.vue";
import { usePlotterStore } from "../stores/plotter";

const store = usePlotterStore();
const act = async (fn: () => Promise<unknown>) => { try { await fn(); } catch (e) { store.error = (e as Error).message; } };
</script>

<template>
  <div class="space-y-4">
    <div class="flex flex-wrap gap-2">
      <button class="btn" :disabled="!store.queue.last" @click="act(api.replot)">Replot last job</button>
      <template v-if="store.queue.active">
        <button v-if="store.queue.active.state === 'running'" class="btn btn-ghost" @click="act(api.pause)">Pause</button>
        <button v-else class="btn" @click="act(api.resume)">Resume</button>
        <button class="btn btn-danger" @click="act(api.cancel)">Cancel</button>
      </template>
    </div>
    <section class="card"><h2 class="mb-2 font-semibold">Active &amp; queued</h2>
      <JobTable :jobs="[...(store.queue.active ? [store.queue.active] : []), ...store.queue.queued]" removable
                @remove="(id) => act(() => api.removeJob(id))" />
    </section>
    <section class="card"><h2 class="mb-2 font-semibold">History</h2><JobTable :jobs="store.history" /></section>
  </div>
</template>
