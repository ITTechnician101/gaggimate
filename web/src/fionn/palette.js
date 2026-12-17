// fionn-custom: chart colours from the active theme (fionn.css), so canvas charts follow the CSS palette.
import { Chart } from 'chart.js';

export function fionnColor(name, fallback) {
  if (typeof document === 'undefined') return fallback;
  const value = getComputedStyle(document.documentElement).getPropertyValue(name).trim();
  return value || fallback;
}

// '#rrggbb' at the given opacity; other colour syntaxes (oklch themes) pass through unchanged.
export function withAlpha(color, alpha) {
  const m = /^#([0-9a-f]{6})$/i.exec(color);
  if (!m) return color;
  const n = parseInt(m[1], 16);
  return `rgba(${n >> 16}, ${(n >> 8) & 255}, ${n & 255}, ${alpha})`;
}

// Global Chart.js look: Manrope, quiet axes and grid. Called when a chart config is built, so a theme
// switch is picked up by the next render.
export function applyChartDefaults() {
  const content = fionnColor('--color-base-content', '#666666');
  Chart.defaults.font.family = "'Manrope Variable', ui-sans-serif, system-ui, sans-serif";
  Chart.defaults.font.weight = 500;
  Chart.defaults.color = withAlpha(content, 0.6);
  Chart.defaults.borderColor = withAlpha(content, 0.07);
}
