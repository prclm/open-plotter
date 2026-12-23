<script setup lang="ts">
import { onMounted, reactive, ref } from "vue";
import { api, getApiKey, setApiKey } from "../api/client";
import type { ChatSettings, Material, Webhook } from "../api/types";
import { usePlotterStore } from "../stores/plotter";
import ThemeSettings from "../components/ThemeSettings.vue";

const store = usePlotterStore();
const apiKey = ref(getApiKey());
const materials = ref<Material[]>([]);
const hooks = ref<Webhook[]>([]);
const ai = reactive<ChatSettings>({
  model: "", system_prompt: "", theme_system_prompt: "",
  timeout_seconds: 120, max_output_tokens: 2048,
  base_url_configured: false, api_key_configured: false,
});
const mat = reactive({ name: "", width_mm: 500, speed: 30, force: 100, overcut_mm: 0 });
const hook = reactive({ url: "", events: "job.done,job.failed", secret: "" });
const err = ref("");

async function load() {
  try {
    const [loadedMaterials, loadedHooks, loadedAi] = await Promise.all([
      api.materials(), api.webhooks(), api.chatSettings(),
    ]);
    materials.value = loadedMaterials;
    hooks.value = loadedHooks;
    Object.assign(ai, loadedAi);
  }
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
      <h2 class="font-semibold">AI chat</h2>
      <p class="text-xs text-slate-400">
        Provider URL and API key are read from the backend environment and are never returned here.
        URL {{ ai.base_url_configured ? "configured" : "not configured" }};
        API key {{ ai.api_key_configured ? "configured" : "not configured" }}.
      </p>
      <label class="block text-sm">Model
        <input v-model="ai.model" required maxlength="200" class="input mt-1 w-full" />
      </label>
      <label class="block text-sm">Motif system prompt
        <textarea v-model="ai.system_prompt" required maxlength="8000" rows="4" class="input mt-1 w-full" />
      </label>
      <label class="block text-sm">Theme system prompt
        <textarea v-model="ai.theme_system_prompt" required maxlength="8000" rows="4" class="input mt-1 w-full" />
      </label>
      <div class="flex flex-wrap gap-3 text-sm">
        <label>Timeout (seconds)
          <input v-model.number="ai.timeout_seconds" type="number" min="5" max="300" required class="input ml-1 w-24" />
        </label>
        <label>Maximum output tokens
          <input v-model.number="ai.max_output_tokens" type="number" min="1" max="2048" required class="input ml-1 w-24" />
        </label>
      </div>
      <button class="btn" @click="guard(() => api.updateChatSettings(ai))">Save AI settings</button>
      <p class="text-xs text-slate-400">Settings are stored on the backend and take effect immediately. Timeout: 5–300 seconds.</p>
    </section>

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
