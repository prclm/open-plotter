<script setup lang="ts">
import { computed, onMounted, onUnmounted, ref, watch } from "vue";
import { api } from "../api/client";
import { usePlotterStore } from "../stores/plotter";

const store = usePlotterStore();
const speed = ref(store.status?.speed ?? 30);
const force = ref(store.status?.force ?? 100);
const jogSpeed = ref(store.status?.speed ?? 30);
const jogStep = ref(1);
const active = computed(() => store.queue.active);
const busy = computed(() => !!active.value);
const canReturnToStart = computed(() =>
  !!store.queue.last || active.value?.state === "paused",
);

watch(() => store.status?.speed, (value) => {
  if (value !== null && value !== undefined) speed.value = value;
});
watch(() => store.status?.force, (value) => {
  if (value !== null && value !== undefined) force.value = value;
});

async function act(fn: () => Promise<unknown>) {
  try { await fn(); } catch (e) { store.error = (e as Error).message; }
}

function jog(dx: number, dy: number) {
  if (!store.status?.connected || busy.value) return;
  if (!Number.isFinite(jogStep.value) || jogStep.value <= 0 || jogStep.value > 100
    || !Number.isInteger(jogSpeed.value) || jogSpeed.value < 1 || jogSpeed.value > 80) {
    store.error = "Jog step must be between 0 and 100 mm and jog speed between 1 and 80.";
    return;
  }
  const units = Math.round(jogStep.value * 40);
  const x = dx * units;
  const y = dy * units;
  void act(() => api.send(`VS${jogSpeed.value};PU;PR;PU${x},${y};PA;`));
}

function onKeydown(event: KeyboardEvent) {
  if (event.altKey || event.ctrlKey || event.metaKey || event.shiftKey) return;
  const target = event.target as HTMLElement | null;
  if (target?.isContentEditable || ["INPUT", "SELECT", "TEXTAREA"].includes(target?.tagName ?? "")) return;
  const directions: Record<string, [number, number]> = {
    ArrowLeft: [-1, 0],
    ArrowRight: [1, 0],
    ArrowUp: [0, 1],
    ArrowDown: [0, -1],
  };
  const direction = directions[event.key];
  if (direction && store.status?.connected && !busy.value) {
    event.preventDefault();
    jog(...direction);
  }
}

function testLines() {
  const pressures = [
    Math.max(0, force.value - 10),
    force.value,
    Math.min(500, force.value + 10),
  ];
  const lines = [`VS${speed.value};`];
  for (const [index, pressure] of pressures.entries()) {
    const x = index * 600;
    lines.push(
      `FS${pressure};`,
      `PU${x},0;`,
      `PD${x + 400},0,${x + 400},400,${x},400,${x},0;`,
    );
    const circle = Array.from({ length: 33 }, (_, point) => {
      const angle = point * Math.PI * 2 / 32;
      return `${x + 200 + Math.round(200 * Math.cos(angle))},${200 + Math.round(200 * Math.sin(angle))}`;
    });
    lines.push(`PU${circle[0]};`, `PD${circle.slice(1).join(",")};`);
  }
  return lines;
}

function setSpeed() {
  if (!Number.isInteger(speed.value) || speed.value < 1 || speed.value > 80) {
    store.error = "Speed must be between 1 and 80.";
    return;
  }
  void act(() => api.send(`VS${speed.value};`));
}

function setForce() {
  if (!Number.isInteger(force.value) || force.value < 0 || force.value > 500) {
    store.error = "Force must be between 0 and 500.";
    return;
  }
  void act(() => api.send(`FS${force.value};`));
}

function runPressureTest() {
  if (!Number.isInteger(speed.value) || speed.value < 1 || speed.value > 80
    || !Number.isInteger(force.value) || force.value < 0 || force.value > 500) {
    store.error = "Set a speed from 1 to 80 and force from 0 to 500 before starting the test.";
    return;
  }
  void act(() => api.createRawJob("Pressure test", testLines()));
}

onMounted(() => window.addEventListener("keydown", onKeydown));
onUnmounted(() => window.removeEventListener("keydown", onKeydown));
</script>

<template>
  <section class="card space-y-4">
    <div class="flex flex-wrap items-center justify-between gap-2">
      <h2 class="font-semibold">Manual controls</h2>
      <div class="flex flex-wrap gap-2">
        <button v-if="active?.state === 'running'" class="btn btn-ghost" @click="act(api.pause)">Pause</button>
        <button v-if="active?.state === 'paused'" class="btn" @click="act(api.resume)">Resume</button>
        <button v-if="active" class="btn btn-danger" @click="act(api.cancel)">Stop</button>
      </div>
    </div>

    <div class="flex flex-wrap items-end gap-3">
      <label class="text-sm">Jog step (mm)
        <input v-model.number="jogStep" class="input ml-1 w-20" type="number" min="0.1" max="100" step="0.1" />
      </label>
      <label class="text-sm">Jog speed
        <input v-model.number="jogSpeed" class="input ml-1 w-20" type="number" min="1" max="80" />
      </label>
      <span class="text-xs text-slate-400">Use arrow keys or the controls below to jog.</span>
    </div>

    <div class="grid w-fit grid-cols-3 gap-2" aria-label="Plotter movement">
      <span />
      <button class="btn btn-ghost" aria-label="Move up" :disabled="!store.status?.connected || busy" @click="jog(0, 1)">↑</button>
      <span />
      <button class="btn btn-ghost" aria-label="Move left" :disabled="!store.status?.connected || busy" @click="jog(-1, 0)">←</button>
      <span class="self-center text-center text-xs text-slate-400">Jog</span>
      <button class="btn btn-ghost" aria-label="Move right" :disabled="!store.status?.connected || busy" @click="jog(1, 0)">→</button>
      <span />
      <button class="btn btn-ghost" aria-label="Move down" :disabled="!store.status?.connected || busy" @click="jog(0, -1)">↓</button>
      <span />
    </div>

    <div class="flex flex-wrap items-end gap-3">
      <label class="text-sm">Running speed
        <input v-model.number="speed" class="input ml-1 w-20" type="number" min="1" max="80" />
      </label>
      <button class="btn btn-ghost" :disabled="!store.status?.connected" @click="setSpeed">Set speed</button>
      <label class="text-sm">Running force
        <input v-model.number="force" class="input ml-1 w-20" type="number" min="0" max="500" />
      </label>
      <button class="btn btn-ghost" :disabled="!store.status?.connected" @click="setForce">Set force</button>
    </div>

    <div class="flex flex-wrap gap-2">
      <button class="btn btn-ghost" :disabled="!store.status?.connected || busy" @click="act(() => api.send('PU;'))">Knife up</button>
      <button class="btn btn-ghost" :disabled="!store.status?.connected || busy" @click="act(() => api.send('PD;'))">Knife down</button>
      <button class="btn btn-ghost" :disabled="!store.status?.connected || busy" @click="act(() => api.send('PU;PA0,0;'))">Home (0,0)</button>
      <button class="btn btn-ghost" :disabled="!store.status?.connected || !canReturnToStart || active?.state === 'running'" @click="act(api.returnToStart)">Back to start</button>
      <button class="btn" :disabled="!store.status?.connected || busy" @click="runPressureTest">Pressure test</button>
    </div>
  </section>
</template>
