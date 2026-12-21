<template>
  <div
    ref="containerRef"
    class="canvas-wrapper"
    :class="{
      'mode-pull': interactionMode === 'pull',
      'mode-crumple': interactionMode === 'crumple',
      'mode-smooth': interactionMode === 'smooth',
      'mode-orbit': interactionMode === 'orbit',
      dragging: isPointerDown,
    }"
  >
    <div class="hud-top">
      <span class="engine-badge" :class="backendClass">
        <span class="dot"></span>
        {{ badgeLabel }}
      </span>
      <span class="hint-pill">{{ interactionHint }}</span>
    </div>

    <div class="hud-bottom">
      <span>{{ stats.vertices.toLocaleString() }} verts · {{ stats.triangles.toLocaleString() }} tris</span>
      <span>주름도 {{ stats.creaseLevel }}% · {{ stats.fps }} FPS</span>
    </div>
  </div>
</template>

<script setup>
import { computed, onBeforeUnmount, onMounted, ref, watch } from "vue";
import * as THREE from "three";
import { RGBELoader } from "three/examples/jsm/loaders/RGBELoader.js";
import { createWorld, probeCapabilities } from "nedo-web-sim";
import { createThreeBinding, createGeometryFromCloth } from "nedo-web-sim/three";
import {
  FABRIC_PRESET_MAP,
  LIGHTING_PRESET_MAP,
  SIZE_SCALE,
} from "../../studio/fabricPresets";
import { buildHangingGarmentCloth } from "../../studio/garmentMesh";
import {
  CreaseMapController,
  getCachedPolyHavenFabric,
  getFabricPBRMaps,
  loadPolyHavenFabricAssets,
} from "../../studio/fabricTextures";

const props = defineProps({
  fabricId: { type: String, default: "heavyCotton" },
  color: { type: String, default: "#1f2937" },
  roughness: { type: Number, default: 0.85 },
  size: { type: String, default: "L" },
  printingText: { type: String, default: "RE:FIT" },
  lightingPreset: { type: String, default: "studio" },
  lightAngle: { type: Number, default: 35 },
  garmentAngle: { type: Number, default: 0 },
  interactionMode: { type: String, default: "pull" },
  windStrength: { type: Number, default: 0.25 },
  solverIterations: { type: Number, default: 5 },
});

const emit = defineEmits(["status-change", "stats-update", "update:garmentAngle"]);

const containerRef = ref(null);
const simBackend = ref("initializing");
const isPointerDown = ref(false);
const stats = ref({ fps: 0, vertices: 0, triangles: 0, creaseLevel: 0 });

const backendClass = computed(() => {
  if (simBackend.value === "nedo-webgpu") return "is-nedo";
  if (simBackend.value === "cpu-fallback") return "is-fallback";
  return "is-init";
});

const badgeLabel = computed(() => {
  if (simBackend.value === "nedo-webgpu") return "NeDO WebGPU · 114K GNN";
  if (simBackend.value === "cpu-fallback") return "CPU Fallback · WebGPU 미지원";
  return "엔진 초기화 중...";
});

const interactionHint = computed(() => {
  if (props.interactionMode === "crumple") return "천 위를 문질러 국소적으로 구겨보세요";
  if (props.interactionMode === "smooth") return "구겨진 부위를 다리미처럼 문질러 펴세요";
  if (props.interactionMode === "orbit") return "좌우로 드래그해 360° 회전하세요";
  return "천 위를 드래그해 당겨보세요";
});

// Three.js objects
let renderer;
let scene;
let camera;
let garmentPivot;
let clothMesh;
let clothMaterial;
let lightRig;
let ambientLight;
let keyLight;
let rimLight;
let printTexture;
let creaseController = null;
let resizeObserver;
let animId = 0;

// Simulation objects
let clothData;
let nedoWorld = null;
let nedoCloth = null;
let nedoBinding = null;
let externalForceBuf = null;
let activeGrabHandle = null;
let windPulseEnergy = 0;

// Fallback CPU Verlet state
let fallbackPrevPos = null;
let fallbackPlasticOffset = null;
let fallbackPinnedSet = null;
let fallbackConstraints = [];
let fallbackGrabIndex = -1;
let fallbackGrabTarget = new THREE.Vector3();

// Pointer / Raycaster
const raycaster = new THREE.Raycaster();
const pointerNdc = new THREE.Vector2();
const dragPlane = new THREE.Plane();
const dragPoint = new THREE.Vector3();
let lastPointerX = 0;
let lastFrameTime = performance.now();
let fpsAccum = 0;
let fpsFrames = 0;
let fpsLastReport = performance.now();

