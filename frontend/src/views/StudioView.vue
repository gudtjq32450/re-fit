<template>
  <div class="studio-page">
    <header class="studio-header">
      <div>
        <h1>RE:FIT 3D 인터랙티브 스튜디오</h1>
        <p class="subtitle">{{ store.simStatusText }}</p>
      </div>
      <div class="toolbar">
        <div class="mode-group">
          <button
            class="chip-btn"
            :class="{ active: store.interactionMode === 'pull' }"
            @click="store.interactionMode = 'pull'"
          >
            당기기
          </button>
          <button
            class="chip-btn"
            :class="{ active: store.interactionMode === 'crumple' }"
            @click="store.interactionMode = 'crumple'"
          >
            구기기
          </button>
          <button
            class="chip-btn"
            :class="{ active: store.interactionMode === 'smooth' }"
            @click="store.interactionMode = 'smooth'"
          >
            펴기
          </button>
          <button
            class="chip-btn"
            :class="{ active: store.interactionMode === 'orbit' }"
            @click="store.interactionMode = 'orbit'"
          >
            360° 회전
          </button>
        </div>
        <button class="chip-btn accent" @click="canvasRef?.crumpleAll()">꽉 구겼다 놓기</button>
        <button class="chip-btn" @click="canvasRef?.triggerWindPulse()">바람 펄스</button>
        <button class="chip-btn" @click="canvasRef?.resetCloth()">초기화</button>
      </div>
    </header>

    <div class="studio-layout">
      <div class="viewer-pane">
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
      </div>

      <aside class="control-pane">
        <section class="panel-section">
          <h3>원단 프리셋 (NeDO 물성 연동)</h3>
          <div class="fabric-grid">
            <button
              v-for="fabric in FABRIC_PRESETS"
              :key="fabric.id"
              class="fabric-card"
              :class="{ active: store.fabricId === fabric.id }"
              @click="store.selectFabric(fabric.id)"
            >
              <strong>{{ fabric.name }}</strong>
              <span>{{ fabric.gsmWeight }} GSM</span>
            </button>
          </div>
          <p class="field-note">{{ store.activeFabric.note }}</p>
          <div class="crease-meter">
            <div class="crease-label">
              <span>구김 유지율 {{ Math.round(store.activeFabric.creaseRetention * 100) }}%</span>
              <span>현재 주름도 {{ store.simStats.creaseLevel }}%</span>
            </div>
            <div class="crease-track">
              <div
                class="crease-fill"
                :style="{ width: `${store.simStats.creaseLevel}%` }"
              ></div>
            </div>
          </div>
        </section>

        <section class="panel-section">
          <h3>조명 & 360° 독립 회전</h3>
          <div class="chip-row">
            <button
              v-for="light in LIGHTING_PRESETS"
              :key="light.id"
              class="chip-btn small"
              :class="{ active: store.lightingPreset === light.id }"
              @click="store.lightingPreset = light.id"
            >
              {{ light.name }}
            </button>
          </div>
          <label>조명 회전각 ({{ store.lightAngle }}°)</label>
          <input v-model.number="store.lightAngle" type="range" min="0" max="360" step="1" />

          <label>의류 회전각 ({{ store.garmentAngle }}°)</label>
          <input v-model.number="store.garmentAngle" type="range" min="0" max="360" step="1" />
        </section>

        <section class="panel-section">
          <h3>시뮬레이션 파라미터</h3>
          <label>바람 세기 ({{ store.windStrength.toFixed(2) }})</label>
          <input v-model.number="store.windStrength" type="range" min="0" max="1" step="0.05" />

          <label>원단 거칠기 / 질감 ({{ store.roughness.toFixed(2) }})</label>
          <input v-model.number="store.roughness" type="range" min="0.2" max="1" step="0.02" />
        </section>

        <section class="panel-section">
          <h3>커스텀 디자인 옵션</h3>
          <div class="row">
            <div>
              <label>색상</label>
              <input v-model="store.color" type="color" class="color-input" />
            </div>
            <div>
              <label>사이즈 (XS~3XL)</label>
              <select v-model="store.size">
                <option v-for="s in ['XS', 'S', 'M', 'L', 'XL', '2XL', '3XL']" :key="s" :value="s">
                  {{ s }}
                </option>
              </select>
            </div>
          </div>

          <label>프린팅 문구 (실시간 UV 반영)</label>
          <input v-model="store.printingText" type="text" maxlength="20" placeholder="RE:FIT" />

          <label class="checkbox">
            <input v-model="store.doubleLayered" type="checkbox" /> 겉감 이중 덧댐 + 안감 면
          </label>
          <label class="checkbox">
            <input v-model="store.oversizedHood" type="checkbox" /> 빅 후드 옵션
          </label>
        </section>

        <div class="price-box">
          <div class="price-line">
            <span>예상 제작가</span>
            <strong>{{ store.localEstimatedCost.toLocaleString() }}원</strong>
          </div>
          <div class="price-line">
            <span>권장 공구 예치금</span>
            <strong>{{ Math.round(store.localEstimatedCost * 1.2).toLocaleString() }}원</strong>
          </div>
          <div class="meta-line">
            {{ store.activeFabric.enName }} · triKe {{ store.activeFabric.physics.triKe }} N/m · density
            {{ store.activeFabric.physics.density }} kg/m²
          </div>
        </div>

        <button class="action-btn" @click="store.estimateCost()">RAG 예상 제작가 산출</button>
      </aside>
    </div>
  </div>
