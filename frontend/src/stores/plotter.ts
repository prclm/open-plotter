import { defineStore } from "pinia";
import { ref, watch } from "vue";
import { api } from "../api/client";
import type { Job, PlotterStatus, QueueState, WsMessage } from "../api/types";
import { useWebSocket } from "../composables/useWebSocket";

export interface TerminalLine { dir: "tx" | "rx"; text: string; ts: number }

const MAX_LINES = 500;

export const usePlotterStore = defineStore("plotter", () => {
  const status = ref<PlotterStatus | null>(null);
  const queue = ref<QueueState>({ active: null, queued: [], last: null });
  const history = ref<Job[]>([]);
  const terminal = ref<TerminalLine[]>([]);
  const error = ref<string | null>(null);
  const wsConnected = ref(false);

  async function refreshQueue() {
    try {
      [queue.value, history.value] = await Promise.all([api.queue(), api.history()]);
    } catch (e) { error.value = (e as Error).message; }
  }

  function addTerminal(dir: "tx" | "rx", text: string) {
    terminal.value.push({ dir, text, ts: Date.now() });
    if (terminal.value.length > MAX_LINES) terminal.value.splice(0, terminal.value.length - MAX_LINES);
  }

  function onMessage(m: WsMessage) {
    if (m.event === "state.changed") status.value = m.data as unknown as PlotterStatus;
    else if (m.event === "terminal.tx") addTerminal("tx", String(m.data.data));
    else if (m.event === "terminal.rx") addTerminal("rx", String(m.data.data));
    else if (m.event === "plotter.error") error.value = String(m.data.error);
    else if (m.event.startsWith("job.")) {
      // progress events only update the active job in place; everything else refetches
      if (m.event === "job.progress" && queue.value.active?.id === m.data.id) queue.value.active = m.data as unknown as Job;
      else void refreshQueue();
    }
  }

  let started = false;
  function start() {
    if (started) return;
    started = true;
    const { connected } = useWebSocket(onMessage);
    watch(connected, (v) => (wsConnected.value = v), { immediate: true });
    api.status().then((s) => (status.value = s)).catch((e) => (error.value = e.message));
    void refreshQueue();
  }

  return { status, queue, history, terminal, error, wsConnected, start, refreshQueue };
});
