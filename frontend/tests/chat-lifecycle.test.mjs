import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";
import test from "node:test";
import { parse, compileScript } from "@vue/compiler-sfc";
import ts from "typescript";
import * as vue from "vue";
import * as chat from "../src/chat.ts";

test("pending chat is not persisted on unmount or restored after clear", async () => {
  let stored = JSON.stringify([{ role: "assistant", content: "previous" }]);
  globalThis.localStorage = {
    getItem: () => stored,
    setItem: (_key, value) => { stored = value; },
  };
  let finish;
  const api = {
    chatStatus: async () => ({ enabled: true }),
    chatCompletion: () => new Promise((resolve) => { finish = resolve; }),
  };
  const source = await readFile(new URL("../src/components/DashboardChat.vue", import.meta.url), "utf8");
  const script = compileScript(parse(source).descriptor, { id: "chat-test" }).content;
  const code = ts.transpileModule(script, { compilerOptions: { module: ts.ModuleKind.CommonJS } }).outputText;
  const module = { exports: {} };
  const require = (name) => {
    if (name === "vue") return vue;
    if (name === "../api/client") return { api };
    if (name === "../chat") return chat;
    if (name === "./SvgPreview.vue") return { default: {} };
    throw new Error(`Unexpected import: ${name}`);
  };
  new Function("require", "module", "exports", code)(require, module, module.exports);
  const component = module.exports.default;
  component.render = () => null;
  const renderer = vue.createRenderer({
    createComment: () => ({}), insert: () => {}, remove: () => {},
    parentNode: () => null, nextSibling: () => null,
  });
  async function mountAndSend() {
    const app = renderer.createApp(component);
    const instance = app.mount({});
    await vue.nextTick();
    const state = instance.$.setupState;
    state.draft = "new request";
    const pending = state.send();
    return { app, state, pending };
  }

  const first = await mountAndSend();
  assert.equal(first.state.sending, true);
  assert.deepEqual(JSON.parse(stored), [{ role: "assistant", content: "previous" }]);
  first.app.unmount();
  assert.deepEqual(first.state.messages, [{ role: "assistant", content: "previous" }]);
  finish({ content: "late reply" });
  await first.pending;
  assert.deepEqual(JSON.parse(stored), [{ role: "assistant", content: "previous" }]);

  const second = await mountAndSend();
  second.state.clearChat();
  second.app.unmount();
  finish({ content: "late reply" });
  await second.pending;
  assert.deepEqual(JSON.parse(stored), []);

  const third = await mountAndSend();
  finish({ content: "reply" });
  await third.pending;
  assert.deepEqual(JSON.parse(stored), [
    { role: "user", content: "new request" },
    { role: "assistant", content: "reply" },
  ]);
  third.app.unmount();
});
