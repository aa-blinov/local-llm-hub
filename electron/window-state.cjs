// The window keeps its place.
//
// A desktop window opens where it was left: the same size, on the same screen. The file lives in
// the window's own folder, beside the Chromium profile, not among the panel's settings: those
// belong to the panel and this belongs to the window.
//
// A state that no longer fits any screen is dropped: a monitor that is gone must not leave the
// window where nothing can reach it. A broken file is not fatal either; the window opens at the
// usual size.

const fs = require('node:fs');
const path = require('node:path');

const FILE = 'window-state.json';
// Below this the page itself switches to its narrow layout, so the window has no reason to be smaller.
const MIN_WIDTH = 900;
const MIN_HEIGHT = 600;
const DEFAULT_WIDTH = 1200;
const DEFAULT_HEIGHT = 820;

function windowStatePath(userDataDir) {
  return path.join(userDataDir, FILE);
}

/** The saved window, or null when there is nothing worth restoring. */
function readWindowState(userDataDir) {
  try {
    const state = JSON.parse(fs.readFileSync(windowStatePath(userDataDir), 'utf8'));
    if (!Number.isFinite(state.width) || !Number.isFinite(state.height)) return null;
    if (state.width < MIN_WIDTH || state.height < MIN_HEIGHT) return null;
    const restored = { width: Math.round(state.width), height: Math.round(state.height) };
    if (Number.isFinite(state.x) && Number.isFinite(state.y)) {
      restored.x = Math.round(state.x);
      restored.y = Math.round(state.y);
    }
    return restored;
  } catch {
    return null;
  }
}

/** Remember the window. A failure here is not worth breaking the window over. */
function writeWindowState(userDataDir, bounds) {
  if (!bounds || !Number.isFinite(bounds.width) || !Number.isFinite(bounds.height)) return;
  const state = { width: Math.round(bounds.width), height: Math.round(bounds.height) };
  if (Number.isFinite(bounds.x) && Number.isFinite(bounds.y)) {
    state.x = Math.round(bounds.x);
    state.y = Math.round(bounds.y);
  }
  try {
    fs.mkdirSync(userDataDir, { recursive: true });
    fs.writeFileSync(windowStatePath(userDataDir), `${JSON.stringify(state)}\n`);
  } catch {
    // The window opens at its default place next time; nothing to report.
  }
}

/**
 * True when the window would be visible on one of the screens. Sizes are checked by the caller:
 * this answers only the question a restored position can get wrong.
 */
function boundsOnScreen(bounds, displays) {
  if (!Number.isFinite(bounds.x) || !Number.isFinite(bounds.y)) return false;
  return (displays || []).some((display) => {
    const area = display.workArea || display;
    return bounds.x < area.x + area.width
      && bounds.x + bounds.width > area.x
      && bounds.y < area.y + area.height
      && bounds.y + bounds.height > area.y;
  });
}

module.exports = {
  FILE, MIN_WIDTH, MIN_HEIGHT, DEFAULT_WIDTH, DEFAULT_HEIGHT,
  windowStatePath, readWindowState, writeWindowState, boundsOnScreen,
};
