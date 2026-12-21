<script setup lang="ts">
import { computed, onMounted, onUnmounted, ref } from "vue";
import { api } from "../api/client";
import type { ChatMessage, Preview } from "../api/types";
import { boundedMessages, extractSvg, loadChat, MAX_INPUT_LENGTH, MAX_MESSAGE_LENGTH, messageBytes, requestMessages, saveChat } from "../chat";
import SvgPreview from "./SvgPreview.vue";

const messages = ref<ChatMessage[]>(loadChat());
const status = ref<"loading" | "enabled" | "disabled" | "error">("loading");
const statusError = ref("");
const draft = ref("");
const draftTooLarge = computed(() => messageBytes(draft.value.trim()) > 8000);
const sending = ref(false);
const chatError = ref("");
const storageError = ref(false);
const selectedSvg = ref("");
const preview = ref<Preview | null>(null);
const previewing = ref(false);
const previewError = ref("");
const filename = ref("generated.svg");
const saving = ref(false);
const saveError = ref("");
const saved = ref("");
let chatRequest = 0;
let previewRequest = 0;
let statusRequest = 0;
let saveRequest = 0;
let pendingPrevious: ChatMessage[] | null = null;

function persist() {
  storageError.value = !saveChat(messages.value);
}

async function checkStatus() {
  const request = ++statusRequest;
  status.value = "loading";
  statusError.value = "";
  try {
    const result = await api.chatStatus();
    if (request !== statusRequest) return;
    if (typeof result.enabled !== "boolean") throw new Error("Invalid chat status response.");
    status.value = result.enabled ? "enabled" : "disabled";
  } catch (error) {
    if (request !== statusRequest) return;
    status.value = "error";
    statusError.value = (error as Error).message || "Could not check chat availability.";
  }
}

async function send() {
  const content = draft.value.trim();
  if (!content || content.length > MAX_INPUT_LENGTH || draftTooLarge.value || sending.value || status.value !== "enabled") return;
  const request = ++chatRequest;
  const previous = messages.value;
  pendingPrevious = previous;
  const outgoing = boundedMessages([...previous, { role: "user", content }]);
  messages.value = outgoing;
  draft.value = "";
  chatError.value = "";
  sending.value = true;
  try {
    const result = await api.chatCompletion(requestMessages(outgoing));
    if (request !== chatRequest) return;
    if (typeof result.content !== "string" || !result.content.trim() || result.content.length > MAX_MESSAGE_LENGTH) {
      throw new Error("The response was empty or too long to store.");
    }
    messages.value = boundedMessages([...outgoing, { role: "assistant", content: result.content }]);
    persist();
  } catch (error) {
    if (request !== chatRequest) return;
    messages.value = previous;
    draft.value = content;
    persist();
    chatError.value = (error as Error).message || "Could not send message.";
  } finally {
    if (request === chatRequest) {
      sending.value = false;
      pendingPrevious = null;
    }
  }
}

function clearChat() {
  if (saving.value) return;
  ++chatRequest;
  ++previewRequest;
  pendingPrevious = null;
  messages.value = [];
  draft.value = "";
  sending.value = false;
  chatError.value = "";
  selectedSvg.value = "";
  preview.value = null;
  previewing.value = false;
  previewError.value = "";
  saveError.value = "";
  saved.value = "";
  persist();
}

async function previewSvg(content: string) {
  if (saving.value) return;
  const svg = extractSvg(content);
  if (!svg) return;
  const request = ++previewRequest;
  selectedSvg.value = svg;
  preview.value = null;
  previewError.value = "";
  saveError.value = "";
  saved.value = "";
  previewing.value = true;
  try {
    const result = await api.previewCode(svg);
    if (request === previewRequest) preview.value = result;
  } catch (error) {
    if (request === previewRequest) previewError.value = (error as Error).message || "Could not preview SVG.";
  } finally {
    if (request === previewRequest) previewing.value = false;
  }
}

async function saveSvg() {
  const name = filename.value.trim();
  if (!preview.value || !selectedSvg.value || !name || saving.value) return;
  const request = ++saveRequest;
  saving.value = true;
  saveError.value = "";
  saved.value = "";
  try {
    const file = await api.createFileFromCode(name, selectedSvg.value);
    if (request === saveRequest) saved.value = `Saved ${file.name}. Find it in Files.`;
  } catch (error) {
    if (request === saveRequest) saveError.value = (error as Error).message || "Could not save SVG.";
  } finally {
    if (request === saveRequest) saving.value = false;
  }
}

