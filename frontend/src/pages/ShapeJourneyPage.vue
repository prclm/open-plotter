<script setup lang="ts">
import { computed, onMounted, onUnmounted, ref, watch } from "vue";
import { RouterLink } from "vue-router";
import { api, ApiError } from "../api/client";
import type { Material } from "../api/types";
import { motifs, type Generation, type Operation, type Session } from "../api/motifs";
import MotifCandidate from "../components/MotifCandidate.vue";
import { newRequestKey, pendingRequests, removePending, savePending, SESSION_KEY, type PendingRequest, type RequestKind } from "../motifRecovery";
import { useShapeJourneyStore } from "../stores/shapeJourney";

const journey = useShapeJourneyStore();
const idea = ref(journey.idea);
watch(() => journey.idea, (value) => { if (!session.value) idea.value = value; });
const width = ref(120);
const height = ref(100);
const count = ref(3);
const answer = ref("");
const editSubject = ref("");
const editFeatures = ref("");
const editPose = ref("");
const editStyle = ref("");
const editWidth = ref(120);
const editHeight = ref(100);
const editSessionId = ref("");
const editVersion = ref(0);
const session = ref<Session | null>(null);
const sessionIds = ref<string[]>([]);
const sessionLabels = ref<Record<string, { version: number; label: string }>>({});
const sessionLabelErrors = ref<string[]>([]);
const generation = ref<Generation | null>(null);
const generationIds = ref<string[]>([]);
const selectedGeneration = ref("");
const pending = ref<PendingRequest[]>([]);
const pendingStates = ref<Record<string, string>>({});
const pendingOperations = ref<Record<string, Operation>>({});
const pendingDetails = ref<Record<string, string>>({});
const status = ref<"loading" | "enabled" | "disabled" | "error">("loading");
const error = ref("");
const recoveryError = ref("");
const busy = ref(false);
const polling = ref(false);
const generationTitle = ref("");
const generationTitleError = ref("");
const materials = ref<Material[]>([]);
const materialsError = ref("");
let timer: ReturnType<typeof setInterval> | undefined;
let highestVersion = 0;
let stopped = false;

const brief = computed(() => session.value?.brief_revision.brief);
const approved = computed(() => session.value?.brief_revision.approval.state === "approved");
function hasBlockingRequests(kind: RequestKind, requests = pending.value): boolean {
  const sessionId = kind === "create" ? null : session.value?.id ?? null;
  return requests.some((item) => item.sessionId === null || (sessionId !== null && item.sessionId === sessionId));
}
const blocked = computed(() => busy.value || hasBlockingRequests("edit") || !!recoveryError.value
  || !session.value || session.value.state === "deleting" || session.value.session_version !== highestVersion);
const createBlocked = computed(() => busy.value || hasBlockingRequests("create") || !!recoveryError.value);
const deletionBlocked = computed(() => pending.value.some((item) => item.kind === "delete"
  && item.sessionId === session.value?.id && pendingStates.value[item.key] === "blocked"));
const title = computed(() => session.value?.brief_revision.work_title.value ?? "");
const editStale = computed(() => session.value?.id !== editSessionId.value || session.value?.session_version !== editVersion.value);
const SESSION_LIST = "kutsail.motif.sessions";

function recordSessionLabel(value: Session) {
  const existing = sessionLabels.value[value.id];
  if (existing && existing.version > value.session_version) return;
  const workTitle = value.brief_revision.work_title;
  const text = (workTitle.state === "available" ? workTitle.value : "") || value.brief_revision.brief.subject || value.idea;
  sessionLabels.value = { ...sessionLabels.value, [value.id]: { version: value.session_version, label: text.replace(/\s+/g, " ").trim().slice(0, 80) } };
  sessionLabelErrors.value = sessionLabelErrors.value.filter((id) => id !== value.id);
}

async function loadSessionLabels(ids: string[]) {
  await Promise.all(ids.map(async (id) => {
    try {
      const value = await motifs.session(id);
      if (value.id !== id || !Number.isSafeInteger(value.session_version)) throw new Error("Invalid design snapshot.");
      if (!stopped && sessionIds.value.includes(id)) recordSessionLabel(value);
    } catch {
      if (!stopped && sessionIds.value.includes(id) && !sessionLabelErrors.value.includes(id)) {
        sessionLabelErrors.value = [...sessionLabelErrors.value, id];
      }
    }
  }));
}

