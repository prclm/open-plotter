export interface PlotterStatus {
  connected: boolean;
  port: string | null;
  baudrate: number | null;
  speed: number | null;
  force: number | null;
  last_error: string | null;
  active_job: string | null;
  last_job: string | null;
  queue_length: number;
  driver: string;
  model: string;
}

export interface SerialPort { device: string; description: string; hwid: string }

export type JobState = "queued" | "running" | "paused" | "done" | "cancelled" | "failed";

export interface Job {
  id: number;
  name: string;
  params: Partial<ConvertParams>;
  state: JobState;
  progress: number;
  total: number;
  error: string | null;
  file_id: number | null;
  started_at: number | null;
  finished_at: number | null;
}

export interface QueueState { active: Job | null; queued: Job[]; last: Job | null }

export interface FileRecord { id: number; name: string; width_mm: number; height_mm: number; created_at: number }

export interface Material {
  id: number; name: string; width_mm: number;
  speed: number | null; force: number | null; blade_offset_mm: number; overcut_mm: number;
}

export interface ConvertParams {
  scale: number; rotate_deg: number; mirror_x: boolean; mirror_y: boolean;
  offset_x_mm: number; offset_y_mm: number; speed: number; force: number;
  material_id: number | null; overcut_mm: number;
  material_width_mm?: number | null; tolerance_mm?: number;
}

export interface Preview { width_mm: number; height_mm: number; paths: [number, number][][] }

export interface ChatMessage { role: "user" | "assistant"; content: string }

export interface ChatSettings {
  model: string;
  system_prompt: string;
  theme_system_prompt: string;
  timeout_seconds: number;
  max_output_tokens: number;
  base_url_configured: boolean;
  api_key_configured: boolean;
}

export interface Webhook { id: number; url: string; events: string; enabled: number; has_secret: boolean }

export interface WsMessage { event: string; data: Record<string, unknown> }