function buildGarmentTexture(colorHex, text, fabricId) {
  const canvas = document.createElement("canvas");
  canvas.width = 512;
  canvas.height = 512;
  const ctx = canvas.getContext("2d");

  const realFabric = getCachedPolyHavenFabric(fabricId);
  if (realFabric?.diffuseImg) {
    // Tile real Poly Haven CC0 fabric photo (2x2 for crisp weave scale)
    const img = realFabric.diffuseImg;
    for (let ty = 0; ty < 2; ty++) {
      for (let tx = 0; tx < 2; tx++) {
        ctx.drawImage(img, tx * 256, ty * 256, 256, 256);
      }
    }
    // Tint fabric with selected dye color while keeping woven fiber highlights
    ctx.save();
    ctx.globalCompositeOperation = "multiply";
    ctx.fillStyle = colorHex || "#1f2937";
    ctx.fillRect(0, 0, 512, 512);
    ctx.restore();

    // Subtle lift so dark colors don't crush real weave detail
    ctx.save();
    ctx.globalCompositeOperation = "screen";
    ctx.fillStyle = "rgba(255, 255, 255, 0.06)";
    ctx.fillRect(0, 0, 512, 512);
    ctx.restore();
  } else {
    // Fallback procedural weave for linen/canvas or while CC0 photo loads
    ctx.fillStyle = colorHex || "#1f2937";
    ctx.fillRect(0, 0, canvas.width, canvas.height);

    const grainAlpha = fabricId === "silk" ? 0.03 : fabricId === "linen" ? 0.1 : 0.06;
    ctx.strokeStyle = `rgba(255, 255, 255, ${grainAlpha})`;
    ctx.lineWidth = 1;
    for (let i = 0; i < 512; i += 8) {
      ctx.beginPath();
      ctx.moveTo(i, 0);
      ctx.lineTo(i, 512);
      ctx.stroke();
    }
    ctx.strokeStyle = `rgba(0, 0, 0, ${grainAlpha})`;
    for (let j = 0; j < 512; j += 8) {
      ctx.beginPath();
      ctx.moveTo(0, j);
      ctx.lineTo(512, j);
      ctx.stroke();
    }
  }

  // Subtle center collar shadow / seam accent
  const grad = ctx.createLinearGradient(0, 0, 0, 512);
  grad.addColorStop(0, "rgba(0,0,0,0.16)");
  grad.addColorStop(0.18, "rgba(0,0,0,0)");
  grad.addColorStop(1, "rgba(0,0,0,0.22)");
  ctx.fillStyle = grad;
  ctx.fillRect(0, 0, 512, 512);

  // Hem stitch line near bottom
  ctx.setLineDash([6, 4]);
  ctx.strokeStyle = "rgba(255,255,255,0.24)";
  ctx.lineWidth = 2;
  ctx.beginPath();
  ctx.moveTo(12, 473);
  ctx.lineTo(500, 473);
  ctx.stroke();
  ctx.setLineDash([]);

  // Custom printing artwork
  if (text && text.trim()) {
    ctx.save();
    ctx.fillStyle = "rgba(248, 250, 252, 0.94)";
    ctx.font = "800 54px Inter, Pretendard, sans-serif";
    ctx.textAlign = "center";
    ctx.textBaseline = "middle";
    ctx.fillText(text.trim(), 256, 205);

    ctx.fillStyle = "rgba(56, 189, 248, 0.88)";
    ctx.font = "600 14px Inter, Pretendard, sans-serif";
    ctx.fillText("DON'T FIT IN. RE:FIT.", 256, 248);
    ctx.restore();
  }

  const texture = new THREE.CanvasTexture(canvas);
  texture.colorSpace = THREE.SRGBColorSpace;
  texture.needsUpdate = true;
  return texture;
}

function applyLightingPreset() {
  const preset = LIGHTING_PRESET_MAP[props.lightingPreset] || LIGHTING_PRESET_MAP.studio;
  if (!scene || !renderer) return;
  scene.background = new THREE.Color(preset.background);
  renderer.toneMappingExposure = preset.exposure;
  ambientLight.color.set(preset.ambientColor);
  ambientLight.intensity = preset.ambientIntensity;
  keyLight.color.set(preset.keyColor);
  keyLight.intensity = preset.keyIntensity;
  rimLight.color.set(preset.rimColor);
  rimLight.intensity = preset.rimIntensity;
  const rad = THREE.MathUtils.degToRad(props.lightAngle);
  lightRig.rotation.y = rad;
  if (scene.environmentRotation) {
    scene.environmentRotation.y = rad;
  }
}

function applyFabricScalars() {
  if (!clothMaterial) return;
  const preset = FABRIC_PRESET_MAP[props.fabricId] || FABRIC_PRESET_MAP.cotton;
  const realFabric = getCachedPolyHavenFabric(props.fabricId);
  // IMPORTANT: Three.js multiplies material.roughness * roughnessMap.g.
  // Low roughnessMap values make matte cotton/denim look like plastic, so apply
  // roughnessMap only on glossy silk; matte fabrics use calibrated scalar roughness.
  clothMaterial.roughness = props.roughness;
  clothMaterial.metalness = 0.0;
  clothMaterial.sheen = preset.sheen;
  clothMaterial.sheenRoughness = preset.sheenRoughness;
  clothMaterial.envMapIntensity = preset.envMapIntensity ?? 0.22;
  clothMaterial.normalMap = null;
  clothMaterial.roughnessMap = props.fabricId === "silk" ? (realFabric?.roughnessMap || null) : null;
  clothMaterial.bumpScale = preset.bumpScale ?? 0.28;
  clothMaterial.needsUpdate = true;
}

function applyFabricTexture() {
  if (!clothMaterial) return;
  if (printTexture) printTexture.dispose();
  printTexture = buildGarmentTexture(props.color, props.printingText, props.fabricId);
  clothMaterial.map = printTexture;
  clothMaterial.needsUpdate = true;
}

async function ensurePolyHavenFabricLoaded(fabricId) {
  try {
    const loaded = await loadPolyHavenFabricAssets(fabricId);
    if (loaded && props.fabricId === fabricId) {
      applyFabricScalars();
      applyFabricTexture();
    }
  } catch (err) {
    console.warn(`[RE:FIT] Failed to load Poly Haven texture for ${fabricId}:`, err);
  }
}

function applyFabricVisuals() {
  applyFabricScalars();
  applyFabricTexture();
  ensurePolyHavenFabricLoaded(props.fabricId);
}

