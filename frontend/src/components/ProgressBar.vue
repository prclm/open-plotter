<script setup lang="ts">
import { computed } from "vue";
const props = defineProps<{ value: number; total: number }>();
const pct = computed(() => (props.total ? Math.min(100, Math.round((props.value / props.total) * 100)) : 0));
</script>

<template>
  <div
    class="h-2 w-full overflow-hidden rounded bg-slate-700"
    role="progressbar"
    aria-label="Job progress"
    aria-valuemin="0"
    aria-valuemax="100"
    :aria-valuenow="pct"
  >
    <div class="h-full bg-sky-500 transition-all" :style="{ width: pct + '%' }" />
  </div>
</template>
