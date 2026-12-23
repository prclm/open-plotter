import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";
import test from "node:test";
import { parse, compileScript } from "@vue/compiler-sfc";
import { renderToString } from "@vue/server-renderer";
import ts from "typescript";
import * as vue from "vue";

test("dashboard retains active job controls without manual controls", async () => {
  const source = await readFile(new URL("../src/pages/DashboardPage.vue", import.meta.url), "utf8");
  const script = compileScript(parse(source).descriptor, { id: "dashboard-test", inlineTemplate: true }).content;
  const code = ts.transpileModule(script, { compilerOptions: { module: ts.ModuleKind.CommonJS } }).outputText;
  const store = { status: null, queue: { active: null, last: null, queued: [] }, error: null };
  const widget = { setup: (_, { slots }) => () => vue.h("section", slots.default?.()) };
  const imports = {
    "../api/client": { api: {
      pause: () => { throw new Error("unexpected command"); },
      resume: () => { throw new Error("unexpected command"); },
      cancel: () => { throw new Error("unexpected command"); },
    } },
    "../components/DashboardWidget.vue": widget,
    "../components/ShapeJourneyPrompt.vue": { render: () => vue.h("div", "Shape Buddy") },
    "../components/ProgressBar.vue": { render: () => vue.h("div") },
    "../components/StatusBadge.vue": { render: () => vue.h("span") },
    "../stores/plotter": { usePlotterStore: () => store },
  };
  const module = { exports: {} };
  const require = (name) => {
    if (name === "vue") return vue;
    if (name in imports) return imports[name];
    throw new Error(`Unexpected import: ${name}`);
  };
  new Function("require", "module", "exports", code)(require, module, module.exports);
  const render = () => renderToString(vue.createSSRApp(module.exports.default));

  const idle = await render();
  assert.match(idle, /Shape Buddy/);
  assert.doesNotMatch(idle, /Manual controls|>Pause<|>Resume<|>Stop</);

  store.queue.active = { name: "Test", state: "running", progress: 0, total: 1 };
  const running = await render();
  assert.match(running, />Pause</);
  assert.match(running, />Stop</);
  assert.doesNotMatch(running, />Resume</);

  store.queue.active.state = "paused";
  const paused = await render();
  assert.match(paused, />Resume</);
  assert.match(paused, />Stop</);
  assert.doesNotMatch(paused, />Pause</);
});
