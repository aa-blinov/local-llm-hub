const test = require('node:test');
const assert = require('node:assert/strict');

const { isPanelCrash } = require('./panel-exit.cjs');

test('a panel that dies while the window runs is a crash', () => {
  const child = { pid: 1 };
  assert.equal(isPanelCrash(child, child, {}), true);
});

test('the exit of a replaced panel is not news', () => {
  const oldPanel = { pid: 1 };
  const newPanel = { pid: 2 };
  assert.equal(isPanelCrash(oldPanel, newPanel, {}), false);
});

test('a panel stopped on purpose does not report a failure', () => {
  const child = { pid: 1 };
  assert.equal(isPanelCrash(child, child, { stoppedOnPurpose: true }), false);
});

test('nothing is reported while the application quits', () => {
  const child = { pid: 1 };
  assert.equal(isPanelCrash(child, child, { quitting: true }), false);
});
