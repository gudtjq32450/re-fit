import * as THREE from "three";

const pbrCache = new Map();
const polyHavenCache = new Map();

export const POLYHAVEN_FABRICS = new Set(["cotton", "denim", "silk", "heavyCotton"]);

function loadImage(url) {
  return new Promise((resolve, reject) => {
    const img = new Image();
    img.crossOrigin = "anonymous";
    img.onload = () => resolve(img);
    img.onerror = reject;
    img.src = url;
  });
}

/**
 * Loads real Poly Haven CC0 fabric diffuse image (for CanvasTexture dye/print compositing)
 * and roughnessMap texture. Cached per fabricId; returns null for procedural-only fabrics.
 */
export async function loadPolyHavenFabricAssets(fabricId) {
  if (!POLYHAVEN_FABRICS.has(fabricId)) return null;
  if (polyHavenCache.has(fabricId)) return polyHavenCache.get(fabricId);

  const baseUrl = `/assets/textures/${fabricId}`;
  const [diffuseImg, roughnessTex] = await Promise.all([
    loadImage(`${baseUrl}/map.jpg`),
    new Promise((resolve, reject) => {
      const loader = new THREE.TextureLoader();
      loader.load(
        `${baseUrl}/roughnessMap.jpg`,
        (tex) => {
          tex.wrapS = THREE.RepeatWrapping;
          tex.wrapT = THREE.RepeatWrapping;
          tex.repeat.set(3, 3.5);
          tex.needsUpdate = true;
          resolve(tex);
        },
        undefined,
        reject
      );
    }),
  ]);

  const bundle = { diffuseImg, roughnessMap: roughnessTex };
  polyHavenCache.set(fabricId, bundle);
  return bundle;
}

export function getCachedPolyHavenFabric(fabricId) {
  return polyHavenCache.get(fabricId) || null;
}

function hash2d(x, y) {
  const n = Math.sin(x * 127.1 + y * 311.7) * 43758.5453123;
  return n - Math.floor(n);
}

/**
 * Generates lightweight cached procedural PBR normalMap + roughnessMap
 * tailored to each fabric weave so lighting catches real surface micro-texture.
 */
