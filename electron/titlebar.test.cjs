const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');

const { TITLEBAR_HEIGHT, TRAFFIC_LIGHT_SIZE, titleBarOptions } = require('./titlebar.cjs');

test('the system title bar is hidden', () => {
  assert.equal(titleBarOptions().titleBarStyle, 'hidden');
});

test('the traffic lights sit inside the strip the page leaves empty', () => {
  const { trafficLightPosition } = titleBarOptions();
  assert.equal(trafficLightPosition.x, 16);
  assert.equal(trafficLightPosition.y, Math.round((TITLEBAR_HEIGHT - TRAFFIC_LIGHT_SIZE) / 2));
  assert.ok(trafficLightPosition.y + TRAFFIC_LIGHT_SIZE <= TITLEBAR_HEIGHT);
});

test('the preload reports the same strip height to the page', () => {
  const source = fs.readFileSync(path.join(__dirname, 'preload.cjs'), 'utf8');
  const found = source.match(/const TITLEBAR_HEIGHT = (\d+);/);
  assert.ok(found, 'preload.cjs does not declare TITLEBAR_HEIGHT');
  assert.equal(Number(found[1]), TITLEBAR_HEIGHT);
});