function applyGarmentScale() {
  if (!garmentPivot) return;
  const [sx, sy, sz] = SIZE_SCALE[props.size] || [1, 1, 1];
  garmentPivot.scale.set(sx, sy, sz);
}

function buildFallbackConstraints(positions, triangles) {
  const seen = new Set();
  const list = [];
  const addEdge = (a, b) => {
    const i0 = Math.min(a, b);
    const i1 = Math.max(a, b);
    const key = `${i0}_${i1}`;
    if (seen.has(key)) return;
    seen.add(key);
    const dx = positions[i0 * 3] - positions[i1 * 3];
    const dy = positions[i0 * 3 + 1] - positions[i1 * 3 + 1];
    const dz = positions[i0 * 3 + 2] - positions[i1 * 3 + 2];
    list.push([i0, i1, Math.hypot(dx, dy, dz)]);
  };
  for (let i = 0; i < triangles.length; i += 3) {
    const a = triangles[i];
    const b = triangles[i + 1];
    const c = triangles[i + 2];
    addEdge(a, b);
    addEdge(b, c);
    addEdge(c, a);
  }
  return list;
}

function stepFallbackCloth(dt, elapsedSec) {
  if (!clothMesh || !fallbackPrevPos) return;
  const posAttr = clothMesh.geometry.attributes.position;
  const pos = posAttr.array;
  const preset = FABRIC_PRESET_MAP[props.fabricId] || FABRIC_PRESET_MAP.cotton;
  const damping = Math.max(0.92, Math.min(0.985, 0.968 + (preset.physics.dampingRate - 0.2) * 0.03));
  const gravity = -9.81 * (0.65 + preset.physics.density);
  const wind = props.windStrength + windPulseEnergy;
  const invMassStep = dt * dt;

  const vCount = pos.length / 3;
  const relaxDecay = 1 - (1 - (preset.creaseRetention ?? 0.6)) * dt * 0.25;
  for (let i = 0; i < vCount; i++) {
    if (fallbackPinnedSet[i]) continue;
    const ix = i * 3;
    const x = pos[ix];
    const y = pos[ix + 1];
    const z = pos[ix + 2];
    const vx = (x - fallbackPrevPos[ix]) * damping;
    const vy = (y - fallbackPrevPos[ix + 1]) * damping;
    const vz = (z - fallbackPrevPos[ix + 2]) * damping;

    fallbackPrevPos[ix] = x;
    fallbackPrevPos[ix + 1] = y;
    fallbackPrevPos[ix + 2] = z;

    const gust =
      (Math.sin(elapsedSec * 2.2 + y * 3.1 + x * 1.9) * 0.6 +
        Math.cos(elapsedSec * 3.7 + x * 2.8) * 0.4 +
        0.35) *
      wind *
      (2.4 / Math.max(0.18, preset.physics.density * 3.2));

    // Gently decay residual 3D crumple offset (linen stays crumpled longest, silk relaxes faster)
    if (fallbackPlasticOffset) {
      fallbackPlasticOffset[ix] *= relaxDecay;
      fallbackPlasticOffset[ix + 1] *= relaxDecay;
      fallbackPlasticOffset[ix + 2] *= relaxDecay;
    }

    const ox = fallbackPlasticOffset ? fallbackPlasticOffset[ix] : 0;
    const oy = fallbackPlasticOffset ? fallbackPlasticOffset[ix + 1] : 0;
    const oz = fallbackPlasticOffset ? fallbackPlasticOffset[ix + 2] : 0;

    pos[ix] = x + vx + gust * 0.35 * invMassStep + ox * 0.08;
    pos[ix + 1] = y + vy + gravity * invMassStep + oy * 0.08;
    pos[ix + 2] = z + vz + gust * 2.2 * invMassStep + oz * 0.14;
  }

  // Soft grab target in CPU fallback mode
  if (fallbackGrabIndex >= 0 && !fallbackPinnedSet[fallbackGrabIndex]) {
    const ix = fallbackGrabIndex * 3;
    pos[ix] = THREE.MathUtils.lerp(pos[ix], fallbackGrabTarget.x, 0.65);
    pos[ix + 1] = THREE.MathUtils.lerp(pos[ix + 1], fallbackGrabTarget.y, 0.65);
    pos[ix + 2] = THREE.MathUtils.lerp(pos[ix + 2], fallbackGrabTarget.z, 0.65);
  }

  const stiffnessRatio = Math.min(1, 0.65 + preset.physics.triKe / 90);
  const iterations = Math.min(6, Math.max(3, props.solverIterations));
  for (let iter = 0; iter < iterations; iter++) {
    for (let c = 0; c < fallbackConstraints.length; c++) {
      const [i0, i1, restLen] = fallbackConstraints[c];
      const a = i0 * 3;
      const b = i1 * 3;
      const dx = pos[b] - pos[a];
      const dy = pos[b + 1] - pos[a + 1];
      const dz = pos[b + 2] - pos[a + 2];
      const dist = Math.hypot(dx, dy, dz) || 1e-6;
      const diff = ((dist - restLen) / dist) * stiffnessRatio;
      const p0 = fallbackPinnedSet[i0];
      const p1 = fallbackPinnedSet[i1];
      if (p0 && p1) continue;
      if (p0) {
        pos[b] -= dx * diff;
        pos[b + 1] -= dy * diff;
        pos[b + 2] -= dz * diff;
      } else if (p1) {
        pos[a] += dx * diff;
        pos[a + 1] += dy * diff;
        pos[a + 2] += dz * diff;
      } else {
        const half = diff * 0.5;
        pos[a] += dx * half;
        pos[a + 1] += dy * half;
        pos[a + 2] += dz * half;
        pos[b] -= dx * half;
        pos[b + 1] -= dy * half;
        pos[b + 2] -= dz * half;
      }
    }
  }

  posAttr.needsUpdate = true;
  clothMesh.geometry.computeVertexNormals();
}