onMounted(checkStatus);
onUnmounted(() => {
  ++chatRequest;
  ++previewRequest;
  ++statusRequest;
  ++saveRequest;
  if (pendingPrevious) messages.value = pendingPrevious;
  pendingPrevious = null;
});
</script>

<template>
  <details class="card">
    <summary class="cursor-pointer font-semibold">AI design chat (optional)</summary>
    <div class="mt-3 space-y-3">
      <p class="text-sm text-slate-400">Messages are stored on this device when storage is available and sent to the configured AI service. Do not share sensitive information.</p>
      <p class="text-xs text-slate-400">Only recent messages that fit the server's limits are sent as context; oversized replies are omitted from later requests.</p>
      <p v-if="status === 'loading'" class="text-sm" role="status">Checking chat availability…</p>
      <p v-else-if="status === 'disabled'" class="text-sm text-amber-400">Chat is disabled on the server. An administrator must enable it.</p>
      <div v-else-if="status === 'error'" class="text-sm text-rose-400" role="alert">
        Could not check chat availability: {{ statusError }}
        <button class="btn btn-ghost ml-2" @click="checkStatus">Retry</button>
      </div>
      <p v-if="storageError" class="text-sm text-amber-400" role="status">Chat could not be stored on this device; it will be lost when you leave.</p>
      <div v-if="messages.length" class="max-h-96 space-y-3 overflow-y-auto" aria-label="Chat history">
        <div v-for="(message, index) in messages" :key="index" class="rounded bg-slate-900 p-3">
          <p class="text-sm font-semibold">{{ message.role === 'user' ? 'You' : 'Assistant' }}</p>
          <pre class="mt-1 whitespace-pre-wrap break-words font-sans text-sm">{{ message.content }}</pre>
          <button v-if="message.role === 'assistant' && extractSvg(message.content)" class="btn btn-ghost mt-2"
                  :disabled="saving" @click="previewSvg(message.content)">Preview SVG</button>
        </div>
      </div>
      <form class="space-y-2" @submit.prevent="send">
        <label for="chat-message" class="block text-sm">Message</label>
        <textarea id="chat-message" v-model="draft" :maxlength="MAX_INPUT_LENGTH" class="input min-h-20 w-full"
                  :disabled="status !== 'enabled' || sending" placeholder="Describe a design"></textarea>
        <p v-if="draftTooLarge" class="text-sm text-rose-400">Message exceeds the server's 8,000-byte limit.</p>
        <div class="flex flex-wrap gap-2">
          <button class="btn" :disabled="status !== 'enabled' || sending || !draft.trim() || draftTooLarge">{{ sending ? 'Sending…' : 'Send' }}</button>
          <button type="button" class="btn btn-ghost" :disabled="saving" @click="clearChat">Clear chat</button>
        </div>
      </form>
      <p v-if="chatError" class="text-sm text-rose-400" role="alert">{{ chatError }}</p>
      <section v-if="selectedSvg" class="space-y-2 border-t border-slate-700 pt-3" aria-label="Generated SVG preview">
        <h3 class="font-semibold">Generated SVG preview</h3>
        <p v-if="previewing" class="text-sm" role="status">Generating preview…</p>
        <p v-if="previewError" class="text-sm text-rose-400" role="alert">{{ previewError }}</p>
        <template v-if="preview">
          <SvgPreview :preview="preview" />
          <p class="text-xs text-slate-400">{{ preview.width_mm.toFixed(1) }} × {{ preview.height_mm.toFixed(1) }} mm. Preview only; not saved.</p>
          <form class="flex flex-wrap items-end gap-2" @submit.prevent="saveSvg">
            <label class="text-sm">File name
              <input v-model="filename" class="input ml-2" maxlength="255" required :disabled="saving" />
            </label>
            <button class="btn" :disabled="saving || !filename.trim()">{{ saving ? 'Saving…' : 'Save SVG to Files' }}</button>
          </form>
        </template>
        <p v-if="saveError" class="text-sm text-rose-400" role="alert">{{ saveError }}</p>
        <p v-if="saved" class="text-sm text-emerald-400" role="status">{{ saved }}</p>
      </section>
    </div>
  </details>
</template>
