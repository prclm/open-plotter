<script setup lang="ts">
import { onMounted, ref } from "vue";
import { api } from "../api/client";
import type { SerialPort } from "../api/types";
import { usePlotterStore } from "../stores/plotter";
import StatusBadge from "./StatusBadge.vue";

const store = usePlotterStore();
const ports = ref<SerialPort[]>([]);
const selected = ref("");
const baud = ref(9600);
const busy = ref(false);
const err = ref("");

async function load() {
  try { ports.value = await api.ports(); if (!selected.value && ports.value.length) selected.value = ports.value[0].device; }
  catch (e) { err.value = (e as Error).message; }
}

async function toggle() {
  busy.value = true; err.value = "";
  try {
    store.status = store.status?.connected ? await api.disconnect() : await api.connect(selected.value, baud.value);
  } catch (e) { err.value = (e as Error).message; }
  busy.value = false;
}

onMounted(load);
</script>

<template>
  <div class="card space-y-3">
    <div class="flex items-center justify-between">
      <h2 class="font-semibold">Serial connection</h2>
      <StatusBadge :ok="!!store.status?.connected" />
    </div>
    <div class="flex flex-wrap items-center gap-2">
      <select v-model="selected" class="input max-w-full" :disabled="store.status?.connected" aria-label="Serial port">
        <option v-for="p in ports" :key="p.device" :value="p.device">{{ p.device }} - {{ p.description }}</option>
      </select>
      <input v-model.number="baud" type="number" class="input w-24" :disabled="store.status?.connected" aria-label="Baud rate" />
      <button class="btn btn-ghost" :disabled="store.status?.connected" @click="load">Refresh</button>
      <button class="btn" :disabled="busy || (!store.status?.connected && !selected)" @click="toggle">
        {{ store.status?.connected ? "Disconnect" : "Connect" }}
      </button>
    </div>
    <p v-if="err" class="text-sm text-rose-400">{{ err }}</p>
  </div>
</template>
