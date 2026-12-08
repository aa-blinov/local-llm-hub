const test = require('node:test');
const assert = require('node:assert/strict');

const { isRunning } = require('./process-state.cjs');

test('a child with no exit code or signal is running', () => {
  assert.equal(isRunning({ exitCode: null, signalCode: null }), true);
});

test('a normal exit is not running', () => {
  assert.equal(isRunning({ exitCode: 1, signalCode: null }), false);
});

test('a signal exit is not running even though exitCode stays null', () => {
  assert.equal(isRunning({ exitCode: null, signalCode: 'SIGTERM' }), false);
});

test('no child is not running', () => {
  assert.equal(isRunning(null), false);
  assert.equal(isRunning(undefined), false);
});
