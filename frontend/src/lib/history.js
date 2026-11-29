// A short memory of the figures the panel shows: five minutes of samples, so a card can draw the
// trend and not only the number it happens to read now. The panel polls every four seconds, and a
// sample is taken on each poll; the window is dropped when the engine stops, because a trend across
// a restart would join two different runs.
import { writable } from 'svelte/store';

export const WINDOW_SAMPLES = 75; // about five minutes at one sample per four seconds

// [{ t: milliseconds, rss, free, available, swap }] - a missing figure is null and leaves a gap.
export const samples = writable([]);

export function recordSample(s) {
  if (!s) return;
  const m = s.memory || {};
  const both = (x, y) => (x == null || y == null ? null : Math.round((x + y) * 100) / 100);
  samples.update((list) => {
    const next = list.concat([{
      t: Date.now(),
      rss: num(s.rss_gib),
      free: num(m.free_gib),
      available: both(m.free_gib, m.inactive_gib),
      swap: num(m.swap_used_gib),
    }]);
    return next.slice(-WINDOW_SAMPLES);
  });
}

export function clearSamples() {
  samples.set([]);
}

function num(v) {
  // A missing figure is a gap, not a zero: Number(null) is 0, which would draw a flat line on the
  // floor of the chart and read as "the program uses nothing".
  if (v == null || v === '') return null;
  const n = typeof v === 'number' ? v : Number(v);
  return Number.isFinite(n) ? n : null;
}

// ---- what a chart needs ------------------------------------------------------

/** One column of a sample, ready for a chart: a value or null for every sample. */
export function column(list, key) {
  return list.map((s) => (s[key] == null ? null : s[key]));
}

/** The labels of a chart: the clock time of each sample, so a tooltip says when it was read. */
export function clockLabels(list) {
  return list.map((s) => {
    const d = new Date(s.t);
    return [d.getHours(), d.getMinutes(), d.getSeconds()].map((n) => String(n).padStart(2, '0')).join(':');
  });
}

/** One series for the kit's LineChart. */
export function series(name, list, key) {
  return { name, values: column(list, key) };
}