let windWasZero = false;
let crumplePulseTimer = 0;
function applyNedoWind(elapsedSec, dt = 0.016) {
  if (!nedoCloth || !externalForceBuf) return;
  if (crumplePulseTimer > 0) {
    crumplePulseTimer = Math.max(0, crumplePulseTimer - dt);
    return;
  }
  const wind = props.windStrength + windPulseEnergy;
  if (wind <= 0.001) {
    if (!windWasZero) {
      externalForceBuf.fill(0);
      nedoCloth.setExternalForces(externalForceBuf);
      windWasZero = true;
    }
    return;
  }
  windWasZero = false;
  const pos = clothData.positions;
  for (let i = 0; i < clothData.vertexCount; i++) {
    const ix = i * 3;
    const x = pos[ix];
    const y = pos[ix + 1];
    const wave =
      Math.sin(elapsedSec * 2.1 + y * 3.2 + x * 1.8) * 0.55 +
      Math.cos(elapsedSec * 3.5 + x * 2.7) * 0.45 +
      0.3;
    externalForceBuf[ix] = wave * wind * 0.0025;
    externalForceBuf[ix + 1] = 0;
    externalForceBuf[ix + 2] = wave * wind * 0.014;
  }
  nedoCloth.setExternalForces(externalForceBuf);
}

function findClosestVertexIndex(worldPoint) {
  const localPt = clothMesh.worldToLocal(worldPoint.clone());
  const arr = clothMesh.geometry.attributes.position.array;
  let bestIdx = -1;
  let bestDistSq = Infinity;
  for (let i = 0; i < arr.length / 3; i++) {
    const dx = arr[i * 3] - localPt.x;
    const dy = arr[i * 3 + 1] - localPt.y;
    const dz = arr[i * 3 + 2] - localPt.z;
    const dSq = dx * dx + dy * dy + dz * dz;
    if (dSq < bestDistSq) {
      bestDistSq = dSq;
      bestIdx = i;
    }
  }
  return { index: bestIdx, localPt };
}

function updatePointerNdc(event) {
  const rect = renderer.domElement.getBoundingClientRect();
  pointerNdc.x = ((event.clientX - rect.left) / rect.width) * 2 - 1;
  pointerNdc.y = -((event.clientY - rect.top) / rect.height) * 2 + 1;
}

function applyBrushAtEvent(event) {
  if (!clothMesh || !creaseController || !camera) return;
  updatePointerNdc(event);
  raycaster.setFromCamera(pointerNdc, camera);
  // Cloth deforms every frame; refresh boundingSphere so raycast never misses moved vertices
  clothMesh.geometry.computeBoundingSphere();
  const hits = raycaster.intersectObject(clothMesh, false);
  if (!hits.length) return;

  const hit = hits[0];
  const uv = hit.uv;
  if (!uv) return;

  const preset = FABRIC_PRESET_MAP[props.fabricId] || FABRIC_PRESET_MAP.cotton;
  const retention = preset.creaseRetention ?? 0.6;

  if (props.interactionMode === "crumple") {
    creaseController.stampCrumple(uv.x, uv.y, retention, 38);
    if (simBackend.value !== "nedo-webgpu" && fallbackPrevPos && fallbackPlasticOffset) {
      const localPt = clothMesh.worldToLocal(hit.point.clone());
      const posAttr = clothMesh.geometry.attributes.position;
      const arr = posAttr.array;
      const radius = 0.28;
      const radiusSq = radius * radius;
      for (let i = 0; i < clothData.vertexCount; i++) {
        if (fallbackPinnedSet[i]) continue;
        const ix = i * 3;
        const dx = arr[ix] - localPt.x;
        const dy = arr[ix + 1] - localPt.y;
        const dz = arr[ix + 2] - localPt.z;
        const dSq = dx * dx + dy * dy + dz * dz;
        if (dSq < radiusSq) {
          const w = 1 - Math.sqrt(dSq) / radius;
          const ridge = (i % 2 === 0 ? 1 : -1) * 0.055 * w * (0.55 + retention);
          const pinchX = -dx * 0.16 * w;
          const pinchY = -dy * 0.12 * w;
          arr[ix] += pinchX;
          arr[ix + 1] += pinchY;
          arr[ix + 2] += ridge;
          fallbackPlasticOffset[ix] = THREE.MathUtils.clamp(
            fallbackPlasticOffset[ix] + pinchX * 0.65,
            -0.14,
            0.14
          );
          fallbackPlasticOffset[ix + 1] = THREE.MathUtils.clamp(
            fallbackPlasticOffset[ix + 1] + pinchY * 0.5,
            -0.1,
            0.1
          );
          fallbackPlasticOffset[ix + 2] = THREE.MathUtils.clamp(
            fallbackPlasticOffset[ix + 2] + ridge * 0.85,
            -0.16,
            0.16
          );
        }
      }
      posAttr.needsUpdate = true;
      clothMesh.geometry.computeVertexNormals();
    } else if (simBackend.value === "nedo-webgpu" && nedoCloth) {
      const localPt = clothMesh.worldToLocal(hit.point.clone());
      if (!activeGrabHandle) {
        const { index } = findClosestVertexIndex(hit.point);
        if (index >= 0) {
          activeGrabHandle = nedoCloth.grab(
            index,
            [localPt.x, localPt.y, localPt.z + 0.16],
            { radius: 0.22, stiffness: 900, maxForce: 32, damping: 1.4 }
          );
        }
      } else {
        activeGrabHandle.setTarget([
          localPt.x,
          localPt.y,
          localPt.z + Math.sin(performance.now() * 0.025) * 0.18,
        ]);
      }
    }
  } else if (props.interactionMode === "smooth") {
    creaseController.stampSmooth(uv.x, uv.y, 46);
    if (simBackend.value !== "nedo-webgpu" && fallbackPrevPos && fallbackPlasticOffset) {
      const localPt = clothMesh.worldToLocal(hit.point.clone());
      const posAttr = clothMesh.geometry.attributes.position;
      const arr = posAttr.array;
      const rest = clothData.restPositions;
      const radius = 0.32;
      const radiusSq = radius * radius;
      for (let i = 0; i < clothData.vertexCount; i++) {
        if (fallbackPinnedSet[i]) continue;
        const ix = i * 3;
        const dx = arr[ix] - localPt.x;
        const dy = arr[ix + 1] - localPt.y;
        const dSq = dx * dx + dy * dy;
        if (dSq < radiusSq) {
          const w = (1 - Math.sqrt(dSq) / radius) * 0.36;
          arr[ix] = THREE.MathUtils.lerp(arr[ix], rest[ix], w);
          arr[ix + 1] = THREE.MathUtils.lerp(arr[ix + 1], rest[ix + 1], w);
          arr[ix + 2] = THREE.MathUtils.lerp(arr[ix + 2], rest[ix + 2], w);
          fallbackPlasticOffset[ix] *= 1 - w * 1.4;
          fallbackPlasticOffset[ix + 1] *= 1 - w * 1.4;
          fallbackPlasticOffset[ix + 2] *= 1 - w * 1.4;
        }
      }
      posAttr.needsUpdate = true;
      clothMesh.geometry.computeVertexNormals();
    }
  }

  stats.value = { ...stats.value, creaseLevel: creaseController.getLevel() };
  emit("stats-update", stats.value);
}

