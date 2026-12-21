import { createClothGrid } from "nedo-web-sim";

/**
 * Builds a clean, well-conditioned hanging garment cloth panel using nedo-web-sim's
 * createClothGrid so mesh validation and UV mapping work seamlessly out of the box.
 *
 * The top edge is pinned along a studio hanger bar (with slight shoulder curvature)
 * so the cloth naturally drapes, swings, folds, and responds to drag/wind interactions.
 */
export function buildHangingGarmentCloth({
  width = 1.05,
  height = 1.28,
  segmentsX = 16,
  segmentsY = 18,
  centerY = 0.72,
} = {}) {
  const grid = createClothGrid({
    width,
    height,
    segmentsX,
    segmentsY,
    center: [0, centerY, 0],
  });

  // Rotate from XZ horizontal grid to XY vertical hanging panel
  const positions = new Float32Array(grid.positions.length);
  const cols = segmentsX + 1;
  const rows = segmentsY + 1;

  for (let r = 0; r < rows; r++) {
    for (let c = 0; c < cols; c++) {
      const idx = r * cols + c;
      const u = c / segmentsX; // 0 (left) -> 1 (right)
      const v = r / segmentsY; // 0 (top) -> 1 (bottom)

      const xBase = (u - 0.5) * width;
      const yBase = centerY + (0.5 - v) * height;
      // Subtle initial drape wave so lighting catches natural cloth folds immediately
      const zWave =
        Math.sin(u * Math.PI * 3.0) * 0.018 * v +
        Math.sin(v * Math.PI * 2.0) * 0.012;

      positions[idx * 3] = xBase;
      positions[idx * 3 + 1] = yBase;
      positions[idx * 3 + 2] = zWave;
    }
  }

  // Pin top edge (collar/shoulder hanger) with subtle rounded shoulder drop
  const pinnedVertices = [];
  for (let c = 0; c < cols; c++) {
    const u = c / segmentsX;
    // Slight natural shoulder curve down at outer edges
    const shoulderOffset = Math.pow(Math.abs(u - 0.5) * 2, 2) * 0.045;
    positions[c * 3 + 1] -= shoulderOffset;
    // Keep collar + shoulders pinned at regular spacing so drape hangs naturally
    if (c === 0 || c === segmentsX || c % 2 === 0) {
      pinnedVertices.push(c);
    }
  }

  return {
    positions,
    restPositions: new Float32Array(positions),
    triangles: grid.triangles,
    uvs: grid.uvs,
    pinnedVertices,
    segmentsX,
    segmentsY,
    vertexCount: positions.length / 3,
    triangleCount: grid.triangles.length / 3,
  };
}
