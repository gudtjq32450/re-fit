<template>
  <div class="studio-shell">
    <div class="studio-toolbar">
      <div class="status-cluster">
        <span class="status-tag">INTERACTIVE STUDIO</span>
        <span class="status-msg">{{ store.simStatusText }}</span>
      </div>

      <div class="toolbar-actions">
        <div class="mode-group">
          <button
            class="tool-btn"
            :class="{ active: store.interactionMode === 'pull' }"
            @click="store.interactionMode = 'pull'"
          >
            PULL
          </button>
          <button
            class="tool-btn"
            :class="{ active: store.interactionMode === 'crumple' }"
            @click="store.interactionMode = 'crumple'"
          >
            CRUMPLE
          </button>
          <button
            class="tool-btn"
            :class="{ active: store.interactionMode === 'smooth' }"
            @click="store.interactionMode = 'smooth'"
          >
            SMOOTH
          </button>
          <button
            class="tool-btn"
            :class="{ active: store.interactionMode === 'orbit' }"
            @click="store.interactionMode = 'orbit'"
          >
            360°
          </button>
        </div>

        <button class="tool-btn accent" @click="canvasRef?.crumpleAll()">꽉 구겼다 놓기</button>
        <button class="tool-btn" @click="canvasRef?.triggerWindPulse()">WIND</button>
        <button class="tool-btn" @click="canvasRef?.resetCloth()">RESET</button>
      </div>
    </div>

    <div class="studio-body">
      <section class="viewport-pane">
        <GarmentCanvas3D
          ref="canvasRef"
          :fabric-id="store.fabricId"
          :color="store.color"
          :roughness="store.roughness"
          :size="store.size"
          :printing-text="store.printingText"
          :lighting-preset="store.lightingPreset"
          :light-angle="store.lightAngle"
          :garment-angle="store.garmentAngle"
          :interaction-mode="store.interactionMode"
          :wind-strength="store.windStrength"
          :solver-iterations="store.solverIterations"
          @status-change="store.setSimStatus"
          @stats-update="store.setSimStats"
          @update:garment-angle="(v) => (store.garmentAngle = v)"
        />
      </section>

      <aside class="inspector-pane">
        <section class="panel-block">
          <div class="panel-head">
            <h2>01 / FABRIC</h2>
            <span class="mono-meta">{{ store.gsmWeight }} GSM</span>
          </div>
          <div class="fabric-grid">
            <button
              v-for="fabric in FABRIC_PRESETS"
              :key="fabric.id"
              class="fabric-card"
              :class="{ active: store.fabricId === fabric.id }"
              @click="store.selectFabric(fabric.id)"
            >
              <strong>{{ fabric.name }}</strong>
              <span>{{ fabric.enName.toUpperCase() }}</span>
            </button>
          </div>
          <p class="field-note">{{ store.activeFabric.note }}</p>
          <div class="crease-meter">
            <div class="crease-label">
              <span>RETENTION {{ Math.round(store.activeFabric.creaseRetention * 100) }}%</span>
              <span>CREASE {{ store.simStats.creaseLevel }}%</span>
            </div>
            <div class="crease-track">
              <div
                class="crease-fill"
                :style="{ width: `${store.simStats.creaseLevel}%` }"
              ></div>
            </div>
          </div>
        </section>

        <section class="panel-block">
          <div class="panel-head">
            <h2>02 / COLOR PALETTE</h2>
            <span class="mono-meta">{{ store.color.toUpperCase() }}</span>
          </div>
          <div class="swatch-row">
            <button
              v-for="swatch in COLOR_SWATCHES"
              :key="swatch.key"
              class="swatch"
              :class="{ active: store.color.toLowerCase() === swatch.hex.toLowerCase() }"
              :style="{ background: swatch.hex }"
              :title="swatch.label"
              @click="store.color = swatch.hex"
            />
            <input v-model="store.color" type="color" class="color-picker" title="커스텀 색상" />
          </div>
        </section>

        <section class="panel-block">
          <div class="panel-head">
            <h2>03 / SIZE &amp; PRINT</h2>
            <span class="mono-meta">{{ store.size }}</span>
          </div>
          <div class="size-row">
            <button
              v-for="s in ['XS', 'S', 'M', 'L', 'XL', '2XL', '3XL']"
              :key="s"
              class="size-pill"
              :class="{ active: store.size === s }"
              @click="store.size = s"
            >
              {{ s }}
            </button>
          </div>
          <label class="field-label">PRINTING TEXT (UV)</label>
          <input v-model="store.printingText" type="text" maxlength="20" placeholder="RE:FIT" />
          <div class="toggle-row">
            <label class="checkbox">
              <input v-model="store.doubleLayered" type="checkbox" /> 이중 덧댐
            </label>
            <label class="checkbox">
              <input v-model="store.oversizedHood" type="checkbox" /> 빅 후드
            </label>
          </div>
        </section>

        <section class="panel-block">
          <div class="panel-head">
            <h2>04 / LIGHTING &amp; 360°</h2>
            <span class="mono-meta">L {{ store.lightAngle }}° · G {{ store.garmentAngle }}°</span>
          </div>
          <div class="chip-row">
            <button
              v-for="light in LIGHTING_PRESETS"
              :key="light.id"
              class="tool-btn compact"
              :class="{ active: store.lightingPreset === light.id }"
              @click="store.lightingPreset = light.id"
            >
              {{ light.name }}
            </button>
          </div>
          <label class="field-label">LIGHT ANGLE ({{ store.lightAngle }}°)</label>
          <input v-model.number="store.lightAngle" type="range" min="0" max="360" step="1" />
          <label class="field-label">GARMENT ANGLE ({{ store.garmentAngle }}°)</label>
          <input v-model.number="store.garmentAngle" type="range" min="0" max="360" step="1" />
        </section>

        <section class="panel-block">
          <div class="panel-head">
            <h2>05 / SIMULATION</h2>
            <span class="mono-meta">WIND {{ store.windStrength.toFixed(2) }}</span>
          </div>
          <label class="field-label">WIND STRENGTH ({{ store.windStrength.toFixed(2) }})</label>
          <input v-model.number="store.windStrength" type="range" min="0" max="1" step="0.05" />
          <label class="field-label">ROUGHNESS ({{ store.roughness.toFixed(2) }})</label>
          <input v-model.number="store.roughness" type="range" min="0.2" max="1" step="0.02" />
        </section>

        <div class="price-box">
          <div class="price-line">
            <span>EST. UNIT COST</span>
            <strong>{{ store.localEstimatedCost.toLocaleString() }}원</strong>
          </div>
          <div class="price-line">
            <span>DEPOSIT GUIDE</span>
            <strong>{{ Math.round(store.localEstimatedCost * 1.2).toLocaleString() }}원</strong>
          </div>
          <div class="meta-line">
            {{ store.activeFabric.enName.toUpperCase() }} · triKe {{ store.activeFabric.physics.triKe }} N/m · ρ {{ store.activeFabric.physics.density }} kg/m²
          </div>
        </div>

        <button class="action-btn" @click="store.estimateCost()">RAG ESTIMATE</button>
      </aside>
    </div>
  </div>