function onPointerDown(event) {
  if (!renderer || !camera || !clothMesh) return;
  isPointerDown.value = true;
  lastPointerX = event.clientX;
  renderer.domElement.setPointerCapture?.(event.pointerId);

  if (props.interactionMode === "crumple" || props.interactionMode === "smooth") {
    applyBrushAtEvent(event);
    return;
  }

  if (props.interactionMode !== "pull") return;

  updatePointerNdc(event);
  raycaster.setFromCamera(pointerNdc, camera);
  clothMesh.geometry.computeBoundingSphere();
  const hits = raycaster.intersectObject(clothMesh, false);
  if (!hits.length) return;

  const hitPoint = hits[0].point.clone();
  const camDir = new THREE.Vector3();
  camera.getWorldDirection(camDir);
  dragPlane.setFromNormalAndCoplanarPoint(camDir, hitPoint);

  const { index, localPt } = findClosestVertexIndex(hitPoint);
  if (index < 0) return;

  if (simBackend.value === "nedo-webgpu" && nedoCloth) {
    activeGrabHandle?.release?.();
    activeGrabHandle = nedoCloth.grab(
      index,
      [localPt.x, localPt.y, localPt.z],
      { radius: 0.18, stiffness: 900, maxForce: 32, damping: 1.5 }
    );
  } else {
    fallbackGrabIndex = index;
    fallbackGrabTarget.copy(localPt);
  }
}

function onPointerMove(event) {
  if (!isPointerDown.value || !renderer || !camera) return;
  if (event.pointerType === "mouse" && (event.buttons & 1) === 0) {
    onPointerUp(event);
    return;
  }

  if (props.interactionMode === "orbit") {
    const dx = event.clientX - lastPointerX;
    lastPointerX = event.clientX;
    const nextAngle = ((props.garmentAngle + dx * 0.6) % 360 + 360) % 360;
    emit("update:garmentAngle", Math.round(nextAngle));
    return;
  }

  if (props.interactionMode === "crumple" || props.interactionMode === "smooth") {
    applyBrushAtEvent(event);
    return;
  }

  if (!activeGrabHandle && fallbackGrabIndex < 0) return;

  updatePointerNdc(event);
  raycaster.setFromCamera(pointerNdc, camera);
  if (!raycaster.ray.intersectPlane(dragPlane, dragPoint)) return;

  const localPt = clothMesh.worldToLocal(dragPoint.clone());
  if (simBackend.value === "nedo-webgpu" && activeGrabHandle) {
    activeGrabHandle.setTarget([localPt.x, localPt.y, localPt.z]);
  } else if (fallbackGrabIndex >= 0) {
    fallbackGrabTarget.copy(localPt);
  }
}

function onPointerUp(event) {
  isPointerDown.value = false;
  renderer?.domElement?.releasePointerCapture?.(event.pointerId);
  if (activeGrabHandle) {
    activeGrabHandle.release();
    activeGrabHandle = null;
  }
  fallbackGrabIndex = -1;
}

function triggerWindPulse() {
  windPulseEnergy = 0.85;
}

