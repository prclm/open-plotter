<script setup lang="ts">
import { computed } from "vue";
import type { Preview } from "../api/types";

const props = defineProps<{ preview: Preview | null; materialWidthMm?: number | null; materialColor?: string | null; strokeColor?: string }>();

// plotter Y points up, SVG Y points down
const view = computed(() => {
  const w = Math.max(props.preview?.width_mm ?? 0, props.materialWidthMm ?? 0, 1);
  const h = Math.max(props.preview?.height_mm ?? 0, 1);
  return { w, h };
});
const d = computed(() => {
  const h = view.value.h;
  return (props.preview?.paths ?? [])
    .map((p) => p.map(([x, y], i) => `${i ? "L" : "M"}${x.toFixed(2)},${(h - y).toFixed(2)}`).join(" "))
    .join(" ");
});
const lineColor = computed(() => {
  if (props.strokeColor) return props.strokeColor;
  const color = props.materialColor;
  if (!color || !/^#[0-9a-f]{6}$/i.test(color)) return "#0f172a";
  const value = Number.parseInt(color.slice(1), 16);
  const brightness = ((value >> 16) * 299 + ((value >> 8) & 255) * 587 + (value & 255) * 114) / 1000;
  return brightness < 140 ? "#ffffff" : "#0f172a";
});
</script>

<template>
  <svg :viewBox="`0 0 ${view.w} ${view.h}`" class="h-72 w-full rounded border border-slate-700 bg-white" preserveAspectRatio="xMinYMin meet">
    <rect v-if="materialWidthMm" :width="materialWidthMm" :height="view.h" :fill="materialColor || '#e2e8f0'" />
    <path :d="d" fill="none" :stroke="lineColor" :stroke-width="view.w / 400" />
  </svg>
</template>
