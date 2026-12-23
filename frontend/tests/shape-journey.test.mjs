import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";
import test from "node:test";
import { parse, compileScript } from "@vue/compiler-sfc";
import ts from "typescript";
import * as vue from "vue";

async function mountScript(file, imports, props = {}) {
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
  const app = renderer.createApp(component, props);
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

  function memoryStorage() {
    const values = new Map();
    return {
      get length() { return values.size; },
      key: (index) => [...values.keys()][index] ?? null,
      getItem: (key) => values.get(key) ?? null,
      setItem: (key, value) => values.set(key, String(value)),
      removeItem: (key) => values.delete(key),
    };
  }

  function pageImports(provider) {
    return {
      "vue-router": { RouterLink: {} },
      "../api/client": { ApiError: class ApiError extends Error {}, api: { materials: async () => [] } },
      "../api/motifs": { motifs: provider },
      "../components/MotifCandidate.vue": { default: {} },
      "../motifRecovery": recovery,
      "../stores/shapeJourney": { useShapeJourneyStore: () => ({ idea: "" }) },
    };
  }

  const recovery = await import("../src/motifRecovery.ts");

  function session(version = 1) {
    return {
      id: "ses_1", state: "refining", session_version: version, current_brief_revision: 1, idea: "fox",
      brief_revision: {
        approval: { state: "approved" }, work_title: { state: "unavailable" },
        brief: { subject: "fox", characteristic_features: [], pose_description: "", style: "",
          constraints: { width_mm: 100, height_mm: 100 }, refinement: { completed: true } },
      },
    };
  }

  test("paid requests persist a recovery key before sending and are never repeated after a lost response", async () => {
    globalThis.localStorage = memoryStorage();
    let calls = 0;
    const provider = {
      status: async () => ({ enabled: true }),
      session: async () => session(2),
      lookup: async () => ({ status: "found", response: { id: "gen_1" },
        operation: { id: "op_1", state: "running", operation_version: 1 } }),
    };
    const { app, state } = await mountScript("pages/ShapeJourneyPage.vue", pageImports(provider));
    state.acceptSession(session());
    await state.mutate("generate", async (key) => {
      calls++;
      assert.equal(recovery.pendingRequests()[0].key, key);
      throw new Error("connection lost");
    });
    assert.equal(calls, 1);
    assert.equal(recovery.pendingRequests().length, 1);
    await state.recover();
    assert.equal(recovery.pendingRequests().length, 1);
    assert.equal(state.pendingStates[recovery.pendingRequests()[0].key], "running");
    assert.equal(calls, 1);
    provider.lookup = async () => ({ status: "found", response: { id: "gen_1" },
      operation: { id: "op_1", state: "outcome_unknown", operation_version: 2 } });
    await state.recover();
    assert.equal(state.pendingStates[recovery.pendingRequests()[0].key], "outcome_unknown");
    assert.equal(calls, 1);
    provider.lookup = async () => ({ status: "found", response: { id: "gen_1" },
      operation: { id: "op_1", state: "succeeded", operation_version: 2 } });
    await state.recover();
    assert.equal(recovery.pendingRequests().length, 0);
    assert.equal(state.generationIds[0], "gen_1");
    app.unmount();
  });

  test("session deletion stays pending while blocked and removes local history only after confirmation", async () => {
    globalThis.localStorage = memoryStorage();
    const provider = {
      status: async () => ({ enabled: false }),
      lookup: async () => ({ status: "found", deletion_operation: { state: "blocked", blockers: ["op_1"] } }),
    };
    const { app, state } = await mountScript("pages/ShapeJourneyPage.vue", pageImports(provider));
    state.acceptSession(session());
    state.rememberSession("ses_1");
    recovery.savePending({ key: "delete-key", kind: "delete", sessionId: "ses_1" });
    await state.recover();
    assert.equal(state.pendingStates["delete-key"], "blocked");
    assert.equal(recovery.pendingRequests().length, 1);
    assert.equal(state.session.id, "ses_1");
    provider.lookup = async () => ({ status: "found", deletion_operation: { state: "succeeded" } });
    await state.recover();
    assert.equal(recovery.pendingRequests().length, 0);
    assert.equal(state.session, null);
    assert.deepEqual(state.sessionIds, []);
    app.unmount();
  });

  test("blocked deletion stays recoverable without blocking a different design", async () => {
    globalThis.localStorage = memoryStorage();
    const old = { ...session(3), state: "deleting" };
    const created = { ...session(1), id: "ses_2", idea: "bird" };
    const provider = {
      status: async () => ({ enabled: false }),
      session: async (id) => id === old.id ? old : created,
      lookup: async (key) => key === "delete-key"
        ? { status: "found", deletion_operation: { state: "blocked", blockers: ["op_1"] } }
        : { status: "found", response: { id: "ses_2" } },
    };
    const { app, state } = await mountScript("pages/ShapeJourneyPage.vue", pageImports(provider));
    state.acceptSession(old);
    state.rememberSession(old.id);
    recovery.savePending({ key: "delete-key", kind: "delete", sessionId: old.id });
    await state.recover();
    assert.equal(state.blocked, true);
    state.newDesign();
    assert.equal(state.session, null);
    assert.equal(state.createBlocked, false);
    let creates = 0;
    await state.mutate("create", async () => { creates++; return created; });
    assert.equal(creates, 1);
    assert.equal(state.session.id, created.id);
    assert.equal(state.blocked, false);
    assert.deepEqual(recovery.pendingRequests().map((item) => item.key), ["delete-key"]);
    await state.switchSession({ target: { value: old.id } });
    assert.equal(state.session.id, old.id);
    assert.equal(state.blocked, true);
    let edits = 0;
    await state.mutate("edit", async () => { edits++; return old; });
    assert.equal(edits, 0);
    assert.equal(recovery.pendingRequests().length, 1);
    app.unmount();
  });

  test("deleting designs remain read-only without a local recovery record", async () => {
    globalThis.localStorage = memoryStorage();
    const provider = { status: async () => ({ enabled: false }) };
    const { app, state } = await mountScript("pages/ShapeJourneyPage.vue", pageImports(provider));
    state.acceptSession({ ...session(1), state: "deleting" });
    assert.equal(state.blocked, true);
    app.unmount();
  });

  test("an unresolved design creation still blocks another creation", async () => {
    globalThis.localStorage = memoryStorage();
    const provider = {
      status: async () => ({ enabled: false }),
      lookup: async () => ({ status: "unknown" }),
    };
    const { app, state } = await mountScript("pages/ShapeJourneyPage.vue", pageImports(provider));
    recovery.savePending({ key: "create-key", kind: "create", sessionId: null });
    await state.recover();
    assert.equal(state.createBlocked, true);
    let creates = 0;
    await state.mutate("create", async () => { creates++; return session(); });
    assert.equal(creates, 0);
    assert.equal(recovery.pendingRequests().length, 1);
    app.unmount();
  });

  test("design labels use titles and do not regress on older snapshots", async () => {
    globalThis.localStorage = memoryStorage();
    const provider = { status: async () => ({ enabled: false }) };
    const { app, state } = await mountScript("pages/ShapeJourneyPage.vue", pageImports(provider));
    const newer = session(3);
    newer.brief_revision.work_title = { state: "available", value: "  Little   fox  " };
    state.recordSessionLabel(newer);
    state.recordSessionLabel(session(2));
    assert.equal(state.sessionLabels.ses_1.label, "Little fox");
    app.unmount();
  });

  test("direct brief edits preserve features and create a reviewable revision without AI refinement", async () => {
    globalThis.localStorage = memoryStorage();
    const original = session(1);
    original.brief_revision.brief.characteristic_features = ["rounded head"];
    original.brief_revision.brief.pose_description = "standing";
    original.brief_revision.brief.style = "cartoon";
    const updated = session(2);
    updated.current_brief_revision = 2;
    updated.brief_revision.approval.state = "not_approved";
    updated.brief_revision.brief.refinement.completed = false;
    const edits = [];
    const provider = {
      status: async () => ({ enabled: false }),
      edit: async (current, changes) => { edits.push({ current, changes }); return updated; },
      session: async () => updated,
      lookup: async () => ({ status: "found" }),
    };
    const { app, state } = await mountScript("pages/ShapeJourneyPage.vue", pageImports(provider));
    state.acceptSession(original);
    state.beginEdit({ currentTarget: { parentElement: { open: false } } });
    state.editFeatures += "\n  running feet  ";
    state.editPose = "running to the left";
    await state.edit();
    assert.deepEqual(edits[0].changes, {
      subject: "fox", characteristic_features: ["rounded head", "running feet"],
      pose_description: "running to the left", style: "cartoon",
      constraints: { width_mm: 100, height_mm: 100 },
    });
    assert.equal(state.session.current_brief_revision, 2);
    assert.equal(state.approved, false);
    assert.equal(state.editStale, false);
    state.acceptSession(session(3));
    assert.equal(state.editStale, true);
    await state.edit();
    assert.equal(edits.length, 1);
    app.unmount();
  });

  test("brief edits made while saving are preserved and require review", async () => {
    globalThis.localStorage = memoryStorage();
    const updated = session(2);
    updated.current_brief_revision = 2;
    let finish;
    const provider = {
      status: async () => ({ enabled: false }),
      edit: () => new Promise((resolve) => { finish = resolve; }),
      session: async () => updated,
      lookup: async () => ({ status: "found" }),
    };
    const { app, state } = await mountScript("pages/ShapeJourneyPage.vue", pageImports(provider));
    state.acceptSession(session(1));
    state.beginEdit({ currentTarget: { parentElement: { open: false } } });
    state.editFeatures = "first detail";
    const saving = state.edit();
    state.editFeatures = "first detail\nanother detail";
    finish(updated);
    await saving;
    assert.equal(state.editFeatures, "first detail\nanother detail");
    assert.equal(state.editStale, true);
    app.unmount();
  });

  test("restart resolves completed deletion before trying to reload the deleted session", async () => {
    globalThis.localStorage = memoryStorage();
    localStorage.setItem(recovery.SESSION_KEY, "ses_1");
    localStorage.setItem("kutsail.motif.sessions", JSON.stringify(["ses_1"]));
    recovery.savePending({ key: "delete-key", kind: "delete", sessionId: "ses_1" });
    let sessionReads = 0;
    const provider = {
      status: async () => ({ enabled: false }),
      lookup: async () => ({ status: "found", deletion_operation: { state: "succeeded" } }),
      session: async () => { sessionReads++; throw new Error("session deleted"); },
    };
    const { app, state } = await mountScript("pages/ShapeJourneyPage.vue", pageImports(provider));
    await Promise.resolve();
    state.status = "enabled";
    await state.refresh();
    assert.equal(sessionReads, 0);
    assert.equal(recovery.pendingRequests().length, 0);
    assert.equal(localStorage.getItem(recovery.SESSION_KEY), null);
    app.unmount();
  });

  test("storage failure prevents sending and stale snapshots do not overwrite newer state", async () => {
    globalThis.localStorage = memoryStorage();
    const provider = { status: async () => ({ enabled: false }) };
    const { app, state } = await mountScript("pages/ShapeJourneyPage.vue", pageImports(provider));
    state.acceptSession(session(3));
    state.acceptSession(session(2));
    assert.equal(state.session.session_version, 3);
    let calls = 0;
    localStorage.setItem = () => { throw new Error("storage denied"); };
    await state.mutate("generate", async () => { calls++; });
    assert.equal(calls, 0);
    assert.match(state.error, /storage denied/);
    app.unmount();
  });

  test("candidate saving requires real preview and rejects mismatched artifacts", async () => {
    let downloads = 0;
    const saved = [];
    const provider = { artifact: async () => { downloads++; return new Blob(["<svg/>"], { type: "image/svg+xml" }); } };
    const imports = {
      "../api/client": { api: {
        previewCode: async () => ({ width_mm: 10, height_mm: 5, paths: [[[0, 0], [10, 5]]] }),
        createFileFromCode: async (name) => { saved.push(name); return { name: "actual.svg" }; },
      } },
      "../api/motifs": { motifs: provider },
      "./ImageViewer.vue": { default: {} },
      "./SvgPreview.vue": { default: {} },
    };
    const artifact = vue.reactive({ id: "art_1", kind: "svg", state: "available", session_id: "ses_1",
      generation_id: "gen_1", candidate_id: "cand_1", run_id: "run_1", brief_revision: 1 });
    const run = { id: "run_1", session_id: "ses_1", generation_id: "gen_1", candidate_id: "cand_1",
      brief_revision: 1, state: "completed", findings: { issues: [], warnings: [] },
      diagnostic: { state: "not_generated", reason: "test" }, artifacts: [artifact] };
    const candidate = { id: "cand_1", generation_id: "gen_1", ordinal: 1, raw_image: null, processing_runs: [run] };
    const props = { candidate, sessionId: "ses_1", generationId: "gen_1", revision: 1, title: "Fox", busy: false, materials: [] };
    const { app, state } = await mountScript("components/MotifCandidate.vue", imports, props);
    await state.save();
    assert.deepEqual(saved, []);
    await state.prepareSave();
    artifact.state = "corrupt";
    await state.save();
    assert.deepEqual(saved, []);
    artifact.state = "available";
    assert.equal(state.preview.width_mm, 10);
    await state.save();
    assert.deepEqual(saved, ["Fox.svg"]);
    assert.match(state.saved, /actual\.svg/);
    app.unmount();
    artifact.candidate_id = "other";
    const invalid = await mountScript("components/MotifCandidate.vue", imports, props);
    await invalid.state.prepareSave();
    assert.equal(downloads, 1);
    assert.equal(invalid.state.associationsValid, false);
    invalid.app.unmount();
  });

  test("candidate previews use the matching SVG and reset when the run changes", async () => {
    const downloads = [];
    const identity = { session_id: "ses_1", generation_id: "gen_1", candidate_id: "cand_1", brief_revision: 1 };
    const artifact = (id, kind, run_id) => ({ ...identity, id, kind, run_id, state: "available" });
    const raw = artifact("raw", "raw_image", null);
    const mask = artifact("mask", "mask", "run_1");
    const svg = artifact("svg", "svg", "run_1");
    const run = { ...identity, id: "run_1", state: "completed", findings: { issues: [], warnings: [] },
      diagnostic: { state: "not_generated" }, artifacts: [mask, svg] };
    const candidate = vue.reactive({ id: "cand_1", generation_id: "gen_1", ordinal: 1,
      raw_image: raw, processing_runs: [run] });
    const imports = {
      "../api/client": { api: { previewCode: async () => ({ width_mm: 10, height_mm: 5, paths: [[[0, 0], [10, 5]]] }) } },
      "../api/motifs": { motifs: { artifact: async (id) => {
        downloads.push(id);
        return new Blob([id === "svg" ? "<svg/>" : "png"], { type: id === "svg" ? "image/svg+xml" : "image/png" });
      } } },
      "./ImageViewer.vue": { default: {} },
      "./SvgPreview.vue": { default: {} },
    };
    const { app, state } = await mountScript("components/MotifCandidate.vue", imports,
      { candidate, sessionId: "ses_1", generationId: "gen_1", revision: 1, title: "Fox", busy: false,
        materials: [{ id: 1, color: "#123456" }] });
    await new Promise((resolve) => setImmediate(resolve));
    assert.deepEqual(downloads.sort(), ["raw", "svg"]);
    assert.equal(state.svg, "<svg/>");
    assert.equal(state.previewArtifactId, "svg");
    state.materialId = 1;
    state.selectMaterial();
    assert.equal(state.color, "#123456");
    state.showDiagnostics({ target: { open: true } });
    await vue.nextTick();
    await new Promise((resolve) => setImmediate(resolve));
    assert.ok(state.images.mask);
    await state.prepareSave();
    assert.deepEqual(downloads.sort(), ["mask", "raw", "svg"]);
    state.viewing = { kind: "outline", label: "Cut paths" };
    candidate.processing_runs.push({ ...run, id: "run_2", artifacts: [artifact("mask2", "mask", "run_2")] });
    state.selectedRunId = "run_2";
    await vue.nextTick();
    await new Promise((resolve) => setImmediate(resolve));
    assert.equal(state.viewing, null);
    assert.equal(state.preview, null);
    assert.equal(state.svgUrl, "");
    assert.ok(state.images.raw);
    assert.ok(state.images.mask2);
    app.unmount();
  });

  test("a late SVG preview cannot replace the selected processing run", async () => {
    let finishOld;
    const identity = { session_id: "s", generation_id: "g", candidate_id: "c", brief_revision: 1 };
    const run = (id) => ({ ...identity, id, state: "completed", findings: { issues: [], warnings: [] },
      diagnostic: { state: "unavailable" }, artifacts: [{ ...identity, id: `svg-${id}`, kind: "svg", state: "available", run_id: id }] });
    const candidate = vue.reactive({ id: "c", generation_id: "g", ordinal: 1, raw_image: null, processing_runs: [run("old"), run("new")] });
    const imports = {
      "../api/client": { api: { previewCode: async (code) => ({ width_mm: code.includes("new") ? 20 : 10, height_mm: 5, paths: [] }) } },
      "../api/motifs": { motifs: { artifact: async (id) => {
        if (id === "svg-old") await new Promise((resolve) => { finishOld = resolve; });
        return new Blob([`<svg>${id}</svg>`], { type: "image/svg+xml" });
      } } },
      "./ImageViewer.vue": { default: {} },
      "./SvgPreview.vue": { default: {} },
    };
    const mounted = await mountScript("components/MotifCandidate.vue", imports,
      { candidate, sessionId: "s", generationId: "g", revision: 1, title: "", busy: false, materials: [] });
    mounted.state.selectedRunId = "old";
    await vue.nextTick();
    mounted.state.selectedRunId = "new";
    await vue.nextTick();
    await new Promise((resolve) => setImmediate(resolve));
    finishOld();
    await new Promise((resolve) => setImmediate(resolve));
    assert.equal(mounted.state.previewArtifactId, "svg-new");
    assert.equal(mounted.state.preview.width_mm, 20);
    mounted.app.unmount();
  });

  test("invalid SVG previews stay visible as errors and never enable saving", async () => {
    let calls = 0;
    const identity = { session_id: "s", generation_id: "g", candidate_id: "c", brief_revision: 1 };
    const run = { ...identity, id: "r", state: "completed", findings: { issues: [], warnings: [] },
      diagnostic: { state: "unavailable" }, artifacts: [{ ...identity, id: "svg", kind: "svg", state: "available", run_id: "r" }] };
    const imports = {
      "../api/client": { api: { previewCode: async () => { calls++; throw new Error("Invalid SVG"); } } },
      "../api/motifs": { motifs: { artifact: async () => new Blob(["<svg/>"], { type: "image/svg+xml" }) } },
      "./ImageViewer.vue": { default: {} },
      "./SvgPreview.vue": { default: {} },
    };
    const { app, state } = await mountScript("components/MotifCandidate.vue", imports,
      { candidate: { id: "c", generation_id: "g", ordinal: 1, raw_image: null, processing_runs: [run] },
        sessionId: "s", generationId: "g", revision: 1, title: "", busy: false, materials: [] });
    await new Promise((resolve) => setImmediate(resolve));
    assert.match(state.previewError, /Invalid SVG/);
    assert.equal(state.preview, null);
    assert.equal(state.showSave, false);
    assert.equal(calls, 1);
    app.unmount();
  });

  test("image viewer fits and zooms without losing image proportions", async () => {
    const { app, state } = await mountScript("components/ImageViewer.vue", { "./SvgPreview.vue": { default: {} } },
      { src: "blob:test", label: "Diagnostic" });
    state.viewportSize = { width: 800, height: 600 };
    state.imageLoaded({ target: { naturalWidth: 1000, naturalHeight: 500 } });
    assert.deepEqual(state.imageSize, { width: 800, height: 400 });
    state.zoom = 200;
    assert.deepEqual(state.imageSize, { width: 1600, height: 800 });
    state.viewportSize = { width: 300, height: 600 };
    assert.deepEqual(state.imageSize, { width: 600, height: 300 });
    const target = { scrollLeft: 120, scrollTop: 140, setPointerCapture: () => {} };
    state.viewport = target;
    state.startDrag({ pointerId: 7, pointerType: "mouse", button: 0, clientX: 100, clientY: 100, preventDefault() {} });
    state.moveDrag({ pointerId: 7, clientX: 75, clientY: 60 });
    assert.equal(target.scrollLeft, 145);
    assert.equal(target.scrollTop, 180);
    state.endDrag({ pointerId: 7 });
    assert.equal(state.dragging, false);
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
