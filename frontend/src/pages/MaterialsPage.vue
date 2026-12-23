<script setup lang="ts">
import { onMounted, reactive, ref } from "vue";
import { api } from "../api/client";
import type { Material } from "../api/types";

const materials = ref<Material[]>([]);
const mat = reactive({ name: "", width_mm: 500, speed: 30, force: 100, overcut_mm: 0 });
const err = ref("");

async function load() {
  try { materials.value = await api.materials(); }
  catch (e) { err.value = (e as Error).message; }
}
const guard = async (fn: () => Promise<unknown>) => { err.value = ""; try { await fn(); await load(); } catch (e) { err.value = (e as Error).message; } };

onMounted(load);
</script>

<template>
  <div class="space-y-4">
    <section class="card space-y-3">
      <h2 class="font-semibold">Materials</h2>
      <ul class="text-sm">
        <li v-for="m in materials" :key="m.id" class="flex justify-between border-t border-slate-700 py-1">
          <span>{{ m.name }} - {{ m.width_mm }} mm, speed {{ m.speed ?? "-" }}, force {{ m.force ?? "-" }}</span>
          <button class="text-rose-400" @click="guard(() => api.deleteMaterial(m.id))">Delete</button>
        </li>
      </ul>
      <form class="flex flex-wrap items-end gap-2 text-sm" @submit.prevent="guard(() => api.addMaterial({ ...mat }))">
        <label>Name<input v-model="mat.name" required class="input ml-1 w-36" /></label>
        <label>Width mm<input v-model.number="mat.width_mm" type="number" min="1" class="input ml-1 w-20" /></label>
        <label>Speed<input v-model.number="mat.speed" type="number" min="1" max="80" class="input ml-1 w-16" /></label>
        <label>Force<input v-model.number="mat.force" type="number" min="0" max="500" class="input ml-1 w-16" /></label>
        <button class="btn">Add</button>
      </form>
    </section>
    <p v-if="err" class="text-sm text-rose-400">{{ err }}</p>
  </div>
</template>
