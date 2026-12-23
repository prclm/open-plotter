<script setup lang="ts">
import { computed, onMounted, onUnmounted, ref } from "vue";
import type { Preview } from "../api/types";
import SvgPreview from "./SvgPreview.vue";

const props = defineProps<{ src?: string; label: string; preview?: Preview; maskColor?: string; strokeColor?: string; background?: string }>();
const emit = defineEmits<{ close: [] }>();
const dialog = ref<HTMLDialogElement | null>(null);
const viewport = ref<HTMLDivElement | null>(null);
const zoom = ref(100);
const naturalSize = ref({ width: 0, height: 0 });
const viewportSize = ref({ width: 0, height: 0 });
let observer: ResizeObserver | undefined;
let drag: { pointerId: number; x: number; y: number; left: number; top: number } | null = null;
const dragging = ref(false);

const imageSize = computed(() => {
  const { width, height } = naturalSize.value;
  const space = viewportSize.value;
  if (!width || !height || !space.width || !space.height) return { width: 0, height: 0 };
  const scale = Math.min(space.width / width, space.height / height) * zoom.value / 100;
  return { width: Math.max(1, Math.round(width * scale)), height: Math.max(1, Math.round(height * scale)) };
});

function resize() {
  if (viewport.value) viewportSize.value = { width: viewport.value.clientWidth, height: viewport.value.clientHeight };
}

function imageLoaded(event: Event) {
  const image = event.target as HTMLImageElement;
  naturalSize.value = { width: image.naturalWidth, height: image.naturalHeight };
}

function close() {
  dialog.value?.close();
}

function startDrag(event: PointerEvent) {
  const element = viewport.value;
  if (!element || (event.pointerType === "mouse" && event.button !== 0)) return;
  drag = { pointerId: event.pointerId, x: event.clientX, y: event.clientY, left: element.scrollLeft, top: element.scrollTop };
  dragging.value = true;
  element.setPointerCapture(event.pointerId);
  event.preventDefault();
}

function moveDrag(event: PointerEvent) {
  if (!drag || drag.pointerId !== event.pointerId || !viewport.value) return;
  viewport.value.scrollLeft = drag.left - (event.clientX - drag.x);
  viewport.value.scrollTop = drag.top - (event.clientY - drag.y);
}

function endDrag(event: PointerEvent) {
  if (drag?.pointerId !== event.pointerId) return;
  drag = null;
  dragging.value = false;
}

onMounted(() => {
  dialog.value?.showModal();
  if (props.preview) naturalSize.value = { width: Math.max(1, props.preview.width_mm), height: Math.max(1, props.preview.height_mm) };
  resize();
  if (viewport.value) {
    observer = new ResizeObserver(resize);
    observer.observe(viewport.value);
  }
});
onUnmounted(() => observer?.disconnect());
</script>

<template>
  <Teleport to="body">
  <dialog ref="dialog" :aria-label="`${label} detail viewer`"
          class="fixed inset-0 m-0 h-[100dvh] max-h-none w-full max-w-none border-0 bg-slate-900 p-0 text-slate-100"
          @keydown.esc.stop.prevent="close" @close="emit('close')">
    <div class="flex h-full flex-col">
      <header class="flex flex-wrap items-center justify-between gap-2 border-b border-slate-600 bg-slate-800 p-3">
        <h2 class="font-semibold">{{ label }}</h2>
        <div class="flex flex-wrap items-center gap-2">
          <button type="button" class="btn btn-ghost" aria-label="Zoom out" :disabled="zoom <= 25" @click="zoom -= 25">−</button>
          <label class="sr-only" for="image-zoom">Zoom</label>
          <input id="image-zoom" v-model.number="zoom" type="range" min="25" max="400" step="25" class="w-24" />
          <output class="min-w-12 text-center text-sm" aria-live="polite">{{ zoom }}%</output>
          <button type="button" class="btn btn-ghost" aria-label="Zoom in" :disabled="zoom >= 400" @click="zoom += 25">+</button>
          <button type="button" class="btn btn-ghost" @click="zoom = 100">Fit</button>
          <button type="button" class="btn btn-ghost" autofocus @click="close">Close</button>
        </div>
        <p class="w-full text-xs text-slate-300">Drag to move. Focus the image and use arrow keys to scroll.</p>
      </header>
      <div ref="viewport" class="min-h-0 flex-1 select-none overflow-auto bg-slate-700"
           :class="dragging ? 'cursor-grabbing' : 'cursor-grab'" style="touch-action: none"
           tabindex="0" aria-label="Image; drag or scroll to inspect details"
           @pointerdown="startDrag" @pointermove="moveDrag" @pointerup="endDrag" @pointercancel="endDrag" @lostpointercapture="endDrag"
           @dragstart.prevent>
        <div class="flex min-h-full min-w-full" :style="{ width: `${Math.max(viewportSize.width, imageSize.width)}px`, height: `${Math.max(viewportSize.height, imageSize.height)}px` }">
          <div class="relative m-auto flex-none bg-white" :style="{ width: `${imageSize.width}px`, height: `${imageSize.height}px`, backgroundColor: background }">
            <SvgPreview v-if="preview" :preview="preview" :stroke-color="strokeColor" class="h-full w-full border-0" :style="{ backgroundColor: background }" />
            <template v-else>
              <img :src="src" :alt="label" draggable="false" class="h-full w-full max-w-none"
                   :class="{ 'opacity-0': maskColor }" @load="imageLoaded" />
              <div v-if="maskColor" aria-hidden="true" class="absolute inset-0"
                   :style="{ backgroundColor: maskColor, maskImage: `url('${src}')`, maskSize: 'contain', maskPosition: 'center', maskRepeat: 'no-repeat' }"></div>
            </template>
          </div>
        </div>
      </div>
    </div>
  </dialog>
  </Teleport>
</template>
