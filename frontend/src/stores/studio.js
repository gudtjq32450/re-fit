import { defineStore } from "pinia";
import apiClient from "../api/client";
import { FABRIC_PRESET_MAP } from "../studio/fabricPresets";

export const useStudioStore = defineStore("studio", {
  state: () => ({
    prompt: "",
    garmentType: "HOODIE",
    fabricId: "heavyCotton",
    color: "#1f2937",
    gsmWeight: 480,
    roughness: 0.85,
    doubleLayered: true,
    oversizedHood: true,
    size: "L",
    printingText: "RE:FIT",
    lightingPreset: "studio",
    lightAngle: 35,
    garmentAngle: 0,
    interactionMode: "pull",
    windStrength: 0.25,
    solverIterations: 5,
    simBackend: "initializing",
    simStatusText: "물리 엔진 초기화 중...",
    simStats: {
      fps: 0,
      vertices: 0,
      triangles: 0,
      creaseLevel: 0,
    },
    estimatedCost: 70000,
    recommendedDeposit: 85000,
    costBreakdown: null,
    styleAnalysis: null,
  }),
  getters: {
    activeFabric: (state) => FABRIC_PRESET_MAP[state.fabricId] || FABRIC_PRESET_MAP.cotton,
    localEstimatedCost: (state) => {
      const fabric = FABRIC_PRESET_MAP[state.fabricId] || FABRIC_PRESET_MAP.cotton;
      const base = 46000;
      const layerFee = state.doubleLayered ? 7000 : 0;
      const hoodFee = state.oversizedHood ? 3000 : 0;
      const printFee = state.printingText.trim().length > 0 ? 4000 : 0;
      return base + fabric.unitPriceDelta + layerFee + hoodFee + printFee;
    },
  },
  actions: {
    selectFabric(fabricId) {
      const preset = FABRIC_PRESET_MAP[fabricId];
      if (!preset) return;
      this.fabricId = fabricId;
      this.gsmWeight = preset.gsmWeight;
      this.roughness = preset.roughness;
      this.estimatedCost = this.localEstimatedCost;
      this.recommendedDeposit = Math.round(this.estimatedCost * 1.2);
    },
    setSimStatus({ backend, text }) {
      if (backend) this.simBackend = backend;
      if (text) this.simStatusText = text;
    },
    setSimStats(stats) {
      this.simStats = { ...this.simStats, ...stats };
    },
    async analyzeStyle() {
      const { data } = await apiClient.post("/ai/style-analyze/", {
        prompt: this.prompt,
      });
      this.styleAnalysis = data;
      return data;
    },
    async estimateCost() {
      try {
        const { data } = await apiClient.post("/ai/estimate-cost/", {
          garment_type: this.garmentType,
          gsm_weight: this.gsmWeight,
          double_layered: this.doubleLayered,
          oversized_hood: this.oversizedHood,
          printing_text: this.printingText,
          target_quantity: 100,
        });
        this.estimatedCost = data.estimated_unit_cost;
        this.recommendedDeposit = data.recommended_deposit;
        this.costBreakdown = data.breakdown;
        return data;
      } catch {
        this.estimatedCost = this.localEstimatedCost;
        this.recommendedDeposit = Math.round(this.estimatedCost * 1.2);
        return null;
      }
    },
  },
});