export function getFabricPBRMaps(weaveType = "plain") {
  if (pbrCache.has(weaveType)) {
    return pbrCache.get(weaveType);
  }

  const size = 128;
  const height = new Float32Array(size * size);

  for (let y = 0; y < size; y++) {
    for (let x = 0; x < size; x++) {
      let h = 0.5;
      const noise = hash2d(x, y) * 0.08;

      if (weaveType === "silk") {
        // Fine glossy diagonal satin weave
        h = 0.5 + 0.08 * Math.sin((x + y * 2) * 0.65) + noise * 0.35;
      } else if (weaveType === "linen") {
        // Irregular tactile slub fibers
        const warp = Math.sin(x * 0.55) * 0.22;
        const weft = Math.sin(y * 0.52) * 0.22;
        const slubX = hash2d(0, Math.floor(y / 2)) > 0.8 ? 0.18 : 0;
        const slubY = hash2d(Math.floor(x / 2), 0) > 0.82 ? 0.18 : 0;
        h = 0.45 + warp * 0.5 + weft * 0.5 + slubX + slubY + noise * 1.1;
      } else if (weaveType === "twill") {
        // Classic 45-degree denim diagonal twill ridges
        const diag = Math.sin((x + y) * 0.62);
        const cross = Math.sin((x - y) * 0.16) * 0.15;
        h = 0.5 + diag * 0.34 + cross + noise * 0.7;
      } else if (weaveType === "heavy") {
        // Thick knit / loopback fleece texture
        const loop = Math.sin(x * 0.72) * Math.cos(y * 0.68);
        const rib = Math.sin(x * 0.36) * 0.16;
        h = 0.5 + loop * 0.28 + rib + noise * 0.9;
      } else if (weaveType === "canvas") {
        // Coarse duck-canvas basket weave
        const bx = Math.floor(x / 4) % 2;
        const by = Math.floor(y / 4) % 2;
        const over = bx ^ by;
        const strand = over ? Math.sin((y % 4) * 0.785) : Math.sin((x % 4) * 0.785);
        h = 0.3 + strand * 0.5 + noise * 0.85;
      } else {
        // Cotton plain weave
        const warp = Math.sin(x * 0.85) * 0.2;
        const weft = Math.sin(y * 0.85) * 0.2;
        h = 0.5 + warp + weft + noise * 0.75;
      }

      height[y * size + x] = Math.max(0, Math.min(1, h));
    }
  }

  // Build normal map canvas via Sobel-like wrapped finite differences
  const normalCanvas = document.createElement("canvas");
  normalCanvas.width = size;
  normalCanvas.height = size;
  const nCtx = normalCanvas.getContext("2d");
  const nImg = nCtx.createImageData(size, size);

  const roughCanvas = document.createElement("canvas");
  roughCanvas.width = size;
  roughCanvas.height = size;
  const rCtx = roughCanvas.getContext("2d");
  const rImg = rCtx.createImageData(size, size);

  const strength =
    weaveType === "silk"
      ? 1.4
      : weaveType === "twill"
      ? 3.2
      : weaveType === "canvas"
      ? 3.8
      : weaveType === "linen"
      ? 3.4
      : 2.5;

  const sample = (x, y) => height[((y + size) % size) * size + ((x + size) % size)];

  for (let y = 0; y < size; y++) {
    for (let x = 0; x < size; x++) {
      const dx = (sample(x + 1, y) - sample(x - 1, y)) * strength;
      const dy = (sample(x, y + 1) - sample(x, y - 1)) * strength;
      const len = Math.hypot(dx, dy, 1.0) || 1.0;

      const idx = (y * size + x) * 4;
      nImg.data[idx] = Math.round(((-dx / len) * 0.5 + 0.5) * 255);
      nImg.data[idx + 1] = Math.round(((-dy / len) * 0.5 + 0.5) * 255);
      nImg.data[idx + 2] = Math.round(((1.0 / len) * 0.5 + 0.5) * 255);
      nImg.data[idx + 3] = 255;

      // Roughness variation: valleys slightly rougher than thread crests
      const hv = height[y * size + x];
      const roughVal = Math.round(Math.max(0, Math.min(1, 0.72 + (0.5 - hv) * 0.45)) * 255);
      rImg.data[idx] = roughVal;
      rImg.data[idx + 1] = roughVal;
      rImg.data[idx + 2] = roughVal;
      rImg.data[idx + 3] = 255;
    }
  }

  nCtx.putImageData(nImg, 0, 0);
  rCtx.putImageData(rImg, 0, 0);

  const normalMap = new THREE.CanvasTexture(normalCanvas);
  normalMap.wrapS = THREE.RepeatWrapping;
  normalMap.wrapT = THREE.RepeatWrapping;
  normalMap.repeat.set(10, 12);
  normalMap.needsUpdate = true;

  const roughnessMap = new THREE.CanvasTexture(roughCanvas);
  roughnessMap.wrapS = THREE.RepeatWrapping;
  roughnessMap.wrapT = THREE.RepeatWrapping;
  roughnessMap.repeat.set(10, 12);
  roughnessMap.needsUpdate = true;

  const bundle = { normalMap, roughnessMap };
  pbrCache.set(weaveType, bundle);
  return bundle;
}

/**
 * Dynamic bumpMap controller representing localized residual cloth creases
 * ("creaseMemory") so crisp folds remain visible even on low-poly cloth meshes.
 */
export class CreaseMapController {
  constructor(size = 256) {
    this.size = size;
    this.canvas = document.createElement("canvas");
    this.canvas.width = size;
    this.canvas.height = size;
    this.ctx = this.canvas.getContext("2d", { willReadFrequently: true });
    this.texture = new THREE.CanvasTexture(this.canvas);
    this.texture.wrapS = THREE.ClampToEdgeWrapping;
    this.texture.wrapT = THREE.ClampToEdgeWrapping;
    this.creaseLevel = 0;
    this.reset();
  }

