/**
 * Shared ECharts configuration: dark theme, color palettes, and reusable
 * option fragments matching the existing UI design language.
 */

// --- Color Palettes ---

export const SERIES_COLORS = [
  '#137fec', '#ef4444', '#22c55e', '#f59e0b', '#a855f7', '#ec4899',
];

export const VELOCITY_COLORS = [
  '#440154', '#482878', '#3e4989', '#31688e', '#26828e',
  '#1f9e89', '#35b779', '#6ece58', '#b5de2b', '#fde725',
];

export const CONE_COLORS = {
  blue: '#3b82f6',
  yellow: '#eab308',
  orange_small: '#f97316',
  orange_big: '#ea580c',
};

// --- Shared Option Fragments ---

export const tooltipStyle = {
  backgroundColor: '#111a22',
  borderColor: '#233648',
  borderWidth: 1,
  textStyle: { color: '#c8d8e8', fontSize: 11 },
};

export const axisStyle = {
  axisLine: { lineStyle: { color: '#324d67' } },
  axisTick: { lineStyle: { color: '#324d67' } },
  axisLabel: { color: '#92adc9', fontSize: 11 },
  splitLine: { lineStyle: { color: '#2a3b4d', type: 'dashed' } },
  nameTextStyle: { color: '#92adc9', fontSize: 11 },
};

export const gridStyle = {
  top: 40,
  right: 30,
  bottom: 50,
  left: 55,
  containLabel: false,
};

export const legendStyle = {
  textStyle: { color: '#92adc9', fontSize: 11 },
  bottom: 0,
};

export const axisPointerStyle = {
  lineStyle: { color: '#92adc9', width: 1, type: 'dashed' },
};

// --- Helpers ---

/**
 * Binary search for the value in `sortedPairs` closest to `targetT`.
 * @param {number[][]} sortedPairs  – [[t, v], …] sorted ascending by t
 * @param {number}     targetT
 * @returns {number|null}
 */
export function nearestValue(sortedPairs, targetT) {
  if (!sortedPairs.length) return null;
  let lo = 0;
  let hi = sortedPairs.length - 1;
  while (lo < hi) {
    const mid = (lo + hi) >> 1;
    if (sortedPairs[mid][0] < targetT) lo = mid + 1;
    else hi = mid;
  }
  if (lo > 0 && Math.abs(sortedPairs[lo - 1][0] - targetT) < Math.abs(sortedPairs[lo][0] - targetT)) {
    lo = lo - 1;
  }
  return sortedPairs[lo][1];
}

export function getColorForVelocity(v, min, max) {
  if (max === min) return VELOCITY_COLORS[5];
  const ratio = Math.max(0, Math.min(1, (v - min) / (max - min)));
  const idx = Math.min(
    Math.floor(ratio * VELOCITY_COLORS.length),
    VELOCITY_COLORS.length - 1,
  );
  return VELOCITY_COLORS[idx];
}
