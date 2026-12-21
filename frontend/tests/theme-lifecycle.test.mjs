import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";
import test from "node:test";
import { parse, compileScript } from "@vue/compiler-sfc";
import ts from "typescript";
import * as vue from "vue";
import * as theme from "../src/theme.ts";

test("generated themes are previewed without saving and require explicit acceptance", async () => {
  const data = new Map();
  const properties = new Map();
  globalThis.localStorage = {
    getItem: (key) => data.get(key) ?? null,
    setItem: (key, value) => data.set(key, value),
    removeItem: (key) => data.delete(key),
  };
  globalThis.document = { documentElement: { style: {
    setProperty: (key, value) => properties.set(key, value),
    removeProperty: (key) => properties.delete(key),
  } } };
  const source = await readFile(new URL("../src/components/ThemeSettings.vue", import.meta.url), "utf8");
  const script = compileScript(parse(source).descriptor, { id: "theme-test" }).content;
  const code = ts.transpileModule(script, { compilerOptions: { module: ts.ModuleKind.CommonJS } }).outputText;
  const module = { exports: {} };
  const require = (name) => {
    if (name === "vue") return vue;
    if (name === "../api/client") return { api: { themes: async () => [] } };
    if (name === "../theme") return theme;
    if (name === "./ThemeChat.vue") return { default: {} };
    throw new Error(`Unexpected import: ${name}`);
  };
  new Function("require", "module", "exports", code)(require, module, module.exports);
  const component = module.exports.default;
  component.render = () => null;
  const renderer = vue.createRenderer({
    createComment: () => ({}), insert: () => {}, remove: () => {},
    parentNode: () => null, nextSibling: () => null,
  });
  const app = renderer.createApp(component);
  const state = app.mount({}).$.setupState;
  await vue.nextTick();

  state.previewGenerated({ "--app-bg": "#123" });
  assert.equal(properties.get("--app-bg"), "#123");
  assert.equal(data.has(theme.THEME_STORAGE_KEY), false);
  state.cancelGenerated();
  assert.equal(properties.has("--app-bg"), false);
  assert.equal(data.has(theme.THEME_STORAGE_KEY), false);

  state.previewGenerated({ "--app-bg": "#456" });
  state.acceptGenerated();
  assert.deepEqual(theme.loadTheme().overrides, { "--app-bg": "#456" });
  assert.equal(state.overrides["--app-bg"], "#456");
  state.previewGenerated({ "--app-bg": "#789" });
  globalThis.localStorage.setItem = () => { throw new Error("storage unavailable"); };
  state.apply();
  assert.equal(state.generated.overrides["--app-bg"], "#789");
  assert.equal(properties.get("--app-bg"), "#789");
  assert.deepEqual(theme.loadTheme().overrides, { "--app-bg": "#456" });
  assert.match(state.error, /Could not save/);
  state.cancelGenerated();
  assert.equal(state.generated, null);
  assert.equal(properties.get("--app-bg"), "#456");

  state.previewGenerated({ "--app-bg": "#789" });
  state.apply();
  globalThis.localStorage.setItem = (key, value) => data.set(key, value);
  state.apply();
  assert.equal(state.generated, null);
  assert.equal(properties.get("--app-bg"), "#456");
  assert.deepEqual(theme.loadTheme().overrides, { "--app-bg": "#456" });
  state.previewGenerated({ "--app-bg": "#789" });
  app.unmount();
  assert.equal(properties.get("--app-bg"), "#456");
  assert.deepEqual(theme.loadTheme().overrides, { "--app-bg": "#456" });
});