  reset() {
    this.ctx.fillStyle = "#808080";
    this.ctx.fillRect(0, 0, this.size, this.size);
    this.creaseLevel = 0;
    this.texture.needsUpdate = true;
  }

  /**
   * Stamps sharp multi-directional fold ridges at UV (u, v).
   * Note: Three.js canvas Y is inverted relative to UV v (0 bottom -> 1 top).
   */
  stampCrumple(u, v, retention = 0.65, radiusPx = 36) {
    const cx = u * this.size;
    const cy = (1 - v) * this.size;
    const alpha = Math.min(0.88, 0.38 + retention * 0.45);
    const lines = 5 + Math.round(retention * 5);

    this.ctx.save();
    for (let i = 0; i < lines; i++) {
      const angle = Math.random() * Math.PI * 2;
      const len = radiusPx * (0.65 + Math.random() * 0.95);
      const x1 = cx - Math.cos(angle) * len * 0.5;
      const y1 = cy - Math.sin(angle) * len * 0.5;
      const x2 = cx + Math.cos(angle) * len * 0.5;
      const y2 = cy + Math.sin(angle) * len * 0.5;
      const mx = (x1 + x2) * 0.5 + (Math.random() - 0.5) * 16;
      const my = (y1 + y2) * 0.5 + (Math.random() - 0.5) * 16;

      // Dark valley line
      this.ctx.strokeStyle = `rgba(8, 8, 8, ${alpha})`;
      this.ctx.lineWidth = 2.2 + Math.random() * 2.8;
      this.ctx.lineCap = "round";
      this.ctx.beginPath();
      this.ctx.moveTo(x1, y1);
      this.ctx.quadraticCurveTo(mx, my, x2, y2);
      this.ctx.stroke();

      // Adjacent bright ridge highlight
      const ox = -Math.sin(angle) * 3.2;
      const oy = Math.cos(angle) * 3.2;
      this.ctx.strokeStyle = `rgba(250, 250, 250, ${alpha * 0.95})`;
      this.ctx.lineWidth = 1.8 + Math.random() * 2.2;
      this.ctx.beginPath();
      this.ctx.moveTo(x1 + ox, y1 + oy);
      this.ctx.quadraticCurveTo(mx + ox, my + oy, x2 + ox, y2 + oy);
      this.ctx.stroke();
    }
    this.ctx.restore();

    this.creaseLevel = Math.min(100, this.creaseLevel + 2.6 * (0.5 + retention));
    this.texture.needsUpdate = true;
  }

  /**
   * Irons out creases back toward flat neutral mid-gray (#808080).
   */
  stampSmooth(u, v, radiusPx = 44) {
    const cx = u * this.size;
    const cy = (1 - v) * this.size;

    const grad = this.ctx.createRadialGradient(cx, cy, 4, cx, cy, radiusPx);
    grad.addColorStop(0, "rgba(128, 128, 128, 0.78)");
    grad.addColorStop(0.65, "rgba(128, 128, 128, 0.42)");
    grad.addColorStop(1, "rgba(128, 128, 128, 0)");

    this.ctx.fillStyle = grad;
    this.ctx.beginPath();
    this.ctx.arc(cx, cy, radiusPx, 0, Math.PI * 2);
    this.ctx.fill();

    this.creaseLevel = Math.max(0, this.creaseLevel - 3.2);
    this.texture.needsUpdate = true;
  }

  /**
   * Applies natural full-garment crumple creases (one-click comparison demo).
   */
  crumpleAll(retention = 0.65) {
    const stamps = 14 + Math.round(retention * 16);
    for (let i = 0; i < stamps; i++) {
      const u = 0.08 + Math.random() * 0.84;
      const v = 0.06 + Math.random() * 0.86;
      this.stampCrumple(u, v, retention, 32 + Math.random() * 24);
    }
    this.creaseLevel = Math.min(100, Math.round(35 + retention * 62));
    this.texture.needsUpdate = true;
  }

  getLevel() {
    return Math.round(this.creaseLevel);
  }

  dispose() {
    this.texture.dispose();
  }
}
