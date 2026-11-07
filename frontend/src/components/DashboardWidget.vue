<script setup lang="ts">
defineProps<{ title: string; value?: string | number | null; hint?: string }>();
</script>

<template>
  <div class="card">
    <div class="text-xs uppercase tracking-wide text-slate-400">{{ title }}</div>
    <div class="mt-1 text-2xl font-semibold"><slot>{{ value ?? "-" }}</slot></div>
    <div v-if="hint" class="mt-1 text-xs text-slate-400">{{ hint }}</div>
  </div>
</template>
