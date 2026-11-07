import { onScopeDispose, ref } from "vue";
import { getApiKey } from "../api/client";
import type { WsMessage } from "../api/types";

/** Auto-reconnecting WebSocket for the Kutraker event stream. */
export function useWebSocket(onMessage: (m: WsMessage) => void) {
  const connected = ref(false);
  let ws: WebSocket | null = null;
  let timer: number | undefined;
  let closed = false;

  function open() {
    const proto = location.protocol === "https:" ? "wss" : "ws";
    const key = getApiKey();
    ws = new WebSocket(`${proto}://${location.host}/ws${key ? `?api_key=${encodeURIComponent(key)}` : ""}`);
    ws.onopen = () => { connected.value = true; };
    ws.onmessage = (e) => { try { onMessage(JSON.parse(e.data)); } catch { /* ignore malformed */ } };
    ws.onclose = () => {
      connected.value = false;
      if (!closed) timer = window.setTimeout(open, 2000);
    };
  }

  function close() {
    closed = true;
    window.clearTimeout(timer);
    ws?.close();
  }

  open();
  onScopeDispose(close);
  return { connected, close };
}
