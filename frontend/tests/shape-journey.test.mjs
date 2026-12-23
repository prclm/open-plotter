import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";
import test from "node:test";
import { parse, compileScript } from "@vue/compiler-sfc";
import ts from "typescript";
import * as vue from "vue";

async function mountScript(file, imports) {
  const source = await readFile(new URL(`../src/${file}`, import.meta.url), "utf8");
  const script = compileScript(parse(source).descriptor, { id: "shape-journey-test" }).content;
  const code = ts.transpileModule(script, { compilerOptions: { module: ts.ModuleKind.CommonJS } }).outputText;
  const module = { exports: {} };
  const require = (name) => {
    if (name === "vue") return vue;
    if (name in imports) return imports[name];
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
  const instance = app.mount({});
  return { app, state: instance.$.setupState };
}

test("dashboard hands off a nonempty idea without putting it in the URL", async () => {
  const journey = { idea: "" };
  const destinations = [];
  const { app, state } = await mountScript("components/ShapeJourneyPrompt.vue", {
    "vue-router": { useRouter: () => ({ push: async (path) => destinations.push(path) }) },
    "../stores/shapeJourney": { useShapeJourneyStore: () => journey },
  });
  state.idea = "  ";
  await state.openJourney();
  assert.equal(journey.idea, "");
  assert.deepEqual(destinations, []);
  state.idea = "  A sitting fox  ";
  await state.openJourney();
  assert.equal(journey.idea, "A sitting fox");
  assert.deepEqual(destinations, ["/shape-journey"]);
  app.unmount();
});

test("example supports independent save forms and view changes without external calls", async () => {
  const { app, state } = await mountScript("components/ShapeJourneyExample.vue", {});
  assert.equal(state.visible, false);
  assert.ok(state.candidates.every((candidate) => !candidate.saving));
  state.candidates[0].saving = true;
  state.candidates[1].saving = true;
  state.candidates[0].view = "mask";
  assert.equal(state.candidates[1].view, "image");
  state.candidates[0].saving = false;
  assert.equal(state.candidates[1].saving, true);
  assert.equal(state.candidates[0].view, "mask");
  app.unmount();
});
