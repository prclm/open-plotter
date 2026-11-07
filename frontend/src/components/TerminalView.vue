<script setup lang="ts">
import { nextTick, ref, watch } from "vue";
import { usePlotterStore } from "../stores/plotter";

const store = usePlotterStore();
const box = ref<HTMLElement | null>(null);

watch(() => store.terminal.length, async () => {
  await nextTick();
  if (box.value) box.value.scrollTop = box.value.scrollHeight;
});
</script>

<template>
  <div ref="box" class="h-64 overflow-y-auto rounded border border-slate-700 bg-black p-2 font-mono text-xs" role="log">
    <div v-for="(l, i) in store.terminal" :key="i" :class="l.dir === 'tx' ? 'text-sky-300' : 'text-emerald-300'">
      <span class="select-none text-slate-500">{{ l.dir === "tx" ? ">" : "<" }}</span> {{ l.text }}
    </div>
    <div v-if="!store.terminal.length" class="text-slate-500">No traffic yet.</div>
  </div>
</template>
