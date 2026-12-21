import { ClothPresets } from "nedo-web-sim";

/**
 * RE:FIT fabric presets combining NeDO-Web-Sim SI material parameters
 * with Three.js MeshPhysicalMaterial visual properties and Korean UI metadata.
 *
 * Units follow nedo-web-sim contract:
 * - density: kg/m^2
 * - triKe, triKa: N/m
 * - edgeKe: N*m
 * - dampingRate: 1/s
 * - strainDamping: s
 */
export const FABRIC_PRESETS = [
  {
    id: "silk",
    name: "실크",
    enName: "Silk",
    gsmWeight: 120,
    weaveType: "silk",
    creaseRetention: 0.28,
    bumpScale: 0.032,
    note: "가볍고 매끈한 드레이프, 주름이 옅고 빠르게 흐름",
    roughness: 0.34,
    metalness: 0.04,
    sheen: 0.78,
    sheenRoughness: 0.32,
    physics: {
      ...ClothPresets.silk,
      strainDamping: 0.0012,
    },
    unitPriceDelta: 22000,
  },
  {
    id: "linen",
    name: "린넨",
    enName: "Linen",
    gsmWeight: 165,
    weaveType: "linen",
    creaseRetention: 0.92,
    bumpScale: 0.075,
    note: "통기성 우수, 한 번 구겨지면 날카로운 주름이 오래 남음",
    roughness: 0.88,
    metalness: 0.02,
    sheen: 0.35,
    sheenRoughness: 0.75,
    physics: {
      density: 0.165,
      triKe: 14.0,
      triKa: 28.0,
      edgeKe: 0.0005,
      friction: 0.62,
      clothFriction: 0.62,
      dampingRate: 0.28,
      strainDamping: 0.0018,
    },
    unitPriceDelta: 9000,
  },
  {
    id: "cotton",
    name: "코튼",
    enName: "Cotton",
    gsmWeight: 200,
    weaveType: "plain",
    creaseRetention: 0.62,
    bumpScale: 0.055,
    note: "가장 균형 잡힌 기본 티셔츠/셔츠 원단",
    roughness: 0.82,
    metalness: 0.02,
    sheen: 0.4,
    sheenRoughness: 0.7,
    physics: {
      ...ClothPresets.cotton,
      strainDamping: 0.0015,
    },
    unitPriceDelta: 0,
  },
  {
    id: "heavyCotton",
    name: "헤비 코튼",
    enName: "Heavy Cotton",
    gsmWeight: 480,
    weaveType: "heavy",
    creaseRetention: 0.42,
    bumpScale: 0.048,
    note: "탄탄한 각과 볼륨이 유지되는 후드 원단 (복원력 우수)",
    roughness: 0.85,
    metalness: 0.02,
    sheen: 0.48,
    sheenRoughness: 0.78,
    physics: {
      density: 0.32,
      triKe: 19.0,
      triKa: 38.0,
      edgeKe: 0.001,
      friction: 0.68,
      clothFriction: 0.72,
      dampingRate: 0.32,
      strainDamping: 0.0022,
    },
    unitPriceDelta: 14000,
  },
  {
    id: "denim",
    name: "데님",
    enName: "Denim",
    gsmWeight: 400,
    weaveType: "twill",
    creaseRetention: 0.58,
    bumpScale: 0.068,
    note: "45° 트윌 능직과 높은 굽힘 강성, 묵직한 접힘",
    roughness: 0.9,
    metalness: 0.03,
    sheen: 0.25,
    sheenRoughness: 0.85,
    physics: {
      ...ClothPresets.denim,
      strainDamping: 0.0028,
    },
    unitPriceDelta: 16000,
  },
  {
    id: "canvas",
    name: "캔버스",
    enName: "Canvas",
    gsmWeight: 500,
    weaveType: "canvas",
    creaseRetention: 0.72,
    bumpScale: 0.072,
    note: "두껍고 뻣뻣한 워크웨어/아우터 느낌, 굵은 꺾임 유지",
    roughness: 0.94,
    metalness: 0.02,
    sheen: 0.2,
    sheenRoughness: 0.9,
    physics: {
      ...ClothPresets.canvas,
      strainDamping: 0.0032,
    },
    unitPriceDelta: 18000,
  },
];

export const FABRIC_PRESET_MAP = Object.fromEntries(
  FABRIC_PRESETS.map((preset) => [preset.id, preset])
);

export const LIGHTING_PRESETS = [
  {
    id: "studio",
    name: "스튜디오",
    background: "#0f172a",
    ambientColor: "#e2e8f0",
    ambientIntensity: 0.75,
    keyColor: "#ffffff",
    keyIntensity: 2.4,
    rimColor: "#93c5fd",
    rimIntensity: 0.9,
    exposure: 1.0,
  },
  {
    id: "daylight",
    name: "주광(낮)",
    background: "#1e293b",
    ambientColor: "#f8fafc",
    ambientIntensity: 1.05,
    keyColor: "#fff7ed",
    keyIntensity: 2.9,
    rimColor: "#bae6fd",
    rimIntensity: 0.8,
    exposure: 1.08,
  },
  {
    id: "fluorescent",
    name: "형광등",
    background: "#172033",
    ambientColor: "#dbeafe",
    ambientIntensity: 0.95,
    keyColor: "#ecfeff",
    keyIntensity: 2.2,
    rimColor: "#e0e7ff",
    rimIntensity: 0.75,
    exposure: 1.0,
  },
  {
    id: "night",
    name: "밤거리",
    background: "#05070d",
    ambientColor: "#334155",
    ambientIntensity: 0.4,
    keyColor: "#38bdf8",
    keyIntensity: 2.1,
    rimColor: "#f472b6",
    rimIntensity: 1.5,
    exposure: 0.95,
  },
  {
    id: "streetlight",
    name: "가로등",
    background: "#0b0d14",
    ambientColor: "#475569",
    ambientIntensity: 0.35,
    keyColor: "#fbbf24",
    keyIntensity: 2.8,
    rimColor: "#60a5fa",
    rimIntensity: 0.7,
    exposure: 0.95,
  },
];

export const LIGHTING_PRESET_MAP = Object.fromEntries(
  LIGHTING_PRESETS.map((preset) => [preset.id, preset])
);

export const SIZE_SCALE = {
  XS: [0.86, 0.9, 0.88],
  S: [0.92, 0.94, 0.93],
  M: [0.97, 0.98, 0.97],
  L: [1.0, 1.0, 1.0],
  XL: [1.07, 1.04, 1.06],
  "2XL": [1.14, 1.08, 1.12],
  "3XL": [1.22, 1.12, 1.18],
};