function acceptSession(value: Session) {
  if (session.value && session.value.id !== value.id) return;
  if (!Number.isSafeInteger(value.session_version) || value.session_version < highestVersion) return;
  highestVersion = value.session_version;
  recordSessionLabel(value);
  session.value = value;
}

function generationKey(sessionId: string) { return `kutsail.motif.generations.${sessionId}`; }

function readGenerations(sessionId: string): string[] {
  const parsed: unknown = JSON.parse(localStorage.getItem(generationKey(sessionId)) ?? "[]");
  if (!Array.isArray(parsed) || !parsed.every((item) => typeof item === "string")) {
    throw new Error("Stored generation history is invalid.");
  }
  return parsed;
}

function readSessions(): string[] {
  const parsed: unknown = JSON.parse(localStorage.getItem(SESSION_LIST) ?? "[]");
  if (!Array.isArray(parsed) || !parsed.every((item) => typeof item === "string")) {
    throw new Error("Stored session history is invalid.");
  }
  return parsed;
}

function rememberSession(id: string) {
  const parsed = readSessions();
  if (!parsed.includes(id)) {
    parsed.push(id);
    localStorage.setItem(SESSION_LIST, JSON.stringify(parsed));
  }
  sessionIds.value = parsed;
  localStorage.setItem(SESSION_KEY, id);
}

function forgetDeletedSession(id: string) {
  const ids = readSessions().filter((item) => item !== id);
  localStorage.setItem(SESSION_LIST, JSON.stringify(ids));
  localStorage.removeItem(generationKey(id));
  if (localStorage.getItem(SESSION_KEY) === id) localStorage.removeItem(SESSION_KEY);
  sessionIds.value = ids;
  if (session.value?.id === id) {
    session.value = null;
    generation.value = null;
    generationIds.value = [];
    selectedGeneration.value = "";
    highestVersion = 0;
  }
}

function rememberGeneration(sessionId: string, id: string) {
  const ids = readGenerations(sessionId);
  if (!ids.includes(id)) {
    ids.push(id);
    localStorage.setItem(generationKey(sessionId), JSON.stringify(ids));
  }
  if (session.value?.id === sessionId) {
    generationIds.value = ids;
    selectedGeneration.value = id;
  }
}

function acceptGeneration(value: Generation) {
  if (value.session_id !== session.value?.id || value.id !== selectedGeneration.value
      || !Number.isSafeInteger(value.session_version) || value.session_version < highestVersion) return;
  highestVersion = value.session_version;
  generation.value = value;
}

async function recover() {
  pending.value = pendingRequests();
  for (const item of pending.value) {
    const result = await motifs.lookup(item.key);
    pendingStates.value[item.key] = result.operation?.state ?? result.deletion_operation?.state ?? result.status;
    if (result.operation) pendingOperations.value[item.key] = result.operation;
    pendingDetails.value[item.key] = result.operation?.error_message
      ?? result.deletion_operation?.error_message
      ?? (result.deletion_operation?.blockers?.length ? `Blockers: ${JSON.stringify(result.deletion_operation.blockers)}` : "");
    if (result.status !== "found") continue;
    if (item.kind === "delete") {
      const deletion = result.deletion_operation;
      if (!deletion || !["succeeded", "failed"].includes(deletion.state)) continue;
      if (deletion.state === "succeeded" && item.sessionId) forgetDeletedSession(item.sessionId);
      if (deletion.state === "failed") error.value = deletion.error_message || "Design deletion failed.";
      removePending(item.key);
      continue;
    }
    const response = result.response;
    if (item.kind === "create" && typeof response?.id === "string") {
      if (!session.value) {
        rememberSession(response.id);
        highestVersion = 0;
        acceptSession(await motifs.session(response.id));
        generationIds.value = readGenerations(response.id);
      } else if (session.value.id !== response.id) {
        const current = session.value.id;
        rememberSession(response.id);
        localStorage.setItem(SESSION_KEY, current);
      }
    }
    if (item.kind === "generate" && item.sessionId && typeof response?.id === "string") {
      rememberGeneration(item.sessionId, response.id);
    }
    if (result.operation && !["succeeded", "failed", "cancelled"].includes(result.operation.state)) continue;
    if (result.operation?.state === "failed" || result.operation?.state === "cancelled") {
      error.value = result.operation.error_message || `Request ${result.operation.state}.`;
    }
    if (item.sessionId && session.value?.id === item.sessionId) {
      acceptSession(await motifs.session(item.sessionId));
    }
    removePending(item.key);
  }
  pending.value = pendingRequests();
}

