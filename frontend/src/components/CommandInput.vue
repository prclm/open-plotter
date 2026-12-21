<script setup lang="ts">
import { ref } from "vue";
import { api } from "../api/client";
import { usePlotterStore } from "../stores/plotter";

const store = usePlotterStore();
const text = ref("");
const err = ref("");
const history: string[] = [];
let idx = 0;

async function send() {
  const cmd = text.value.trim();
  if (!cmd) return;
  err.value = "";
  try { await api.send(cmd); history.push(cmd); idx = history.length; text.value = ""; }
  catch (e) { err.value = (e as Error).message; }
}

function recall(delta: number) {
  idx = Math.max(0, Math.min(history.length, idx + delta));
  text.value = history[idx] ?? "";
}
</script>

<template>
  <form class="space-y-1" @submit.prevent="send">
    <div class="flex gap-2">
      <input v-model="text" class="input min-w-0 flex-1 font-mono" placeholder="HPGL, e.g. PU1000,1000;" aria-label="HPGL command"
             :disabled="!store.status?.connected" @keydown.up.prevent="recall(-1)" @keydown.down.prevent="recall(1)" />
      <button class="btn" :disabled="!store.status?.connected">Send</button>
    </div>
    <p v-if="err" class="text-sm text-rose-400">{{ err }}</p>
  </form>
</template>
