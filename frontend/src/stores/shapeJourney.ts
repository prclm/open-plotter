import { defineStore } from "pinia";
import { ref } from "vue";

export const useShapeJourneyStore = defineStore("shapeJourney", () => {
  const idea = ref("");
  return { idea };
});