async function restoreSession() {
  const sessionId = localStorage.getItem(SESSION_KEY);
  if (!sessionId || session.value) return;
  try {
    const restored = await motifs.session(sessionId);
    rememberSession(sessionId);
    acceptSession(restored);
    generationIds.value = readGenerations(sessionId);
    selectedGeneration.value = generationIds.value[generationIds.value.length - 1] ?? "";
  } catch (e) {
    if (e instanceof ApiError && (e.status === 404 || e.status === 410)) {
      forgetDeletedSession(sessionId);
      error.value = "The saved design is no longer available on the provider.";
      return;
    }
    throw e;
  }
}

async function refresh() {
  if (polling.value || status.value !== "enabled" || stopped) return;
  polling.value = true;
  try {
    recoveryError.value = "";
    await recover();
    await restoreSession();
    if (session.value) acceptSession(await motifs.session(session.value.id));
    if (selectedGeneration.value) acceptGeneration(await motifs.generation(selectedGeneration.value));
  } catch (e) {
    recoveryError.value = (e as Error).message || "Could not refresh or recover requests.";
  } finally {
    polling.value = false;
  }
}

async function mutate(kind: RequestKind, send: (key: string) => Promise<unknown>) {
  if (kind === "create" ? createBlocked.value : blocked.value) return;
  error.value = "";
  busy.value = true;
  let key = "";
  try {
    pending.value = pendingRequests();
    if (hasBlockingRequests(kind, pending.value)) throw new Error("A request for this design requires recovery first.");
    key = newRequestKey();
    savePending({ key, kind, sessionId: kind === "create" ? null : session.value?.id ?? null });
    pending.value = pendingRequests();
    const result = await send(key);
    if (kind === "create") {
      const created = result as Session;
      rememberSession(created.id);
      highestVersion = 0;
      session.value = null;
      generation.value = null;
      selectedGeneration.value = "";
      generationIds.value = readGenerations(created.id);
      acceptSession(created);
    } else if (kind === "generate" && session.value) {
      rememberGeneration(session.value.id, (result as Generation).id);
      acceptGeneration(result as Generation);
    } else if (kind === "approve" || kind === "edit") {
      acceptSession(result as Session);
    }
    await recover();
  } catch (e) {
    if (key && e instanceof ApiError && e.status >= 400 && e.status < 500 && e.status !== 408) {
      try { removePending(key); pending.value = pendingRequests(); }
      catch (storageError) { recoveryError.value = (storageError as Error).message; }
    }
    error.value = (e as Error).message || "Request failed.";
  } finally {
    busy.value = false;
  }
}

async function cancel(operation: Operation, sessionId: string | null) {
  if (busy.value || recoveryError.value || operation.cancellation_requested
      || !["queued", "running"].includes(operation.state)) return;
  busy.value = true;
  error.value = "";
  let key = "";
  try {
    key = newRequestKey();
    savePending({ key, kind: "cancel", sessionId });
    pending.value = pendingRequests();
    await motifs.cancel(operation, key);
    await recover();
  } catch (e) {
    if (key && e instanceof ApiError && e.status >= 400 && e.status < 500 && e.status !== 408) {
      try { removePending(key); pending.value = pendingRequests(); }
      catch (storageError) { recoveryError.value = (storageError as Error).message; }
    }
    error.value = (e as Error).message || "Cancellation request failed.";
  } finally {
    busy.value = false;
  }
}

function create() {
  const value = idea.value.trim();
  if (!value || value.length > 4000 || !Number.isFinite(width.value) || !Number.isFinite(height.value)
      || width.value <= 0 || height.value <= 0 || width.value > 1000 || height.value > 1000) return;
  void mutate("create", (key) => motifs.create(value, width.value, height.value, key));
}

