import type {
  ChatMessage, ConvertParams, FileRecord, Job, Material, Preview, PlotterStatus, QueueState, SerialPort, Webhook,
} from "./types";
import type { ServerTheme } from "../theme";

const KEY_STORAGE = "kutsail.apiKey";
export const getApiKey = () => { try { return localStorage.getItem(KEY_STORAGE) ?? ""; } catch { return ""; } };
export const setApiKey = (k: string) => localStorage.setItem(KEY_STORAGE, k);

export const getAppName = () => { try { return localStorage.getItem("kutsail.appName") ?? "Kutsail"; } catch { return "Kutsail"; } };
export const setAppName = (name: string) => localStorage.setItem("kutsail.appName", name);

export class ApiError extends Error {
  constructor(public status: number, message: string) { super(message); }
}

async function request<T>(method: string, path: string, body?: unknown): Promise<T> {
  const headers: Record<string, string> = {};
  const key = getApiKey();
  if (key) headers["X-API-Key"] = key;
  let payload: BodyInit | undefined;
  if (body instanceof FormData) payload = body;
  else if (body !== undefined) { headers["Content-Type"] = "application/json"; payload = JSON.stringify(body); }
  const res = await fetch(`/api/v1${path}`, { method, headers, body: payload });
  if (!res.ok) {
    let detail = res.statusText;
    try { const j = await res.json(); detail = typeof j.detail === "string" ? j.detail : JSON.stringify(j.detail); } catch { /* ignore */ }
    throw new ApiError(res.status, detail);
  }
  return res.status === 204 ? (undefined as T) : res.json();
}

export const api = {
  themes: () => request<ServerTheme[]>("GET", "/themes"),
  status: () => request<PlotterStatus>("GET", "/status"),
  ports: () => request<SerialPort[]>("GET", "/serial/ports"),
  connect: (port: string, baudrate = 9600) => request<PlotterStatus>("POST", "/serial/connect", { port, baudrate }),
  disconnect: () => request<PlotterStatus>("POST", "/serial/disconnect"),
  send: (command: string) => request<{ sent: number }>("POST", "/console/send", { command }),

  files: () => request<FileRecord[]>("GET", "/files"),
  upload: (file: File) => { const f = new FormData(); f.append("file", file); return request<FileRecord>("POST", "/files", f); },
  createFileFromCode: (name: string, svg: string) => request<FileRecord>("POST", "/files/code", { name, svg }),
  previewCode: (svg: string) => request<Preview>("POST", "/files/preview-code", { svg }),
  deleteFile: (id: number) => request<void>("DELETE", `/files/${id}`),
  preview: (id: number, p: Partial<ConvertParams>) => request<Preview>("POST", `/files/${id}/preview`, p),

  chatStatus: () => request<{ enabled: boolean }>("GET", "/chat/status"),
  chatCompletion: (messages: ChatMessage[]) => request<{ content: string }>("POST", "/chat/completions", { messages }),
  themeChatCompletion: (messages: ChatMessage[]) => request<{ content: string }>("POST", "/chat/theme-completions", { messages }),

  materials: () => request<Material[]>("GET", "/materials"),
  addMaterial: (m: Partial<Material>) => request<Material>("POST", "/materials", m),
  deleteMaterial: (id: number) => request<void>("DELETE", `/materials/${id}`),

  queue: () => request<QueueState>("GET", "/jobs"),
  history: () => request<Job[]>("GET", "/jobs/history"),
  createJob: (file_id: number, params: Partial<ConvertParams>) => request<Job>("POST", "/jobs", { file_id, params }),
  deleteHistoryJob: (id: number) => request<void>("DELETE", `/jobs/history/${id}`),
  pause: () => request<Job>("POST", "/jobs/pause"),
  resume: () => request<Job>("POST", "/jobs/resume"),
  cancel: () => request<unknown>("POST", "/jobs/cancel"),
  replot: () => request<Job>("POST", "/jobs/replot"),
  returnToStart: () => request<void>("POST", "/jobs/return-start"),
  createRawJob: (name: string, lines: string[]) => request<Job>("POST", "/jobs", { name, lines }),
  removeJob: (id: number) => request<void>("DELETE", `/jobs/${id}`),

  webhooks: () => request<Webhook[]>("GET", "/webhooks"),
  addWebhook: (url: string, events: string, secret?: string) => request<{ id: number }>("POST", "/webhooks", { url, events, secret: secret || null }),
  deleteWebhook: (id: number) => request<void>("DELETE", `/webhooks/${id}`),

  app_name: () => request<{ app_name: string }>("GET", "/app-name"),
  setAppName: (name: string) => request<{ app_name: string }>("POST", "/app-name", { app_name: name }),
};
