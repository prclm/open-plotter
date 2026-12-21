<script setup lang="ts">
import { computed, onMounted, onUnmounted, ref } from "vue";
import { api } from "../api/client";
import type { ChatMessage } from "../api/types";
import { boundedMessages, loadChat, MAX_INPUT_LENGTH, MAX_MESSAGE_LENGTH, messageBytes, requestMessages, saveChat } from "../chat";
import { generatedVariables } from "../theme";
import type { ThemeValues } from "../theme";

defineProps<{ canPreview: boolean; canAccept: boolean }>();
const emit = defineEmits<{ preview: [values: ThemeValues]; accept: []; cancel: [] }>();
const STORAGE_KEY = "kutsail.theme-chat.v1";
const messages = ref<ChatMessage[]>(loadChat(STORAGE_KEY));
const status = ref<"loading" | "enabled" | "disabled" | "error">("loading");
const draft = ref("");
const tooLarge = computed(() => messageBytes(draft.value.trim()) > 8000);
const sending = ref(false);
const error = ref("");
const storageError = ref(false);
let chatRequest = 0;
let statusRequest = 0;

function persist() {
  storageError.value = !saveChat(messages.value, STORAGE_KEY);
}

async function checkStatus() {
  const request = ++statusRequest;
  status.value = "loading";
  try {
    const result = await api.chatStatus();
    if (request !== statusRequest) return;
    if (typeof result.enabled !== "boolean") throw new Error("Invalid chat status.");
    status.value = result.enabled ? "enabled" : "disabled";
  } catch {
    if (request === statusRequest) status.value = "error";
  }
}

async function send() {
  const content = draft.value.trim();
  if (!content || content.length > MAX_INPUT_LENGTH || tooLarge.value || sending.value || status.value !== "enabled") return;
  const request = ++chatRequest;
  const previous = messages.value;
  const outgoing = boundedMessages([...previous, { role: "user", content }]);
  messages.value = outgoing;
  draft.value = "";
  error.value = "";
  sending.value = true;
  try {
    const result = await api.themeChatCompletion(requestMessages(outgoing));
    if (request !== chatRequest) return;
    if (typeof result.content !== "string" || result.content.length > MAX_MESSAGE_LENGTH || !generatedVariables(result.content)) {
      throw new Error("The AI response is not a valid theme.");
    }
    messages.value = boundedMessages([...outgoing, { role: "assistant", content: result.content }]);
    persist();
  } catch (reason) {
    if (request !== chatRequest) return;
    messages.value = previous;
    draft.value = content;
    error.value = (reason as Error).message || "Could not generate a theme.";
  } finally {
    if (request === chatRequest) sending.value = false;
  }
}

function clearChat() {
  ++chatRequest;
  messages.value = [];
  draft.value = "";
  sending.value = false;
  error.value = "";
  emit("cancel");
  persist();
}

function preview(content: string) {
  const values = generatedVariables(content);
  if (values) emit("preview", values);
}

onMounted(checkStatus);
onUnmounted(() => { ++chatRequest; ++statusRequest; });
</script>

<template>
  <details class="border-t border-slate-700 pt-3">
    <summary class="cursor-pointer font-semibold">AI theme chat (optional)</summary>
    <div class="mt-3 space-y-3">
      <p class="text-sm text-slate-400">Messages are stored on this device and sent to the configured AI service. Do not share sensitive information. Only recent messages that fit server limits are sent.</p>
      <p v-if="status === 'loading'" class="text-sm" role="status">Checking chat availability…</p>
      <p v-else-if="status === 'disabled'" class="text-sm text-amber-400">Chat is disabled on the server. An administrator must enable it.</p>
      <p v-else-if="status === 'error'" class="text-sm text-rose-400" role="alert">
        Could not check chat availability. <button type="button" class="btn btn-ghost" @click="checkStatus">Retry</button>
      </p>
      <p v-if="storageError" class="text-sm text-amber-400" role="status">Chat could not be stored on this device; it will be lost when you leave.</p>
      <div v-if="messages.length" class="max-h-96 space-y-3 overflow-y-auto" aria-label="Theme chat history">
        <div v-for="(message, index) in messages" :key="index" class="rounded bg-slate-900 p-3">
          <p class="text-sm font-semibold">{{ message.role === 'user' ? 'You' : 'Assistant' }}</p>
          <pre class="mt-1 whitespace-pre-wrap break-words font-sans text-sm">{{ message.content }}</pre>
          <button v-if="message.role === 'assistant' && generatedVariables(message.content)" type="button"
                  class="btn btn-ghost mt-2" :disabled="!canPreview" @click="preview(message.content)">Preview generated theme</button>
        </div>
      </div>
      <form class="space-y-2" @submit.prevent="send">
        <label for="theme-chat-message" class="block text-sm">Describe a theme</label>
        <textarea id="theme-chat-message" v-model="draft" :maxlength="MAX_INPUT_LENGTH" class="input min-h-20 w-full"
                  :disabled="status !== 'enabled' || sending"></textarea>
        <p v-if="tooLarge" class="text-sm text-rose-400">Message exceeds the server's 8,000-byte limit.</p>
        <div class="flex flex-wrap gap-2">
          <button class="btn" :disabled="status !== 'enabled' || sending || !draft.trim() || tooLarge">{{ sending ? 'Sending…' : 'Generate' }}</button>
          <button type="button" class="btn btn-ghost" @click="clearChat">Clear chat</button>
          <button v-if="canAccept" type="button" class="btn" @click="emit('accept')">Accept previewed theme</button>
          <button v-if="canAccept" type="button" class="btn btn-ghost" @click="emit('cancel')">Discard preview</button>
        </div>
      </form>
      <p v-if="error" class="text-sm text-rose-400" role="alert">{{ error }}</p>
    </div>
  </details>
</template>