function refine(body: object) {
  if (blocked.value || !session.value) return;
  const current = session.value;
  void mutate("refine", (key) => motifs.refine(current, body, key));
  answer.value = "";
}

function approve() {
  if (blocked.value || !session.value) return;
  const current = session.value;
  void mutate("approve", (key) => motifs.approve(current, key));
}

async function edit() {
  if (blocked.value || editStale.value || !session.value || !editSubject.value.trim()
      || !Number.isFinite(editWidth.value) || !Number.isFinite(editHeight.value)
      || editWidth.value <= 0 || editHeight.value <= 0 || editWidth.value > 1000 || editHeight.value > 1000) return;
  const current = session.value;
  const entered = {
    subject: editSubject.value, features: editFeatures.value, pose: editPose.value, style: editStyle.value,
    width: editWidth.value, height: editHeight.value,
  };
  const changes = {
    subject: editSubject.value.trim(),
    characteristic_features: editFeatures.value.split("\n").map((item) => item.trim()).filter(Boolean),
    pose_description: editPose.value.trim(),
    style: editStyle.value.trim(),
    constraints: { width_mm: editWidth.value, height_mm: editHeight.value },
  };
  const saved: { session?: Session } = {};
  await mutate("edit", async (key) => {
    saved.session = await motifs.edit(current, changes, key);
    return saved.session;
  });
  if (saved.session && !error.value && editSessionId.value === current.id && editVersion.value === current.session_version
      && session.value?.id === saved.session.id && session.value.session_version === saved.session.session_version
      && editSubject.value === entered.subject && editFeatures.value === entered.features
      && editPose.value === entered.pose && editStyle.value === entered.style
      && editWidth.value === entered.width && editHeight.value === entered.height) {
    editVersion.value = saved.session.session_version;
  }
}

function generate() {
  if (blocked.value || !session.value || !approved.value) return;
  const current = session.value;
  void mutate("generate", (key) => motifs.generate(current, count.value, key));
}

function reprocess(candidateId: string) {
  if (blocked.value || !session.value) return;
  const version = session.value.session_version;
  void mutate("reprocess", (key) => motifs.reprocess(candidateId, version, key));
}

function deleteSession() {
  if (blocked.value || !session.value) return;
  if (!confirm("Request deletion of this design and its artifacts? Running work may delay deletion. This cannot be undone.")) return;
  const current = session.value;
  void mutate("delete", (key) => motifs.deleteSession(current, key));
}

function forgetPending(item: PendingRequest) {
  if (busy.value || !["not_found", "unknown", "outcome_unknown", "deleted"].includes(pendingStates.value[item.key])) return;
  if (!confirm(`Record key ${item.key} before continuing. This request may still have run and may incur charges. Forget its local recovery record?`)) return;
  try {
    removePending(item.key);
    pending.value = pendingRequests();
  } catch (e) {
    recoveryError.value = (e as Error).message || "Could not update recovery data.";
  }
}

async function checkStatus() {
  status.value = "loading";
  error.value = "";
  try {
    const result = await motifs.status();
    status.value = result.enabled ? "enabled" : "disabled";
    if (result.enabled) {
      sessionIds.value = readSessions();
      void loadSessionLabels(sessionIds.value);
      await refresh();
    }
  } catch (e) {
    if (status.value === "enabled") recoveryError.value = (e as Error).message || "Could not read local recovery data.";
    else {
      status.value = "error";
      error.value = (e as Error).message || "Could not check ShapeBuddy.";
    }
  }
}

function beginEdit(event: Event) {
  const details = (event.currentTarget as HTMLElement).parentElement as HTMLDetailsElement;
  if (details.open || !brief.value || !session.value) return;
  editSubject.value = brief.value.subject;
  editFeatures.value = brief.value.characteristic_features.join("\n");
  editPose.value = brief.value.pose_description;
  editStyle.value = brief.value.style;
  editWidth.value = Number(brief.value.constraints.width_mm);
  editHeight.value = Number(brief.value.constraints.height_mm);
  editSessionId.value = session.value.id;
  editVersion.value = session.value.session_version;
}

function newDesign() {
  if (busy.value) return;
  try {
    localStorage.removeItem(SESSION_KEY);
    highestVersion = 0;
    session.value = null;
    generation.value = null;
    generationIds.value = [];
    selectedGeneration.value = "";
    idea.value = "";
  } catch (e) {
    error.value = (e as Error).message || "Could not update session history.";
  }
}