function crumpleAll() {
  const preset = FABRIC_PRESET_MAP[props.fabricId] || FABRIC_PRESET_MAP.cotton;
  const retention = preset.creaseRetention ?? 0.6;
  creaseController?.crumpleAll(retention);
  windPulseEnergy = 0.5;

  if (simBackend.value !== "nedo-webgpu" && clothMesh && fallbackPrevPos && fallbackPlasticOffset) {
    const posAttr = clothMesh.geometry.attributes.position;
    const arr = posAttr.array;
    const rest = clothData.restPositions;
    for (let i = 0; i < clothData.vertexCount; i++) {
      if (fallbackPinnedSet[i]) continue;
      const ix = i * 3;
      const x = rest[ix];
      const y = rest[ix + 1];
      const ox = -x * (0.28 + retention * 0.22) + Math.sin(y * 9.0 + x * 4.0) * 0.04;
      const oy = (0.72 - y) * 0.14 * (0.6 + retention);
      const oz =
        Math.sin(x * 11.0 + y * 7.0) * 0.095 * (0.55 + retention) +
        Math.cos(x * 6.5 - y * 10.0) * 0.065;
      fallbackPlasticOffset[ix] = THREE.MathUtils.clamp(ox, -0.18, 0.18);
      fallbackPlasticOffset[ix + 1] = THREE.MathUtils.clamp(oy, -0.12, 0.12);
      fallbackPlasticOffset[ix + 2] = THREE.MathUtils.clamp(oz, -0.18, 0.18);
      arr[ix] = rest[ix] + fallbackPlasticOffset[ix];
      arr[ix + 1] = rest[ix + 1] + fallbackPlasticOffset[ix + 1];
      arr[ix + 2] = rest[ix + 2] + fallbackPlasticOffset[ix + 2];
    }
    posAttr.needsUpdate = true;
    clothMesh.geometry.computeVertexNormals();
  } else if (simBackend.value === "nedo-webgpu" && nedoCloth && externalForceBuf) {
    for (let i = 0; i < clothData.vertexCount; i++) {
      const ix = i * 3;
      const x = clothData.restPositions[ix];
      const y = clothData.restPositions[ix + 1];
      externalForceBuf[ix] = -x * 0.22;
      externalForceBuf[ix + 1] = (0.75 - y) * 0.09;
      externalForceBuf[ix + 2] = Math.sin(x * 10 + y * 8) * 0.28;
    }
    nedoCloth.setExternalForces(externalForceBuf);
    crumplePulseTimer = 0.45;
    windWasZero = false;
  }

  stats.value = {
    ...stats.value,
    creaseLevel: creaseController?.getLevel() ?? 0,
  };
  emit("stats-update", stats.value);
}

function resetCloth() {
  windPulseEnergy = 0;
  crumplePulseTimer = 0;
  creaseController?.reset();
  fallbackPlasticOffset?.fill(0);
  if (activeGrabHandle) {
    activeGrabHandle.release();
    activeGrabHandle = null;
  }
  fallbackGrabIndex = -1;

  if (simBackend.value === "nedo-webgpu" && nedoCloth) {
    nedoCloth.reset(new Float32Array(clothData.restPositions));
    nedoBinding?.update?.();
  } else if (clothMesh && fallbackPrevPos) {
    const posAttr = clothMesh.geometry.attributes.position;
    posAttr.array.set(clothData.restPositions);
    fallbackPrevPos.set(clothData.restPositions);
    posAttr.needsUpdate = true;
    clothMesh.geometry.computeVertexNormals();
  }

  stats.value = { ...stats.value, creaseLevel: 0 };
  emit("stats-update", stats.value);
}

defineExpose({ triggerWindPulse, crumpleAll, resetCloth });

async function initSimulation() {
  let useWebGPU = false;
  try {
    const caps = await probeCapabilities();
    useWebGPU = Boolean(caps?.webgpu);
  } catch {
    useWebGPU = Boolean(typeof navigator !== "undefined" && navigator.gpu);
  }

  if (!useWebGPU) {
    simBackend.value = "cpu-fallback";
    emit("status-change", {
      backend: "cpu-fallback",
      text: "이 브라우저는 WebGPU가 비활성화되어 있어 CPU 스프링 폴백 모드로 실행 중입니다.",
    });
    return;
  }

  try {
    const preset = FABRIC_PRESET_MAP[props.fabricId] || FABRIC_PRESET_MAP.cotton;
    nedoWorld = await createWorld({
      fixedDt: 1 / 180,
      maxSubsteps: 2,
      solverIterations: Math.min(4, props.solverIterations),
      precision: "auto",
      contact: { refreshMode: "substep" },
      preloadPipelines: ["cloth", "skinning"],
    });

    nedoCloth = nedoWorld.addCloth({
      positions: clothData.positions,
      triangles: clothData.triangles,
      pinnedVertices: clothData.pinnedVertices,
      material: preset.physics,
      selfContact: false,
    });

    // Floor plane safely below hanging garment
    nedoWorld.addCollider({ type: "plane", normal: [0, 1, 0], offset: -0.25 });

    nedoBinding = createThreeBinding({
      renderer,
      world: nedoWorld,
      body: nedoCloth,
      mesh: clothMesh,
    });

    externalForceBuf = new Float32Array(clothData.vertexCount * 3);

    nedoWorld.on("nanDetected", () => {
      resetCloth();
    });

    simBackend.value = "nedo-webgpu";
    emit("status-change", {
      backend: "nedo-webgpu",
      text: "NVIDIA NeDO (114K GNN) WebGPU 실시간 천 시뮬레이터가 활성화되었습니다.",
    });
  } catch (err) {
    console.warn("[RE:FIT] NeDO WebGPU init failed, falling back to CPU:", err);
    nedoWorld?.dispose?.();
    nedoWorld = null;
    nedoCloth = null;
    nedoBinding = null;
    simBackend.value = "cpu-fallback";
    emit("status-change", {
      backend: "cpu-fallback",
      text: "WebGPU 초기화에 실패해 CPU 스프링 폴백 모드로 전환되었습니다.",
    });
  }
}

