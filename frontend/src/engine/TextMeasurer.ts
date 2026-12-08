export interface PaddedBox {
  width: number;
  height: number;
  ascent: number;
  descent: number;
  padTop: number;
  padBottom: number;
}

/**
 * Measures Vietnamese text with extra top/bottom padding so stacked diacritics
 * (ắ, ệ, ộ, ự...) are never clipped by reveal masks.
 */
export function measureVietnameseText(
  ctx: CanvasRenderingContext2D,
  text: string,
  fontSizePx: number,
  padTopRatio = 0.25,
  padBottomRatio = 0.2
): PaddedBox {
  const metrics = ctx.measureText(text);
  const ascent = metrics.actualBoundingBoxAscent || fontSizePx * 0.82;
  const descent = metrics.actualBoundingBoxDescent || fontSizePx * 0.22;
  const padTop = fontSizePx * padTopRatio;
  const padBottom = fontSizePx * padBottomRatio;

  return {
    width: metrics.width,
    height: ascent + descent + padTop + padBottom,
    ascent,
    descent,
    padTop,
    padBottom,
  };
}