async function switchSession(event: Event) {
  const id = (event.target as HTMLSelectElement).value;
  if (!id || id === session.value?.id || busy.value) return;
  try {
    const next = await motifs.session(id);
    const ids = readGenerations(id);
    rememberSession(id);
    highestVersion = 0;
    session.value = null;
    acceptSession(next);
    generation.value = null;
    generationIds.value = ids;
    selectedGeneration.value = ids[ids.length - 1] ?? "";
    await refresh();
  } catch (e) {
    error.value = (e as Error).message || "Could not open that session.";
  }
}

watch(() => generation.value?.id, async () => {
  const current = generation.value;
  generationTitle.value = "";
  generationTitleError.value = "";
  if (!current) return;
  try {
    const revision = await motifs.revision(current.session_id, current.brief_revision);
    if (generation.value?.id === current.id && revision.work_title.state === "available") {
      generationTitle.value = revision.work_title.value ?? "";
    }
  } catch (e) {
    if (generation.value?.id === current.id) generationTitleError.value = (e as Error).message;
  }
});

watch(selectedGeneration, () => { generation.value = null; void refresh(); });
onMounted(() => {
  try { pending.value = pendingRequests(); }
  catch (e) { recoveryError.value = (e as Error).message || "Could not read local recovery data."; }
  void checkStatus();
  void api.materials().then((items) => { materials.value = items; })
    .catch((e: Error) => { materialsError.value = e.message || "Could not load materials."; });
  timer = setInterval(() => { void refresh(); }, 3000);
});
onUnmounted(() => { stopped = true; if (timer) clearInterval(timer); });
</script>

