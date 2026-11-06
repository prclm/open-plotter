<script setup lang="ts">
defineProps<{ ok: boolean; okText?: string; offText?: string }>();
</script>

<template>
  <span class="inline-flex items-center gap-1.5 rounded-full px-2.5 py-0.5 text-xs font-medium"
        :class="ok ? 'bg-emerald-900 text-emerald-300' : 'bg-rose-900 text-rose-300'">
    <span class="h-2 w-2 rounded-full" :class="ok ? 'bg-emerald-400' : 'bg-rose-400'" />
    {{ ok ? (okText ?? "Connected") : (offText ?? "Disconnected") }}
  </span>
</template>
