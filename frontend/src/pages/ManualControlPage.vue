<script setup lang="ts">
import { api } from "../api/client";
import CommandInput from "../components/CommandInput.vue";
import ConnectionPanel from "../components/ConnectionPanel.vue";
import ManualControls from "../components/ManualControls.vue";
import TerminalView from "../components/TerminalView.vue";
import { usePlotterStore } from "../stores/plotter";

const store = usePlotterStore();
const presets = ["IN;", "PA;", "PU;", "PU0,0;", "!PG;"];
const send = (c: string) => api.send(c).catch((e) => (store.error = e.message));
</script>

<template>
  <div class="space-y-4">
    <ConnectionPanel />
    <ManualControls />
    <section class="card space-y-3">
      <h2 class="font-semibold">HPGL terminal</h2>
      <TerminalView />
      <CommandInput />
      <div class="flex flex-wrap gap-2">
        <button v-for="c in presets" :key="c" class="btn btn-ghost font-mono" :disabled="!store.status?.connected" @click="send(c)">{{ c }}</button>
      </div>
    </section>
  </div>
</template>