<template>
  <main class="mx-auto max-w-5xl space-y-5">
    <header>
      <p class="text-xs font-semibold uppercase tracking-wider text-slate-400">Idea to cut path</p>
      <h2 class="mt-1 text-2xl font-semibold">ShapeBuddy</h2>
      <p class="mt-1 text-sm text-slate-400">Explore your idea, review the results and choose what to save.</p>
    </header>
    <p class="text-sm text-slate-400">Your idea and answers are sent to the configured AI provider. Refinement and image generation may incur charges. Do not enter sensitive information.</p>
    <p v-if="status === 'loading'" role="status">Checking provider…</p>
    <div v-else-if="status === 'disabled'" class="card text-sm">
      ShapeBuddy is not configured. <RouterLink class="underline" to="/files">Upload or paste an SVG in Files</RouterLink>.
    </div>
    <div v-else-if="status === 'error'" class="card text-sm" role="alert">
      Provider unavailable: {{ error }} <button class="btn btn-ghost" @click="checkStatus">Check again</button>
    </div>
    <div v-if="recoveryError" role="alert" class="card text-rose-400">Recovery or refresh failed: {{ recoveryError }}. No new requests can start until recovery works.</div>
    <p v-if="pending.length" class="text-sm text-amber-400" role="status">
      A request is being tracked and may still incur charges. See Request details below.
    </p>
    <template v-if="status === 'enabled'">
      <p v-if="error" class="text-sm text-rose-400" role="alert">{{ error }}</p>
      <div v-if="sessionIds.length" class="flex flex-wrap gap-2 text-sm">
        <label for="session-history">Your designs on this device</label>
        <select id="session-history" class="input" :value="session?.id ?? ''" :disabled="busy" @change="switchSession">
          <option value="">Select a design</option>
          <option v-for="(id, index) in sessionIds" :key="id" :value="id">{{ index + 1 }} · {{ sessionLabels[id]?.label || `Design ${index + 1}` }}</option>
        </select>
        <button v-if="session" type="button" class="btn btn-ghost" :disabled="busy" @click="newDesign">New design</button>
        <button v-if="session" type="button" class="btn btn-ghost" :disabled="blocked" @click="deleteSession">Delete design…</button>
      </div>
      <p v-if="sessionLabelErrors.length" class="text-sm text-amber-400" role="status">Some design names could not be loaded; numbered labels are shown instead.</p>
      <p v-if="session?.state === 'deleting'" class="card text-sm" role="status">
        Deletion was requested for this design, so it cannot be edited or generate images.
        <span v-if="deletionBlocked">Deletion is blocked until an operator reconciles an uncertain provider request.</span>
        You can start a new design while this deletion remains pending.
      </p>
      <p v-else-if="session && hasBlockingRequests('edit')" class="card text-sm" role="status">
        A request for this design is still being recovered. Editing and generation are paused to prevent unintended repeats.
        You can start a new design while recovery continues.
      </p>
      <form v-if="!session" class="card space-y-3" @submit.prevent="create">
        <label for="journey-idea" class="block text-sm font-medium">Your motif idea</label>
        <textarea id="journey-idea" v-model="idea" maxlength="4000" rows="3" class="input w-full" placeholder="Describe your idea"></textarea>
        <div class="flex flex-wrap gap-3">
          <label class="text-sm">Width (mm) <input v-model.number="width" class="input block" type="number" min="0.01" max="1000" step="any" /></label>
          <label class="text-sm">Height (mm) <input v-model.number="height" class="input block" type="number" min="0.01" max="1000" step="any" /></label>
        </div>
        <button class="btn" :disabled="createBlocked || !idea.trim()">Start design</button>
      </form>
      <template v-else-if="brief">
        <section class="card space-y-3" aria-label="Design brief">
          <h3 class="font-semibold">Your brief · revision {{ session.current_brief_revision }}</h3>
          <p class="whitespace-pre-wrap">{{ brief.subject }}</p>
          <p v-if="brief.pose_description" class="text-sm">{{ brief.pose_description }}</p>
          <p v-if="brief.style" class="text-sm">Style: {{ brief.style }}</p>
          <p v-if="brief.characteristic_features.length" class="text-sm">Features: {{ brief.characteristic_features.join(', ') }}</p>
          <p class="text-sm">Constraints: {{ brief.constraints }}</p>
          <p v-if="title" class="text-sm">Suggested title: {{ title }}</p>
          <p class="text-sm">Approval: {{ session.brief_revision.approval.state }}</p>
          <details>
            <summary class="cursor-pointer text-sm underline" @click="beginEdit">Edit brief or add details</summary>
            <form class="mt-2 space-y-2" @submit.prevent="edit">
              <p class="text-xs text-slate-400">Edit directly without an AI request. Saving creates a new revision, clears any pending question and requires approval again. Existing generations remain unchanged.</p>
              <label class="block text-sm">Subject <input v-model="editSubject" class="input block w-full" maxlength="4000" /></label>
              <label class="block text-sm">Details and features (one per line)
                <textarea v-model="editFeatures" class="input block w-full" rows="3" maxlength="4000" placeholder="Add or change details"></textarea>
              </label>
              <label class="block text-sm">Pose or direction
                <textarea v-model="editPose" class="input block w-full" rows="2" maxlength="4000"></textarea>
              </label>
              <label class="block text-sm">Style
                <textarea v-model="editStyle" class="input block w-full" rows="2" maxlength="4000"></textarea>
              </label>
              <div class="flex flex-wrap gap-2">
                <label class="text-sm">Width (mm) <input v-model.number="editWidth" type="number" min="0.01" max="1000" step="any" class="input block" /></label>
                <label class="text-sm">Height (mm) <input v-model.number="editHeight" type="number" min="0.01" max="1000" step="any" class="input block" /></label>
              </div>
              <p v-if="editStale" class="text-sm text-amber-400" role="status">The design changed. Copy any unsaved changes, then close and reopen this form to review the latest brief.</p>
              <button class="btn" :disabled="blocked || editStale || !editSubject.trim()">Update brief</button>
            </form>
          </details>
          <template v-if="!approved && !brief.refinement.completed">
            <template v-if="brief.refinement.pending_question">
              <p class="font-medium">{{ brief.refinement.pending_question }}</p>
              <div v-if="brief.refinement.pending_choices?.length" class="flex flex-wrap gap-2">
                <button v-for="choice in brief.refinement.pending_choices" :key="choice" type="button" class="btn btn-ghost" :disabled="blocked" @click="refine({ answer: choice })">{{ choice }}</button>
              </div>
              <form class="flex flex-wrap gap-2" @submit.prevent="refine({ answer: answer.trim() })">
                <label for="refinement-answer" class="sr-only">Your answer</label>
                <input id="refinement-answer" v-model="answer" class="input flex-1" maxlength="4000" placeholder="Your answer" />
                <button class="btn" :disabled="blocked || !answer.trim()">Answer</button>
              </form>
              <button class="btn btn-ghost" :disabled="blocked" @click="refine({ finish_early: true })">Finish questions</button>
            </template>
            <button v-else class="btn" :disabled="blocked" @click="refine({})">Refine brief</button>
            <p class="text-xs text-slate-400">Each refinement step uses the configured AI provider.</p>
          </template>
          <button v-if="!approved" class="btn" :disabled="blocked" @click="approve">
            {{ brief.refinement.completed ? 'Approve this brief' : 'Approve without further questions' }}
          </button>
        </section>
        <section v-if="approved" class="card space-y-3">
          <h3 class="font-semibold">Generate candidates</h3>
          <p class="text-sm">This sends a new image request and may incur charges. Processing and selection do not save files or start a job.</p>
          <label class="block text-sm">Candidates
            <select v-model.number="count" class="input ml-2"><option :value="1">1</option><option :value="2">2</option><option :value="3">3</option></select>
          </label>
          <button class="btn" :disabled="blocked" @click="generate">Generate images</button>
        </section>
        <section v-if="generationIds.length" class="space-y-3" aria-label="Candidates">
          <label for="generation" class="text-sm">Generation</label>
          <select id="generation" v-model="selectedGeneration" class="input ml-2">
            <option v-for="(id, index) in generationIds" :key="id" :value="id">Generation {{ index + 1 }}</option>
          </select>
          <p v-if="generation" class="text-sm">Status: {{ generation.state }} · Brief revision {{ generation.brief_revision }}</p>
          <p v-if="generation?.error_message" class="text-sm text-rose-400" role="alert">{{ generation.error_message }}</p>
          <p v-if="generationTitleError" class="text-sm text-amber-400" role="status">Could not load the original suggested title: {{ generationTitleError }}. A local name will be used.</p>
          <p v-if="materialsError" class="text-sm text-amber-400" role="alert">Could not load material colors: {{ materialsError }}. A custom preview color is still available.</p>
          <div v-if="generation" class="grid gap-3 md:grid-cols-2">
            <MotifCandidate v-for="candidate in generation.candidates" :key="candidate.id" :candidate="candidate" :session-id="generation.session_id"
                            :generation-id="generation.id" :revision="generation.brief_revision" :title="generationTitle" :busy="blocked"
                            :materials="materials" @reprocess="reprocess" />
          </div>
        </section>
      </template>
    </template>
    <details class="card text-sm">
      <summary class="cursor-pointer text-slate-400 underline underline-offset-2">Request details{{ pending.length ? ` (${pending.length})` : '' }}</summary>
      <div class="mt-3 space-y-2">
        <p v-if="!pending.length">No requests are awaiting recovery.</p>
        <template v-else>
          <p>Request recovery is active. Requests are never automatically repeated; an unknown outcome may still incur charges.</p>
          <div v-for="item in pending" :key="item.key">
            <p>{{ item.kind }}: {{ pendingStates[item.key] ?? 'checking' }} · key: {{ item.key }}</p>
            <p v-if="pendingDetails[item.key]">{{ pendingDetails[item.key] }}</p>
            <button v-if="item.kind !== 'cancel' && pendingOperations[item.key] && ['queued', 'running'].includes(pendingOperations[item.key].state) && !pendingOperations[item.key].cancellation_requested"
                    class="btn btn-ghost" :disabled="busy || !!recoveryError || status !== 'enabled'" @click="cancel(pendingOperations[item.key], item.sessionId)">Request cancellation</button>
            <button v-if="['not_found', 'unknown', 'outcome_unknown', 'deleted'].includes(pendingStates[item.key])"
                    class="btn btn-ghost" :disabled="busy" @click="forgetPending(item)">Forget recovery record…</button>
          </div>
          <p>Cancellation is only a request and may not stop provider work or charges.</p>
          <button class="btn btn-ghost" :disabled="status !== 'enabled'" @click="refresh">Check status</button>
        </template>
      </div>
    </details>
  </main>
</template>