onMounted(async () => {
  const el = containerRef.value;
  scene = new THREE.Scene();
  scene.background = new THREE.Color("#0f172a");

  camera = new THREE.PerspectiveCamera(40, el.clientWidth / el.clientHeight, 0.05, 50);
  camera.position.set(0, 0.85, 2.35);
  camera.lookAt(0, 0.68, 0);

  renderer = new THREE.WebGLRenderer({ antialias: true, powerPreference: "high-performance" });
  renderer.setSize(el.clientWidth, el.clientHeight);
  renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 1.5));
  renderer.toneMapping = THREE.AgXToneMapping;
  renderer.shadowMap.enabled = true;
  renderer.shadowMap.type = THREE.PCFSoftShadowMap;
  el.appendChild(renderer.domElement);

  // Lights
  ambientLight = new THREE.AmbientLight(0xe2e8f0, 0.75);
  scene.add(ambientLight);

  lightRig = new THREE.Group();
  keyLight = new THREE.DirectionalLight(0xffffff, 2.4);
  keyLight.position.set(2.2, 3.2, 2.6);
  keyLight.castShadow = true;
  keyLight.shadow.mapSize.set(512, 512);
  lightRig.add(keyLight);

  rimLight = new THREE.DirectionalLight(0x93c5fd, 0.9);
  rimLight.position.set(-2.4, 2.0, -2.2);
  lightRig.add(rimLight);
  scene.add(lightRig);

  // Studio floor disc
  const floorGeo = new THREE.CircleGeometry(2.6, 64);
  const floorMat = new THREE.MeshStandardMaterial({
    color: "#111827",
    roughness: 0.92,
    metalness: 0.08,
  });
  const floor = new THREE.Mesh(floorGeo, floorMat);
  floor.rotation.x = -Math.PI / 2;
  floor.position.y = -0.25;
  floor.receiveShadow = true;
  scene.add(floor);

  // Garment pivot (rotates independently of lighting!)
  garmentPivot = new THREE.Group();
  scene.add(garmentPivot);

  clothData = buildHangingGarmentCloth();
  stats.value = {
    fps: 60,
    vertices: clothData.vertexCount,
    triangles: clothData.triangleCount,
    creaseLevel: 0,
  };
  emit("stats-update", stats.value);

  // Subtle studio hanger bar at pinned top edge
  const hangerGeo = new THREE.CylinderGeometry(0.014, 0.014, 1.18, 16);
  const hangerMat = new THREE.MeshStandardMaterial({
    color: "#94a3b8",
    metalness: 0.85,
    roughness: 0.28,
  });
  const hanger = new THREE.Mesh(hangerGeo, hangerMat);
  hanger.rotation.z = Math.PI / 2;
  hanger.position.set(0, 1.37, 0);
  garmentPivot.add(hanger);

  // Cloth geometry & material
  const clothGeom = createGeometryFromCloth(
    clothData.positions,
    clothData.triangles,
    clothData.uvs
  );

  printTexture = buildGarmentTexture(props.color, props.printingText, props.fabricId);
  creaseController = new CreaseMapController(256);
  const preset = FABRIC_PRESET_MAP[props.fabricId] || FABRIC_PRESET_MAP.cotton;
  clothMaterial = new THREE.MeshPhysicalMaterial({
    map: printTexture,
    // Keep normalMap null so Three.js runs #elif defined(USE_BUMPMAP) for live crumples
    bumpMap: creaseController.texture,
    bumpScale: preset.bumpScale ?? 0.28,
    roughness: preset.roughness ?? props.roughness,
    metalness: 0.0,
    sheen: preset.sheen,
    sheenRoughness: preset.sheenRoughness,
    envMapIntensity: preset.envMapIntensity ?? 0.22,
    side: THREE.DoubleSide,
  });

  clothMesh = new THREE.Mesh(clothGeom, clothMaterial);
  clothMesh.castShadow = true;
  clothMesh.receiveShadow = true;
  garmentPivot.add(clothMesh);

  // Fallback solver buffers ready immediately for zero blank frames
  fallbackPrevPos = new Float32Array(clothData.positions);
  fallbackPlasticOffset = new Float32Array(clothData.positions.length);
  fallbackPinnedSet = new Uint8Array(clothData.vertexCount);
  for (let i = 0; i < clothData.pinnedVertices.length; i++) {
    fallbackPinnedSet[clothData.pinnedVertices[i]] = 1;
  }
  fallbackConstraints = buildFallbackConstraints(clothData.positions, clothData.triangles);

  applyLightingPreset();
  applyGarmentScale();

  renderer.domElement.addEventListener("pointerdown", onPointerDown);
  window.addEventListener("pointermove", onPointerMove);
  window.addEventListener("pointerup", onPointerUp);

  resizeObserver = new ResizeObserver(() => {
    if (!el || !renderer || !camera) return;
    const w = el.clientWidth || 640;
    const h = el.clientHeight || 480;
    camera.aspect = w / h;
    camera.updateProjectionMatrix();
    renderer.setSize(w, h);
  });
  resizeObserver.observe(el);

  // Initialize NeDO WebGPU asynchronously without blocking initial frame
  initSimulation();

  // Load real Poly Haven CC0 studio fabric texture & HDRI asynchronously
  ensurePolyHavenFabricLoaded(props.fabricId);
  const rgbeLoader = new RGBELoader();
  rgbeLoader.load(
    "/assets/hdri/brown_photostudio_02_1k.hdr",
    (hdrTex) => {
      hdrTex.mapping = THREE.EquirectangularReflectionMapping;
      scene.environment = hdrTex;
      scene.environmentIntensity = 0.42;
      if (scene.environmentRotation) {
        scene.environmentRotation.y = THREE.MathUtils.degToRad(props.lightAngle);
      }
    },
    undefined,
    (err) => {
      console.warn("[RE:FIT] Poly Haven HDRI fallback to direct lights:", err);
    }
  );

  const animate = (now) => {
    animId = requestAnimationFrame(animate);
    const dt = Math.min(0.033, Math.max(0.001, (now - lastFrameTime) / 1000));
    lastFrameTime = now;
    const elapsedSec = now * 0.001;

    if (windPulseEnergy > 0.001) {
      windPulseEnergy *= Math.pow(0.28, dt);
    } else {
      windPulseEnergy = 0;
    }

    garmentPivot.rotation.y = THREE.MathUtils.degToRad(props.garmentAngle);

    if (simBackend.value === "nedo-webgpu" && nedoWorld && nedoBinding) {
      applyNedoWind(elapsedSec, dt);
      nedoWorld.advance(dt);
      nedoBinding.update();
    } else {
      stepFallbackCloth(1 / 60, elapsedSec);
    }

    renderer.render(scene, camera);

    // Report smoothed FPS ~2x/sec
    fpsAccum += dt;
    fpsFrames += 1;
    if (now - fpsLastReport > 500) {
      const fps = Math.round(fpsFrames / Math.max(0.001, fpsAccum));
      stats.value = { ...stats.value, fps };
      emit("stats-update", stats.value);
      fpsAccum = 0;
      fpsFrames = 0;
      fpsLastReport = now;
    }
  };
  animId = requestAnimationFrame(animate);
});