</template>

<script setup>
import { ref } from "vue";
import GarmentCanvas3D from "../components/studio/GarmentCanvas3D.vue";
import { FABRIC_PRESETS, LIGHTING_PRESETS } from "../studio/fabricPresets";
import { useStudioStore } from "../stores/studio";

const COLOR_SWATCHES = [
  { key: "black", label: "블랙", hex: "#111827" },
  { key: "charcoal", label: "차콜", hex: "#374151" },
  { key: "navy", label: "네이비", hex: "#1e3a5f" },
  { key: "indigo", label: "인디고", hex: "#314975" },
  { key: "khaki", label: "카키", hex: "#6b705c" },
  { key: "burgundy", label: "버건디", hex: "#6b1f2b" },
  { key: "gray", label: "그레이", hex: "#94a3b8" },
  { key: "cream", label: "크림", hex: "#f5f0e1" },
  { key: "white", label: "화이트", hex: "#f8fafc" },
];

const store = useStudioStore();
const canvasRef = ref(null);
</script>

<style scoped>
.studio-shell {
  display: flex;
  flex-direction: column;
  height: calc(100vh - var(--rf-header-h));
  height: calc(100dvh - var(--rf-header-h));
  overflow: hidden;
  background: var(--rf-bg);
}

.studio-toolbar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  padding: 8px 16px;
  background: var(--rf-surface);
  border-bottom: 1px solid var(--rf-border);
  flex-shrink: 0;
  flex-wrap: wrap;
}

