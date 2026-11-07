<script setup lang="ts">
import type { ConvertParams, Material } from "../api/types";

const params = defineModel<ConvertParams>({ required: true });
const props = defineProps<{ materials: Material[] }>();

function applyMaterial() {
  const m = props.materials.find((x) => x.id === params.value.material_id);
  if (!m) return;
  if (m.speed) params.value.speed = m.speed;
  if (m.force !== null) params.value.force = m.force;
  params.value.overcut_mm = m.overcut_mm;
}
</script>

<template>
  <div class="grid grid-cols-2 gap-3 text-sm">
    <label class="space-y-1"><span class="text-slate-400">Scale</span>
      <input v-model.number="params.scale" type="number" min="0.01" step="0.1" class="input w-full" /></label>
    <label class="space-y-1"><span class="text-slate-400">Rotate (deg)</span>
      <input v-model.number="params.rotate_deg" type="number" step="90" class="input w-full" /></label>
    <label class="space-y-1"><span class="text-slate-400">Offset X (mm)</span>
      <input v-model.number="params.offset_x_mm" type="number" min="0" class="input w-full" /></label>
    <label class="space-y-1"><span class="text-slate-400">Offset Y (mm)</span>
      <input v-model.number="params.offset_y_mm" type="number" min="0" class="input w-full" /></label>
    <label class="space-y-1"><span class="text-slate-400">Speed (VS)</span>
      <input v-model.number="params.speed" type="number" min="1" max="80" class="input w-full" /></label>
    <label class="space-y-1"><span class="text-slate-400">Force (FS)</span>
      <input v-model.number="params.force" type="number" min="0" max="500" class="input w-full" /></label>
    <label class="space-y-1"><span class="text-slate-400">Overcut (mm)</span>
      <input v-model.number="params.overcut_mm" type="number" min="0" max="10" step="0.1" class="input w-full" /></label>
    <label class="space-y-1"><span class="text-slate-400">Material</span>
      <select v-model="params.material_id" class="input w-full" @change="applyMaterial">
        <option :value="null">None</option>
        <option v-for="m in materials" :key="m.id" :value="m.id">{{ m.name }} ({{ m.width_mm }} mm)</option>
      </select></label>
    <label class="flex items-center gap-2"><input v-model="params.mirror_x" type="checkbox" /> Mirror X</label>
    <label class="flex items-center gap-2"><input v-model="params.mirror_y" type="checkbox" /> Mirror Y</label>
  </div>
</template>
