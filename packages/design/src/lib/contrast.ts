export function hexToRgb(hex: string): [number, number, number] {
  const clean = hex.replace("#", "");
  const full =
    clean.length === 3
      ? clean
          .split("")
          .map((c) => c + c)
          .join("")
      : clean;
  const value = parseInt(full, 16);
  return [(value >> 16) & 255, (value >> 8) & 255, value & 255];
}

function channel(component: number): number {
  const s = component / 255;
  return s <= 0.03928 ? s / 12.92 : ((s + 0.055) / 1.055) ** 2.4;
}

export function relativeLuminance(hex: string): number {
  const [r, g, b] = hexToRgb(hex);
  return 0.2126 * channel(r) + 0.7152 * channel(g) + 0.0722 * channel(b);
}

export function contrastRatio(a: string, b: string): number {
  const la = relativeLuminance(a);
  const lb = relativeLuminance(b);
  const lighter = Math.max(la, lb);
  const darker = Math.min(la, lb);
  return (lighter + 0.05) / (darker + 0.05);
}

const LIGHT_INK = "#FFFFFF";
const DARK_INK = "#07251D";

export function bestContrastText(background: string): { color: string; ratio: number } {
  const withLight = contrastRatio(background, LIGHT_INK);
  const withDark = contrastRatio(background, DARK_INK);
  return withLight >= withDark
    ? { color: LIGHT_INK, ratio: withLight }
    : { color: DARK_INK, ratio: withDark };
}

export function pickReadableText(background: string): string {
  return bestContrastText(background).color;
}

export function meetsContrast(background: string, minimum = 4.5): boolean {
  return bestContrastText(background).ratio >= minimum;
}
