import { ApiError, getApiKey } from "./client";

export interface Artifact {
  id: string;
  kind: string;
  state: string;
  session_id: string;
  generation_id: string;
  candidate_id: string;
  run_id: string | null;
  brief_revision: number;
}

export interface Run {
  id: string;
  session_id: string;
  generation_id: string;
  candidate_id: string;
  state: string;
  stage: string;
  brief_revision: number;
  check_status: string;
  findings: { issues: unknown[]; warnings: unknown[] };
  diagnostic: { state: string; reason?: string; artifact?: Artifact };
  artifacts: Artifact[];
  error_message?: string;
}

export interface Candidate {
  id: string;
  generation_id: string;
  ordinal: number;
  state: string;
  error_message?: string;
  raw_image: Artifact | null;
  processing_runs: Run[];
}

export interface Generation {
  id: string;
  session_id: string;
  session_version: number;
  brief_revision: number;
  state: string;
  error_message?: string;
  candidates: Candidate[];
}

export interface Session {
  id: string;
  state: string;
  session_version: number;
  current_brief_revision: number;
  idea: string;
  brief_revision: {
    approval: { state: string };
    work_title: { state: string; value?: string; reason?: string };
    brief: {
      subject: string;
      characteristic_features: string[];
      pose_description: string;
      style: string;
      constraints: Record<string, unknown>;
      refinement: {
        completed: boolean;
        pending_question?: string;
        pending_choices?: string[];
      };
    };
  };
}

export interface BriefChanges {
  subject: string;
  characteristic_features: string[];
  pose_description: string;
  style: string;
  constraints: { width_mm: number; height_mm: number };
}

export interface Operation {
  id: string;
  state: string;
  operation_version: number;
  cancellation_requested?: boolean;
  error_message?: string;
}

export interface Lookup {
  status: "found" | "not_found" | "deleted" | "unknown";
  response?: Record<string, unknown>;
  response_status?: number;
  operation?: Operation;
  deletion_operation?: { state: string; error_message?: string; blockers?: unknown[] };
}

async function call<T>(method: string, path: string, body?: unknown, key?: string, version?: number, versionKind = "session"): Promise<T> {
  const headers: Record<string, string> = {};
  const apiKey = getApiKey();
  if (apiKey) headers["X-API-Key"] = apiKey;
  if (body !== undefined) headers["Content-Type"] = "application/json";
  if (key) headers["Idempotency-Key"] = key;
  if (version !== undefined) headers["If-Match"] = `"${versionKind}-${version}"`;
  const response = await fetch(`/api/v1/motifs/${path}`, {
    method, headers, body: body === undefined ? undefined : JSON.stringify(body),
  });
  if (!response.ok) {
    let message = response.statusText;
    try {
      const error = await response.json();
      message = typeof error.detail === "string" ? error.detail : error.error?.message ?? message;
    } catch { /* Response may not be JSON. */ }
    throw new ApiError(response.status, message);
  }
  return response.json();
}

function id(value: string) { return encodeURIComponent(value); }

export const motifs = {
  status: () => call<{ enabled: boolean; provider: string | null }>("GET", "status"),
  session: (sessionId: string) => call<Session>("GET", `sessions/${id(sessionId)}`),
  revision: (sessionId: string, revision: number) =>
    call<{ session_version: number; work_title: { state: string; value?: string } }>(
      "GET", `sessions/${id(sessionId)}/brief-revisions/${revision}`,
    ),
  create: (idea: string, width: number, height: number, key: string) =>
    call<Session>("POST", "sessions", { idea, width_mm: width, height_mm: height }, key),
  refine: (session: Session, body: object, key: string) =>
    call<{ operation_id: string }>("POST", `sessions/${id(session.id)}/refinement`, body, key, session.session_version),
  edit: (session: Session, changes: BriefChanges, key: string) =>
    call<Session>("PATCH", `sessions/${id(session.id)}/brief`,
      { changes }, key, session.session_version),
  approve: (session: Session, key: string) =>
    call<Session>("POST", `sessions/${id(session.id)}/brief-revisions/${session.current_brief_revision}/approval`,
      { decision: "approve" }, key, session.session_version),
  generate: (session: Session, count: number, key: string) =>
    call<Generation>("POST", `sessions/${id(session.id)}/generations`,
      { candidate_count: count, close_small_cutouts: false }, key, session.session_version),
  generation: (generationId: string) => call<Generation>("GET", `generations/${id(generationId)}`),
  lookup: (key: string) => call<Lookup>("POST", "requests/lookup", { idempotency_key: key }),
  reprocess: (candidateId: string, version: number, key: string) =>
    call<Run>("POST", `candidates/${id(candidateId)}/processing-runs`, { close_small_cutouts: false }, key, version),
  cancel: (operation: Operation, key: string) =>
    call<Operation>("POST", `operations/${id(operation.id)}/cancellation`, {}, key, operation.operation_version, "operation"),
  deleteSession: (session: Session, key: string) =>
    call<unknown>("DELETE", `sessions/${id(session.id)}`, undefined, key, session.session_version),
  artifact: async (artifactId: string): Promise<Blob> => {
    const headers: Record<string, string> = {};
    const apiKey = getApiKey();
    if (apiKey) headers["X-API-Key"] = apiKey;
    const response = await fetch(`/api/v1/motifs/artifacts/${id(artifactId)}`, { headers });
    if (!response.ok) throw new ApiError(response.status, `Artifact unavailable (${response.status}).`);
    return response.blob();
  },
};