watch(
  () => props.fabricId,
  () => {
    applyFabricVisuals();
    const preset = FABRIC_PRESET_MAP[props.fabricId] || FABRIC_PRESET_MAP.cotton;
    if (simBackend.value === "nedo-webgpu" && nedoCloth) {
      nedoCloth.setMaterial(preset.physics);
    }
  }
);

watch(
  () => props.roughness,
  () => {
    applyFabricScalars();
  }
);

watch(
  () => [props.color, props.printingText],
  () => {
    applyFabricTexture();
  }
);

watch(
  () => props.size,
  () => {
    applyGarmentScale();
  }
);

watch(
  () => [props.lightingPreset, props.lightAngle],
  () => {
    applyLightingPreset();
  }
);

onBeforeUnmount(() => {
  cancelAnimationFrame(animId);
  resizeObserver?.disconnect();
  renderer?.domElement?.removeEventListener("pointerdown", onPointerDown);
  window.removeEventListener("pointermove", onPointerMove);
  window.removeEventListener("pointerup", onPointerUp);
  activeGrabHandle?.release?.();
  nedoBinding?.dispose?.();
  nedoWorld?.dispose?.();
  printTexture?.dispose?.();
  creaseController?.dispose?.();
  clothMaterial?.dispose?.();
  clothMesh?.geometry?.dispose?.();
  renderer?.dispose?.();
});
</script>

<style scoped>
.canvas-wrapper {
  position: relative;
  width: 100%;
  height: 100%;
  min-height: 580px;
  border-radius: 18px;
  overflow: hidden;
  border: 1px solid #1e293b;
  background: #0f172a;
  user-select: none;
  touch-action: none;
}
.canvas-wrapper.mode-pull {
  cursor: grab;
}
.canvas-wrapper.mode-pull.dragging {
  cursor: grabbing;
}
.canvas-wrapper.mode-crumple,
.canvas-wrapper.mode-smooth {
  cursor: crosshair;
}
.canvas-wrapper.mode-orbit {
  cursor: ew-resize;
}

.hud-top,
.hud-bottom {
  position: absolute;
  left: 14px;
  right: 14px;
  display: flex;
  justify-content: space-between;
  align-items: center;
  pointer-events: none;
  z-index: 2;
}
.hud-top {
  top: 14px;
}
.hud-bottom {
  bottom: 14px;
  font-size: 0.78rem;
  color: #94a3b8;
  background: rgba(15, 23, 42, 0.72);
  backdrop-filter: blur(8px);
  padding: 6px 12px;
  border-radius: 999px;
  border: 1px solid rgba(148, 163, 184, 0.16);
}

.engine-badge {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  font-size: 0.78rem;
  font-weight: 700;
  padding: 6px 12px;
  border-radius: 999px;
  backdrop-filter: blur(8px);
  border: 1px solid rgba(148, 163, 184, 0.25);
  color: #f8fafc;
  background: rgba(15, 23, 42, 0.78);
}
.engine-badge .dot {
  width: 8px;
  height: 8px;
  border-radius: 50%;
  background: #94a3b8;
}
.engine-badge.is-nedo .dot {
  background: #22c55e;
  box-shadow: 0 0 10px #22c55e;
}
.engine-badge.is-fallback .dot {
  background: #f59e0b;
  box-shadow: 0 0 10px #f59e0b;
}

.hint-pill {
  font-size: 0.75rem;
  color: #cbd5e1;
  background: rgba(15, 23, 42, 0.68);
  backdrop-filter: blur(8px);
  padding: 5px 11px;
  border-radius: 999px;
  border: 1px solid rgba(148, 163, 184, 0.16);
}
</style>
