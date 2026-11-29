// The panel's appearance: the Gruvbox palette from the kit, and one of three modes - system,
// dark, light. The kit's themes.css does the rest, including "system": it writes a light block and
// repeats the dark values inside prefers-color-scheme, so the page follows a change of the system
// setting while it is open and nothing here reads a media query.
//
// index.html applies the saved choice before the first paint; this module follows it and writes
// the new one. The window is told as well, because its frame, its dialogs and the traffic lights
// are drawn by macOS, not by the page.
import { writable } from 'svelte/store';
import { saveSettings } from '../api.js';

const MODES = ['system', 'dark', 'light'];

export const themeChoice = writable('system');

function paint(mode) {
  document.documentElement.dataset.theme = 'gruvbox';
  document.documentElement.dataset.mode = mode;
}

// `persist` is false while reading the choice the panel kept: the page must not write back what it
// has just read. The panel's own file is the durable copy - the window starts the panel on a new port
// each time, and localStorage belongs to the address, so a choice kept only there would be lost.
export function applyTheme(t, persist = true) {
  const mode = MODES.includes(t) ? t : 'system';
  themeChoice.set(mode);
  paint(mode);
  try { localStorage.setItem('theme', mode); } catch (e) {}
  try { window.desktop?.setTheme?.(mode); } catch (e) {}
  if (persist) saveSettings({ theme: mode }).catch(() => {});
}

export function cycleTheme() {
  let current = 'system';
  themeChoice.subscribe((v) => { current = v; })();
  applyTheme(current === 'system' ? 'dark' : current === 'dark' ? 'light' : 'system');
}

// The saved choice is painted before this module loads, by the script in index.html; this call
// keeps the store, the window and the storage in step with it. When this address has never been
// opened, the panel's own copy is used instead - a new port is a new address.
try {
  const remembered = localStorage.getItem('theme') || 'system';
  applyTheme(remembered, false);
} catch (e) {}
