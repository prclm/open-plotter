export type RequestKind = "create" | "refine" | "edit" | "approve" | "generate" | "reprocess" | "cancel" | "delete";
export interface PendingRequest { key: string; kind: RequestKind; sessionId: string | null }

const PREFIX = "kutsail.motif.pending.";
export const SESSION_KEY = "kutsail.motif.session";

export function newRequestKey(): string {
  const bytes = crypto.getRandomValues(new Uint8Array(16));
  return `req_${Array.from(bytes, (byte) => byte.toString(16).padStart(2, "0")).join("")}`;
}

export function savePending(request: PendingRequest): void {
  localStorage.setItem(PREFIX + request.key, JSON.stringify(request));
}

export function removePending(key: string): void {
  localStorage.removeItem(PREFIX + key);
}

export function pendingRequests(): PendingRequest[] {
  const requests: PendingRequest[] = [];
  for (let index = 0; index < localStorage.length; index++) {
    const name = localStorage.key(index);
    if (!name?.startsWith(PREFIX)) continue;
    const value: unknown = JSON.parse(localStorage.getItem(name) ?? "");
    if (!value || typeof value !== "object" || !("key" in value) || !("kind" in value)
        || !("sessionId" in value) || typeof value.key !== "string"
        || name !== PREFIX + value.key || !["create", "refine", "edit", "approve", "generate", "reprocess", "cancel", "delete"].includes(String(value.kind))
        || (typeof value.sessionId !== "string" && value.sessionId !== null)) {
      throw new Error("Stored request recovery data is invalid.");
    }
    requests.push(value as PendingRequest);
  }
  return requests;
}
