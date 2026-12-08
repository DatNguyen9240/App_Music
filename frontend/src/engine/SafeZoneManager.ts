import { AspectRatio } from '../types/timeline';

export interface CanvasDimensions {
  width: number;
  height: number;
  safeRect: { x: number; y: number; w: number; h: number };
}

export function getCanvasDimensions(
  ratio: AspectRatio,
  marginPct: { top: number; bottom: number; left: number; right: number },
  scale = 0.5 // preview scale (0.5 => 540x960 for 9:16)
): CanvasDimensions {
  let baseW = 1080;
  let baseH = 1920;
  if (ratio === '16:9') {
    baseW = 1920;
    baseH = 1080;
  } else if (ratio === '1:1') {
    baseW = 1080;
    baseH = 1080;
  }

  const width = Math.round(baseW * scale);
  const height = Math.round(baseH * scale);

  const x = Math.round((marginPct.left / 100) * width);
  const y = Math.round((marginPct.top / 100) * height);
  const w = Math.round(width * (1 - (marginPct.left + marginPct.right) / 100));
  const h = Math.round(height * (1 - (marginPct.top + marginPct.bottom) / 100));

  return { width, height, safeRect: { x, y, w, h } };
}