.status-cluster {
  display: flex;
  align-items: center;
  gap: 10px;
  min-width: 0;
}
.status-tag {
  font-family: var(--rf-font-mono);
  font-size: 0.68rem;
  font-weight: 700;
  letter-spacing: 0.14em;
  color: var(--rf-accent);
  padding: 3px 8px;
  border: 1px solid var(--rf-border-strong);
  border-radius: 3px;
  background: var(--rf-accent-soft);
  white-space: nowrap;
}
.status-msg {
  font-size: 0.78rem;
  color: var(--rf-muted);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.toolbar-actions {
  display: flex;
  align-items: center;
  gap: 6px;
  flex-wrap: wrap;
}
.mode-group {
  display: flex;
  gap: 3px;
  padding: 3px;
  background: #000005;
  border: 1px solid var(--rf-border);
  border-radius: 5px;
}

.tool-btn {
  font-family: var(--rf-font-mono);
  font-size: 0.7rem;
  font-weight: 600;
  letter-spacing: 0.08em;
  padding: 6px 10px;
  border-radius: 4px;
  border: 1px solid var(--rf-border);
  background: var(--rf-surface-2);
  color: var(--rf-fg);
  cursor: pointer;
  transition: all 0.14s ease;
}
.tool-btn.compact {
  padding: 5px 9px;
  font-size: 0.68rem;
}
.tool-btn:hover {
  border-color: var(--rf-accent);
  color: var(--rf-accent);
}
.tool-btn.active {
  background: var(--rf-accent);
  border-color: var(--rf-accent);
  color: #000005;
}
.tool-btn.accent {
  border-color: var(--rf-warn);
  color: #fde68a;
  background: rgba(245, 158, 11, 0.12);
}
.tool-btn.accent:hover {
  background: var(--rf-warn);
  color: #000005;
}

.studio-body {
  flex: 1;
  min-height: 0;
  display: grid;
  grid-template-columns: 1fr 400px;
  overflow: hidden;
}

.viewport-pane {
  min-width: 0;
  min-height: 0;
  padding: 12px;
  display: flex;
  flex-direction: column;
}
.viewport-pane :deep(.canvas-wrapper) {
  flex: 1;
  min-height: 0;
  height: 100%;
  border-radius: 6px;
  border: 1px solid var(--rf-border);
}

.inspector-pane {
  background: var(--rf-surface);
  border-left: 1px solid var(--rf-border);
  overflow-y: auto;
  padding: 16px;
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.panel-block {
  display: flex;
  flex-direction: column;
  gap: 9px;
  padding-bottom: 14px;
  border-bottom: 1px solid rgba(255, 255, 255, 0.06);
}
.panel-head {
  display: flex;
  justify-content: space-between;
  align-items: baseline;
}
.panel-head h2 {
  margin: 0;
  font-family: var(--rf-font-mono);
  font-size: 0.72rem;
  font-weight: 700;
  letter-spacing: 0.14em;
  color: var(--rf-accent);
}
.mono-meta {
  font-family: var(--rf-font-mono);
  font-size: 0.68rem;
  color: var(--rf-muted);
}

.fabric-grid {
  display: grid;
  grid-template-columns: repeat(3, 1fr);
  gap: 6px;
}
.fabric-card {
  display: flex;
  flex-direction: column;
  align-items: flex-start;
  gap: 2px;
  padding: 9px 10px;
  border-radius: 4px;
  border: 1px solid var(--rf-border);
  background: var(--rf-surface-2);
  color: var(--rf-fg);
  cursor: pointer;
  transition: all 0.14s ease;
}
.fabric-card strong {
  font-size: 0.8rem;
}
.fabric-card span {
  font-family: var(--rf-font-mono);
  font-size: 0.6rem;
  letter-spacing: 0.08em;
  color: var(--rf-muted);
}
.fabric-card.active {
  border-color: var(--rf-accent);
  background: var(--rf-accent-soft);
}
.field-note {
  margin: 0;
  font-size: 0.74rem;
  color: var(--rf-muted);
  line-height: 1.4;
}

.crease-meter {
  display: flex;
  flex-direction: column;
  gap: 4px;
}
.crease-label {
  display: flex;
  justify-content: space-between;
  font-family: var(--rf-font-mono);
  font-size: 0.65rem;
  letter-spacing: 0.08em;
  color: var(--rf-muted);
}
.crease-track {
  height: 5px;
  background: #000005;
  border: 1px solid var(--rf-border);
  border-radius: 2px;
  overflow: hidden;
}
.crease-fill {
  height: 100%;
  background: linear-gradient(90deg, var(--rf-accent), var(--rf-highlight));
  transition: width 0.2s ease;
}

.swatch-row {
  display: flex;
  flex-wrap: wrap;
  gap: 7px;
  align-items: center;
}
.swatch {
  width: 26px;
  height: 26px;
  border-radius: 4px;
  border: 1px solid rgba(255, 255, 255, 0.22);
  cursor: pointer;
  transition: transform 0.12s ease, border-color 0.12s ease;
}
.swatch:hover {
  transform: scale(1.08);
}
.swatch.active {
  border: 2px solid var(--rf-accent);
  box-shadow: 0 0 0 2px rgba(34, 232, 222, 0.28);
}
.color-picker {
  width: 30px;
  height: 26px;
  padding: 0;
  border: 1px solid var(--rf-border);
  border-radius: 4px;
  background: transparent;
  cursor: pointer;
}

.size-row {
  display: grid;
  grid-template-columns: repeat(7, 1fr);
  gap: 4px;
}
.size-pill {
  font-family: var(--rf-font-mono);
  font-size: 0.7rem;
  font-weight: 600;
  padding: 6px 0;
  border-radius: 4px;
  border: 1px solid var(--rf-border);
  background: var(--rf-surface-2);
  color: var(--rf-fg);
  cursor: pointer;
}
.size-pill.active {
  background: var(--rf-accent);
  border-color: var(--rf-accent);
  color: #000005;
}

.chip-row {
  display: flex;
  flex-wrap: wrap;
  gap: 5px;
}
.field-label {
  font-family: var(--rf-font-mono);
  font-size: 0.65rem;
  letter-spacing: 0.1em;
  color: var(--rf-muted);
}
input[type="text"] {
  width: 100%;
  padding: 8px 10px;
  border-radius: 4px;
  border: 1px solid var(--rf-border);
  background: #000005;
  color: var(--rf-fg);
  font-family: var(--rf-font-mono);
  font-size: 0.82rem;
}
input[type="text"]:focus {
  outline: none;
  border-color: var(--rf-accent);
}
input[type="range"] {
  width: 100%;
  accent-color: var(--rf-accent);
}
.toggle-row {
  display: flex;
  gap: 16px;
}
.checkbox {
  display: flex;
  align-items: center;
  gap: 6px;
  font-size: 0.78rem;
  color: var(--rf-fg);
}

.price-box {
  background: #000005;
  border: 1px solid var(--rf-border);
  border-radius: 5px;
  padding: 12px;
  display: flex;
  flex-direction: column;
  gap: 6px;
}
.price-line {
  display: flex;
  justify-content: space-between;
  font-family: var(--rf-font-mono);
  font-size: 0.78rem;
  color: var(--rf-fg);
}
.meta-line {
  margin-top: 2px;
  font-family: var(--rf-font-mono);
  font-size: 0.64rem;
  color: var(--rf-muted);
}

.action-btn {
  width: 100%;
  padding: 12px;
  border: 1px solid var(--rf-accent);
  border-radius: 5px;
  background: var(--rf-accent);
  color: #000005;
  font-family: var(--rf-font-mono);
  font-size: 0.82rem;
  font-weight: 700;
  letter-spacing: 0.14em;
  cursor: pointer;
  transition: all 0.14s ease;
}
.action-btn:hover {
  background: #6ff5ec;
  box-shadow: 0 0 18px rgba(34, 232, 222, 0.35);
}

@media (max-width: 960px) {
  .studio-shell {
    height: calc(100vh - var(--rf-header-h));
  }
  .studio-body {
    grid-template-columns: 1fr;
    grid-template-rows: 1fr 40dvh;
  }
  .inspector-pane {
    border-left: none;
    border-top: 1px solid var(--rf-border);
  }
}
</style>
