const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');

const {
  formatUptime,
  startingTrayState,
  trayState,
  trayTooltip,
  trayMenuTemplate,
} = require('./tray.cjs');

const CATALOG = {
  engines: { strata: { label: 'Strata (Metal, SSD expert streaming)' } },
};

function labels(template) {
  return template.filter((item) => item.label).map((item) => item.label);
}

test('the tray shows the running model, program, context, uptime and last answer', () => {
  const state = trayState({
    running: true,
    ready: true,
    model: 'qwen4-35b-a3b-strata-compact',
    model_label: 'Qwen 4 35B-A3B, Strata Compact v3 (256k)',
    engine: 'strata',
    opts: { ctx: 262144 },
    uptime_s: 125,
    last_answer: { completion_tokens: 42, tok_s: 8.5 },
  }, CATALOG, null);

  assert.equal(state.phase, 'running');
  assert.equal(state.word, 'Running');
  assert.equal(state.model, 'Qwen 4 35B-A3B, Strata Compact v3 (256k)');
  assert.equal(state.canStop, true);
  const template = trayMenuTemplate(state, { stop() {}, show() {}, status() {}, settings() {}, quit() {} });
  assert.deepEqual(labels(template), [
    'Running — Qwen 4 35B-A3B, Strata Compact v3 (256k)',
    'Program: Strata (Metal, SSD expert streaming)',
    'Conversation: 262,144 tokens',
    'Running for: 2 min',
    'Last answer: 42 tokens, 8.5 tok/s',
    'Stop Assistant',
    'Open Local LLM Hub',
    'Status…',
    'Settings…',
    'Quit Local LLM Hub',
  ]);
  assert.equal(trayTooltip(state), 'Local LLM Hub — Running: Qwen 4 35B-A3B, Strata Compact v3 (256k)');
});

test('loading and stopped states are distinct and only running offers Stop', () => {
  const loading = trayState({
    running: true, ready: false, model: 'm', model_label: 'Model', engine: 'strata', opts: { ctx: 32768 },
  }, CATALOG, null);
  assert.equal(loading.word, 'Loading…');
  assert.equal(loading.canStop, true);

  const stopped = trayState({ running: false }, CATALOG, null);
  assert.equal(stopped.word, 'Stopped');
  assert.equal(stopped.model, 'No model running');
  assert.equal(stopped.canStop, false);
  const stoppedMenu = trayMenuTemplate(stopped, { stop() {}, show() {}, quit() {} });
  assert.ok(!labels(stoppedMenu).includes('Stop Assistant'));
});

test('a missing panel says so instead of looking stopped', () => {
  const unavailable = trayState(null, null, 'The panel did not answer.');
  assert.equal(unavailable.phase, 'unavailable');
  assert.equal(unavailable.word, 'Panel unavailable');
  assert.equal(unavailable.canStop, false);
  assert.equal(trayTooltip(unavailable), 'Local LLM Hub — Panel unavailable');
  assert.deepEqual(labels(trayMenuTemplate(startingTrayState(), { show() {}, quit() {} })), [
    'Starting…',
    'Assistant: Starting the panel…',
    'Open Local LLM Hub',
    'Quit Local LLM Hub',
  ]);
});

test('menu actions are wired to their callbacks', () => {
  const calls = [];
  const state = trayState({ running: true, ready: true, model: 'm', model_label: 'Model', engine: 'strata' }, CATALOG, null);
  const template = trayMenuTemplate(state, {
    stop: () => calls.push('stop'),
    show: () => calls.push('show'),
    status: () => calls.push('status'),
    settings: () => calls.push('settings'),
    quit: () => calls.push('quit'),
  });
  for (const item of template) {
    if (item.click) item.click();
  }
  assert.deepEqual(calls, ['stop', 'show', 'status', 'settings', 'quit']);
});

test('durations read in seconds, minutes and hours', () => {
  assert.equal(formatUptime(9), '9 s');
  assert.equal(formatUptime(125), '2 min');
  assert.equal(formatUptime(3660), '1 h 1 min');
  assert.equal(formatUptime(null), '—');
});

test('the window hides on close and the menu bar item is created with bundled template icons', () => {
  const main = fs.readFileSync(path.join(__dirname, 'main.cjs'), 'utf8');
  assert.match(main, /mainWindow\.on\('close'[\s\S]*?if \(!quitting\)[\s\S]*?event\.preventDefault\(\);[\s\S]*?mainWindow\.hide\(\);/);
  assert.match(main, /createTray\(\);/);
  assert.match(main, /createFromPath\(path\.join\(__dirname, 'trayTemplate\.png'\)\)/);
  assert.ok(fs.existsSync(path.join(__dirname, 'trayTemplate.png')));
  assert.ok(fs.existsSync(path.join(__dirname, 'trayTemplate@2x.png')));
});
