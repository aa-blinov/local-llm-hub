const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');

const { SPLASH_WIDTH, SPLASH_HEIGHT, splashOptions, splashPath } = require('./splash.cjs');

test('the splash is a small transparent frameless window centered on the display', () => {
  const options = splashOptions({ workArea: { x: 100, y: 40, width: 1600, height: 1000 } });
  assert.equal(options.width, SPLASH_WIDTH);
  assert.equal(options.height, SPLASH_HEIGHT);
  assert.equal(options.x, 100 + (1600 - SPLASH_WIDTH) / 2);
  assert.equal(options.y, 40 + (1000 - SPLASH_HEIGHT) / 2);
  assert.equal(options.frame, false);
  assert.equal(options.transparent, true);
  assert.equal(options.resizable, false);
  assert.equal(options.show, false);
});

test('the splash is local, theme-aware and respects reduced motion', () => {
  const html = fs.readFileSync(splashPath(), 'utf8');
  assert.match(html, /Local LLM Hub/);
  assert.match(html, /prefers-color-scheme: dark/);
  assert.match(html, /prefers-reduced-motion: reduce/);
  assert.doesNotMatch(html, /https?:\/\//);
  assert.doesNotMatch(html, /<script[^>]+src=/i);
  assert.doesNotMatch(html, /<link[^>]+href=["']https?:/i);
});

test('the main process shows the splash before startup and closes it with the panel', () => {
  const main = fs.readFileSync(path.join(__dirname, 'main.cjs'), 'utf8');
  assert.match(main, /createSplash\(\);\s*const port = await startBackend\(\)/);
  assert.match(main, /mainWindow\.show\(\);\s*closeSplash\(\);/);
  assert.match(main, /before-quit[\s\S]*closeSplash\(\)/);
});
