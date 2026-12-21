<script setup lang="ts">
import type { Job } from "../api/types";
import ProgressBar from "./ProgressBar.vue";

defineProps<{ jobs: Job[]; removable?: boolean; historyActions?: boolean }>();
defineEmits<{
  (e: "remove", id: number): void;
  (e: "replot", job: Job): void;
  (e: "edit", job: Job): void;
  (e: "delete", id: number): void;
}>();

const colors: Record<string, string> = {
  done: "text-emerald-400", failed: "text-rose-400", cancelled: "text-slate-400",
  running: "text-sky-400", paused: "text-amber-400", queued: "text-slate-300",
};
const fmt = (t: number | null) => (t ? new Date(t * 1000).toLocaleString() : "-");
</script>

<template>
  <div class="overflow-x-auto">
  <table class="w-full min-w-[42rem] text-left text-sm">
    <thead class="text-xs uppercase text-slate-400">
      <tr><th class="py-1">#</th><th>Name</th><th>State</th><th class="w-40">Progress</th><th>Started</th><th class="text-right">Actions</th></tr>
    </thead>
    <tbody>
      <tr v-for="j in jobs" :key="j.id" class="border-t border-slate-700">
        <td class="py-1.5">{{ j.id }}</td>
        <td>{{ j.name }}<div v-if="j.error" class="text-xs text-rose-400">{{ j.error }}</div></td>
        <td :class="colors[j.state]">{{ j.state }}</td>
        <td><ProgressBar :value="j.progress" :total="j.total" /></td>
        <td class="text-xs text-slate-400">{{ fmt(j.started_at) }}</td>
        <td class="text-right">
          <button v-if="removable && j.state === 'queued'" class="btn btn-ghost" @click="$emit('remove', j.id)">Remove</button>
          <template v-if="historyActions">
            <button v-if="j.file_id !== null" class="btn btn-ghost" @click="$emit('replot', j)">Replot</button>
            <button v-if="j.file_id !== null" class="btn btn-ghost" @click="$emit('edit', j)">Edit</button>
            <button v-if="['done', 'cancelled', 'failed'].includes(j.state)" class="btn btn-ghost text-rose-400"
                    @click="$emit('delete', j.id)">Delete</button>
          </template>
        </td>
      </tr>
      <tr v-if="!jobs.length"><td colspan="6" class="py-3 text-slate-500">No jobs.</td></tr>
    </tbody>
  </table>
  </div>
</template>
