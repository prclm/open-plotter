<script setup lang="ts">
import { onMounted, reactive, ref } from "vue";
import { api, getApiKey, setApiKey } from "../api/client";
import type { Material, Webhook } from "../api/types";
import { usePlotterStore } from "../stores/plotter";
import ThemeSettings from "../components/ThemeSettings.vue";

const store = usePlotterStore();
const apiKey = ref(getApiKey());
const materials = ref<Material[]>([]);
const hooks = ref<Webhook[]>([]);
const mat = reactive<{ name: string; width_mm: number; speed: number; force: number; overcut_mm: number; color: string | null }>(
  { name: "", width_mm: 500, speed: 30, force: 100, overcut_mm: 0, color: null },
);
const hook = reactive({ url: "", events: "job.done,job.failed", secret: "" });
const err = ref("");

async function load() {
  try { [materials.value, hooks.value] = await Promise.all([api.materials(), api.webhooks()]); }
  catch (e) { err.value = (e as Error).message; }
}
const guard = async (fn: () => Promise<unknown>) => { err.value = ""; try { await fn(); await load(); } catch (e) { err.value = (e as Error).message; } };

onMounted(load);
</script>

<template>
  <div class="space-y-4">
    <ThemeSettings />

    <section class="card space-y-2">
      <h2 class="font-semibold">API key</h2>
      <div class="flex gap-2">
        <input v-model="apiKey" type="password" class="input min-w-0 flex-1" placeholder="X-API-Key (if enabled on the server)" />
        <button class="btn" @click="setApiKey(apiKey); store.start(); load()">Save</button>
      </div>
      <p class="text-xs text-slate-400">Stored in this browser only. Reload the page after changing it.</p>
    </section>

    <section class="card space-y-3">
      <h2 class="font-semibold">Materials</h2>
      <ul class="text-sm">
        <li v-for="m in materials" :key="m.id" class="flex flex-wrap items-center justify-between gap-2 border-t border-slate-700 py-1">
          <span>{{ m.name }} - {{ m.width_mm }} mm, speed {{ m.speed ?? "-" }}, force {{ m.force ?? "-" }}</span>
          <div class="flex items-center gap-2">
            <label v-if="m.color">Color
              <input type="color" :value="m.color" :aria-label="`Color for ${m.name}`"
                     @change="guard(() => api.updateMaterialColor(m.id, ($event.target as HTMLInputElement).value))" />
            </label>
            <button v-if="m.color" type="button" class="btn btn-ghost" :aria-label="`Clear color for ${m.name}`" @click="guard(() => api.updateMaterialColor(m.id, null))">Clear color</button>
            <button v-else type="button" class="btn btn-ghost" :aria-label="`Set color for ${m.name}`" @click="guard(() => api.updateMaterialColor(m.id, '#000000'))">Set color</button>
            <button type="button" class="text-rose-400" @click="guard(() => api.deleteMaterial(m.id))">Delete</button>
          </div>
        </li>
      </ul>
      <form class="flex flex-wrap items-end gap-2 text-sm" @submit.prevent="guard(() => api.addMaterial({ ...mat }))">
        <label>Name<input v-model="mat.name" required class="input ml-1 w-36" /></label>
        <label>Width mm<input v-model.number="mat.width_mm" type="number" min="1" class="input ml-1 w-20" /></label>
        <label>Speed<input v-model.number="mat.speed" type="number" min="1" max="80" class="input ml-1 w-16" /></label>
        <label>Force<input v-model.number="mat.force" type="number" min="0" max="500" class="input ml-1 w-16" /></label>
        <label class="flex items-center gap-1"><input type="checkbox" :checked="mat.color !== null" @change="mat.color = ($event.target as HTMLInputElement).checked ? '#000000' : null" /> Set color</label>
        <label v-if="mat.color !== null">Color <input v-model="mat.color" type="color" /></label>
        <button class="btn">Add</button>
      </form>
    </section>

    <section class="card space-y-3">
      <h2 class="font-semibold">Webhooks</h2>
      <ul class="text-sm">
        <li v-for="w in hooks" :key="w.id" class="flex justify-between border-t border-slate-700 py-1">
          <span>{{ w.url }} <span class="text-slate-400">[{{ w.events }}]</span></span>
          <button class="text-rose-400" @click="guard(() => api.deleteWebhook(w.id))">Delete</button>
        </li>
      </ul>
      <form class="flex flex-wrap gap-2 text-sm" @submit.prevent="guard(() => api.addWebhook(hook.url, hook.events, hook.secret))">
        <input v-model="hook.url" type="url" required placeholder="https://..." class="input min-w-0 flex-1" />
        <input v-model="hook.events" aria-label="Comma-separated webhook event topics" class="input w-56" />
        <input v-model="hook.secret" type="password" placeholder="secret (optional)" class="input w-40" />
        <button class="btn">Add</button>
      </form>
    </section>
    <p v-if="err" class="text-sm text-rose-400">{{ err }}</p>
  </div>
</template>
