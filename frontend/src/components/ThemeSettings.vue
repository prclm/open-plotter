<script setup lang="ts">
import { computed, onMounted, onUnmounted, reactive, ref } from "vue";
import { api } from "../api/client";
import {
  applyTheme, defaultTheme, loadTheme, resetTheme, saveTheme, THEME_VARIABLES,
  validServerThemes, validVariables,
} from "../theme";
import type { ServerTheme, ThemeSelection, ThemeVariable } from "../theme";
import type { ThemeValues } from "../theme";
import ThemeChat from "./ThemeChat.vue";

const applied = ref(loadTheme());
const selected = ref(applied.value.themeId);
const overrides = reactive<Partial<Record<ThemeVariable, string>>>({ ...applied.value.overrides });
const themes = ref<ServerTheme[]>([]);
const error = ref("");
const message = ref("");
const previewing = ref(false);
const generated = ref<ThemeSelection | null>(null);

const unavailableSelection = computed(() => Boolean(
  selected.value &&
  selected.value !== applied.value.themeId &&
  !themes.value.some((theme) => theme.id === selected.value)
));

const candidate = computed<ThemeSelection | null>(() => {
  const entries = Object.entries(overrides).filter(([, value]) => value !== "");
  const values = validVariables(Object.fromEntries(entries));
  if (!values || unavailableSelection.value) return null;
  const found = themes.value.find((theme) => theme.id === selected.value);
  const themeVariables = found?.variables ??
    (selected.value === applied.value.themeId ? applied.value.themeVariables : {});
  return { themeId: selected.value, themeVariables, overrides: values };
});

async function loadThemes() {
  try {
    themes.value = validServerThemes(await api.themes());
    error.value = "";
  } catch {
    error.value = "Could not load server themes. Your saved theme remains available.";
  }
}

function preview() {
  if (!candidate.value) return;
  generated.value = null;
  applyTheme(candidate.value);
  previewing.value = true;
  message.value = "Preview only; apply to save it in this browser.";
}

function apply() {
  if (!candidate.value) return;
  if (!saveTheme(candidate.value)) {
    error.value = "Could not save the theme in this browser. Check your storage settings.";
    return;
  }
  generated.value = null;
  applied.value = candidate.value;
  applyTheme(applied.value);
  previewing.value = false;
  error.value = "";
  message.value = "Theme applied in this browser.";
}

function reset() {
  if (!resetTheme()) {
    error.value = "Could not reset the saved theme. Check your storage settings.";
    return;
  }
  applied.value = defaultTheme();
  generated.value = null;
  selected.value = "";
  for (const { name } of THEME_VARIABLES) delete overrides[name];
  applyTheme(applied.value);
  previewing.value = false;
  error.value = "";
  message.value = "Default theme restored.";
}

function previewGenerated(values: ThemeValues) {
  if (!candidate.value) return;
  generated.value = { ...candidate.value, overrides: { ...candidate.value.overrides, ...values } };
  applyTheme(generated.value);
  previewing.value = true;
  message.value = "Generated theme preview only; accept it to save in this browser.";
}

function acceptGenerated() {
  if (!generated.value) return;
  if (!saveTheme(generated.value)) {
    error.value = "Could not save the theme in this browser. Check your storage settings.";
    return;
  }
  applied.value = generated.value;
  selected.value = applied.value.themeId;
  for (const { name } of THEME_VARIABLES) {
    if (applied.value.overrides[name]) overrides[name] = applied.value.overrides[name];
    else delete overrides[name];
  }
  applyTheme(applied.value);
  generated.value = null;
  previewing.value = false;
  error.value = "";
  message.value = "Generated theme accepted in this browser.";
}

function cancelGenerated() {
  if (!generated.value) return;
  generated.value = null;
  applyTheme(applied.value);
  previewing.value = false;
  message.value = "Generated preview discarded.";
}

onMounted(loadThemes);
onUnmounted(() => { if (previewing.value) applyTheme(applied.value); });
</script>

<template>
  <section class="card space-y-3">
    <h2 class="font-semibold">Appearance</h2>
    <p class="text-sm text-slate-400">Choose a server theme and optional local color overrides. Changes affect only this browser.</p>
    <div class="flex flex-wrap items-end gap-2">
      <label class="space-y-1">
        <span class="block text-sm">Server theme</span>
        <select v-model="selected" class="input">
          <option value="">Default</option>
          <option v-if="applied.themeId && !themes.some((theme) => theme.id === applied.themeId)" :value="applied.themeId">
            Saved theme (unavailable on server)
          </option>
          <option v-for="theme in themes" :key="theme.id" :value="theme.id">{{ theme.name }}</option>
        </select>
      </label>
      <button type="button" class="btn btn-ghost" @click="loadThemes">Refresh themes</button>
    </div>
    <div class="grid gap-2 sm:grid-cols-2">
      <label v-for="variable in THEME_VARIABLES" :key="variable.name" class="space-y-1 text-sm">
        <span class="block">{{ variable.label }} <span class="text-slate-400">{{ variable.name }}</span></span>
        <input v-model="overrides[variable.name]" class="input w-full" placeholder="Use theme value" spellcheck="false" />
      </label>
    </div>
    <p class="text-xs text-slate-400">Leave blank to use the theme value. Colors must be hex, for example #123 or #112233.</p>
    <p v-if="!candidate" class="text-sm text-rose-400" role="alert">
      {{ unavailableSelection ? "Selected server theme is unavailable. Choose another theme before previewing or applying." : "Enter valid hex colors before previewing or applying." }}
    </p>
    <div class="flex flex-wrap gap-2">
      <button type="button" class="btn btn-ghost" :disabled="!candidate" @click="preview">Preview</button>
      <button type="button" class="btn" :disabled="!candidate" @click="apply">Apply</button>
      <button type="button" class="btn btn-ghost" @click="reset">Reset to default</button>
    </div>
    <p v-if="error" class="text-sm text-rose-400" role="alert">{{ error }}</p>
    <p v-if="message" class="text-sm" role="status">{{ message }}</p>
    <ThemeChat :can-preview="!!candidate" :can-accept="!!generated"
               @preview="previewGenerated" @accept="acceptGenerated" @cancel="cancelGenerated" />
  </section>
</template>
