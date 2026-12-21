import assert from "node:assert/strict";
import test from "node:test";
import {
  applyTheme, defaultTheme, loadTheme, resetTheme, saveTheme, THEME_STORAGE_KEY,
  generatedVariables, validServerThemes, validVariables,
} from "../src/theme.ts";
import tailwindConfig from "../tailwind.config.js";

test("themed Tailwind colors preserve opaque and translucent utilities", () => {
  const color = tailwindConfig.theme.extend.colors.slate[700];
  assert.equal(color({ opacityValue: "var(--tw-bg-opacity)" }), "var(--app-surface-raised)");
  assert.equal(color({ opacityValue: "0.5" }), "color-mix(in srgb, var(--app-surface-raised) 50%, transparent)");
});

test("only allowlisted hex colors are accepted", () => {
  assert.deepEqual(validVariables({ "--app-bg": "#123", "--app-text": "#abcdef80" }), {
    "--app-bg": "#123", "--app-text": "#abcdef80",
  });
  for (const value of [
    { "--other": "#123" }, { "--app-bg": "url(https://example.com)" },
    { "--app-bg": "#123; color: red" }, { "--app-bg": "var(--x)" },
    { "--app-bg": "#12345" }, { "--app-bg": 123 }, [], null,
    JSON.parse('{"__proto__":"#123"}'),
  ]) assert.equal(validVariables(value), null);
});

test("generated drafts contain only valid nonempty variable objects", () => {
  assert.deepEqual(generatedVariables('{"--app-bg":"#123","--app-text":"#abcdef80"}'),
    { "--app-bg": "#123", "--app-text": "#abcdef80" });
  for (const content of [
    "{}", "[]", "not json", '{"--other":"#fff"}', '{"--app-bg":"url(x)"}',
    '{"--app-bg":"#123; color:red"}', '{"--app-bg":123}', '```json\n{"--app-bg":"#fff"}\n```',
  ]) assert.equal(generatedVariables(content), null);
});

test("server themes are treated as untrusted data", () => {
  assert.deepEqual(validServerThemes([
    { id: "blue", name: "Blue", variables: { "--app-bg": "#123" } },
    { id: "../escape", name: "Escape", variables: {} },
    { id: "bad", name: "Bad", variables: { "--app-bg": "url(x)" } },
    { id: "bad2", name: "", variables: {} },
  ]), [{ id: "blue", name: "Blue", variables: { "--app-bg": "#123" } }]);
});

test("saved selection is validated, restored, and reset safely", () => {
  let stored = null;
  globalThis.localStorage = {
    getItem: (key) => key === THEME_STORAGE_KEY ? stored : null,
    setItem: (_key, value) => { stored = value; },
    removeItem: () => { stored = null; },
  };
  const selection = {
    themeId: "blue", themeVariables: { "--app-bg": "#123" }, overrides: { "--app-text": "#fff" },
  };
  assert.equal(saveTheme(selection), true);
  assert.deepEqual(loadTheme(), selection);
  stored = '{"themeId":"blue","themeVariables":{"--app-bg":"url(x)"},"overrides":{}}';
  assert.deepEqual(loadTheme(), defaultTheme());
  stored = "{";
  assert.deepEqual(loadTheme(), defaultTheme());
  assert.equal(resetTheme(), true);
  assert.deepEqual(loadTheme(), defaultTheme());
  globalThis.localStorage = {
    getItem: () => { throw Error("blocked"); },
    setItem: () => { throw Error("blocked"); },
    removeItem: () => { throw Error("blocked"); },
  };
  assert.deepEqual(loadTheme(), defaultTheme());
  assert.equal(saveTheme(selection), false);
  assert.equal(resetTheme(), false);
});

test("applying a preview replaces previous values and local overrides win", () => {
  const properties = new Map();
  globalThis.document = { documentElement: { style: {
    setProperty: (name, value) => properties.set(name, value),
    removeProperty: (name) => properties.delete(name),
  } } };
  applyTheme({
    themeId: "blue", themeVariables: { "--app-bg": "#123", "--app-text": "#000" },
    overrides: { "--app-text": "#fff" },
  });
  assert.deepEqual(Object.fromEntries(properties), { "--app-bg": "#123", "--app-text": "#fff" });
  applyTheme(defaultTheme());
  assert.equal(properties.size, 0);
  applyTheme({ themeVariables: { "--app-bg": "url(x)" }, overrides: {} });
  assert.equal(properties.size, 0);
});