</template>

<script setup>
import { ref } from "vue";
import GarmentCanvas3D from "../components/studio/GarmentCanvas3D.vue";
import { FABRIC_PRESETS, LIGHTING_PRESETS } from "../studio/fabricPresets";
import { useStudioStore } from "../stores/studio";

const store = useStudioStore();
const canvasRef = ref(null);
</script>

<style scoped>
.studio-page {
  max-width: 1320px;
  margin: 0 auto;
  padding: 20px 24px 40px;
}

.studio-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  flex-wrap: wrap;
  gap: 16px;
  margin-bottom: 18px;
}
.studio-header h1 {
  margin: 0;
  font-size: 1.45rem;
  color: #f8fafc;
}
.subtitle {
  margin: 4px 0 0;
  font-size: 0.85rem;
  color: #94a3b8;
}

.toolbar {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 8px;
}
.mode-group {
  display: flex;
  gap: 4px;
  background: #0f172a;
  padding: 4px;
  border-radius: 10px;
  border: 1px solid #334155;
}

.chip-btn {
  padding: 8px 12px;
  border-radius: 8px;
  border: 1px solid #334155;
  background: #1e293b;
  color: #e2e8f0;
  font-size: 0.8rem;
  font-weight: 600;
  cursor: pointer;
  transition: all 0.15s ease;
}
.chip-btn.small {
  padding: 6px 10px;
  font-size: 0.75rem;
}
.chip-btn:hover {
  border-color: #38bdf8;
}
.chip-btn.active {
  background: #38bdf8;
  border-color: #38bdf8;
  color: #0f172a;
}
.chip-btn.accent {
  background: rgba(245, 158, 11, 0.16);
  border-color: #f59e0b;
  color: #fde68a;
}
.chip-btn.accent:hover {
  background: #f59e0b;
  color: #0f172a;
}

.crease-meter {
  margin-top: 4px;
  display: flex;
  flex-direction: column;
  gap: 5px;
}
.crease-label {
  display: flex;
  justify-content: space-between;
  font-size: 0.74rem;
  color: #94a3b8;
}
.crease-track {
  height: 6px;
  border-radius: 999px;
  background: #0f172a;
  overflow: hidden;
  border: 1px solid #334155;
}
.crease-fill {
  height: 100%;
  background: linear-gradient(90deg, #38bdf8, #f59e0b);
  transition: width 0.2s ease;
}

.studio-layout {
  display: grid;
  grid-template-columns: 1.45fr 1fr;
  gap: 20px;
  align-items: start;
}

.control-pane {
  background: #1e293b;
  border: 1px solid #334155;
  border-radius: 18px;
  padding: 18px;
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.panel-section {
  display: flex;
  flex-direction: column;
  gap: 8px;
  padding-bottom: 14px;
  border-bottom: 1px solid #334155;
}
.panel-section h3 {
  margin: 0 0 2px;
  font-size: 0.88rem;
  color: #f8fafc;
}

.fabric-grid {
  display: grid;
  grid-template-columns: repeat(3, 1fr);
  gap: 8px;
}
.fabric-card {
  display: flex;
  flex-direction: column;
  gap: 2px;
  align-items: flex-start;
  padding: 10px;
  border-radius: 10px;
  border: 1px solid #334155;
  background: #0f172a;
  color: #e2e8f0;
  cursor: pointer;
  transition: all 0.15s ease;
}
.fabric-card span {
  font-size: 0.72rem;
  color: #94a3b8;
}
.fabric-card.active {
  border-color: #38bdf8;
  background: rgba(56, 189, 248, 0.14);
}
.field-note {
  margin: 2px 0 0;
  font-size: 0.78rem;
  color: #94a3b8;
}

.chip-row {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
  margin-bottom: 4px;
}

.row {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 12px;
}

label {
  font-size: 0.8rem;
  color: #cbd5e1;
}
input[type="text"],
select {
  width: 100%;
  padding: 9px 10px;
  border-radius: 8px;
  border: 1px solid #334155;
  background: #0f172a;
  color: #f8fafc;
  box-sizing: border-box;
}
input[type="range"] {
  width: 100%;
  accent-color: #38bdf8;
}
.color-input {
  width: 100%;
  height: 36px;
  border: 1px solid #334155;
  border-radius: 8px;
  background: #0f172a;
  cursor: pointer;
}
.checkbox {
  display: flex;
  align-items: center;
  gap: 8px;
}

.price-box {
  background: #0f172a;
  padding: 14px;
  border-radius: 12px;
  border: 1px solid #334155;
  display: flex;
  flex-direction: column;
  gap: 6px;
}
.price-line {
  display: flex;
  justify-content: space-between;
  font-size: 0.9rem;
  color: #e2e8f0;
}
.meta-line {
  margin-top: 4px;
  font-size: 0.73rem;
  color: #64748b;
}

.action-btn {
  padding: 12px;
  border: none;
  border-radius: 10px;
  background: #38bdf8;
  color: #0f172a;
  font-weight: 800;
  font-size: 0.92rem;
  cursor: pointer;
}
.action-btn:hover {
  background: #7dd3fc;
}

@media (max-width: 960px) {
  .studio-layout {
    grid-template-columns: 1fr;
  }
}
</style>
