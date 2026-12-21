import type { ChatMessage } from "./api/types";

export const CHAT_STORAGE_KEY = "kutsail.chat.v1";
export const MAX_MESSAGES = 20;
export const MAX_MESSAGE_LENGTH = 128 * 1024;
export const MAX_INPUT_LENGTH = 4000;
const MAX_STORED_LENGTH = 512 * 1024;
const MAX_REQUEST_MESSAGE_BYTES = 8000;
const MAX_REQUEST_BYTES = 64000;

export function boundedMessages(value: unknown): ChatMessage[] {
  if (!Array.isArray(value)) return [];
  const valid = value.filter((item): item is ChatMessage =>
    item !== null && typeof item === "object" &&
    (item.role === "user" || item.role === "assistant") &&
    typeof item.content === "string" && item.content.length > 0 &&
    item.content.length <= MAX_MESSAGE_LENGTH,
  ).slice(-MAX_MESSAGES);
  let length = 0;
  const result: ChatMessage[] = [];
  for (let i = valid.length - 1; i >= 0; i--) {
    length += valid[i].content.length;
    if (length > MAX_STORED_LENGTH) break;
    result.unshift({ role: valid[i].role, content: valid[i].content });
  }
  return result;
}

export const messageBytes = (content: string) => new TextEncoder().encode(content).length;

export function requestMessages(messages: ChatMessage[]): ChatMessage[] {
  if (messages.length && messageBytes(messages[messages.length - 1].content) > MAX_REQUEST_MESSAGE_BYTES) {
    throw new Error("Message exceeds the server's 8,000-byte limit.");
  }
  let total = 0;
  const result: ChatMessage[] = [];
  for (let i = messages.length - 1; i >= 0 && result.length < MAX_MESSAGES; i--) {
    const bytes = messageBytes(messages[i].content);
    if (bytes > MAX_REQUEST_MESSAGE_BYTES || total + bytes > MAX_REQUEST_BYTES) break;
    total += bytes;
    result.unshift(messages[i]);
  }
  return result;
}

export function loadChat(key = CHAT_STORAGE_KEY): ChatMessage[] {
  try {
    const raw = localStorage.getItem(key);
    if (!raw || raw.length > MAX_STORED_LENGTH * 6 + MAX_MESSAGES * 100) return [];
    return boundedMessages(JSON.parse(raw));
  } catch {
    return [];
  }
}

export function saveChat(messages: ChatMessage[], key = CHAT_STORAGE_KEY): boolean {
  try {
    localStorage.setItem(key, JSON.stringify(boundedMessages(messages)));
    return true;
  } catch {
    return false;
  }
}

export function extractSvg(content: string): string | null {
  const find = (text: string): string | null => {
    const tags = /<!--[\s\S]*?-->|<!\[CDATA\[[\s\S]*?\]\]>|<\?[\s\S]*?\?>|<![^>]*>|<\/?[a-z_][\w:.-]*(?=[\s/>])(?:[^<>"']|"[^"]*"|'[^']*')*>/gi;
    let start = -1;
    let depth = 0;
    for (const match of text.matchAll(tags)) {
      const tag = match[0];
      if (/^<svg(?=[\s/>])/i.test(tag)) {
        if (depth === 0) start = match.index;
        if (!/\/\s*>$/.test(tag)) depth++;
        else if (depth === 0) return tag;
      } else if (depth > 0 && /^<\/svg\s*>$/i.test(tag) && --depth === 0) {
        return text.slice(start, match.index + tag.length);
      }
    }
    return null;
  };
  const fences = content.matchAll(/```(?:svg|xml|html)?[ \t]*\r?\n([\s\S]*?)```/gi);
  for (const fence of fences) {
    const svg = find(fence[1]);
    if (svg) return svg;
  }
  return find(content);
}
