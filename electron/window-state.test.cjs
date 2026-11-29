const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');

const {
  MIN_HEIGHT, MIN_WIDTH, boundsOnScreen, readWindowState, writeWindowState,
} = require('./window-state.cjs');

function folder() {
  return fs.mkdtempSync(path.join(os.tmpdir(), 'llm-hub-window-'));
}

test('a window that was left comes back at the same place', () => {
  const dir = folder();
  writeWindowState(dir, { x: 120, y: 80, width: 1100, height: 700 });
  assert.deepEqual(readWindowState(dir), { x: 120, y: 80, width: 1100, height: 700 });
});

test('a window without a position is restored without one', () => {
  const dir = folder();
  writeWindowState(dir, { width: 1000, height: 640 });
  assert.deepEqual(readWindowState(dir), { width: 1000, height: 640 });
});

test('nothing to restore is not a failure', () => {
  const dir = folder();
  assert.equal(readWindowState(dir), null);
  fs.writeFileSync(path.join(dir, 'window-state.json'), '{ not json');
  assert.equal(readWindowState(dir), null);
});

test('a window smaller than the page can use is not restored', () => {
  const dir = folder();
  writeWindowState(dir, { width: MIN_WIDTH - 1, height: MIN_HEIGHT - 1 });
  assert.equal(readWindowState(dir), null);
});

test('a window off every screen is not restored', () => {
  const displays = [{ workArea: { x: 0, y: 0, width: 1440, height: 900 } }];
  assert.equal(boundsOnScreen({ x: 200, y: 100, width: 800, height: 600 }, displays), true);
  assert.equal(boundsOnScreen({ x: 3000, y: 100, width: 800, height: 600 }, displays), false);
  assert.equal(boundsOnScreen({ width: 800, height: 600 }, displays), false);
});
