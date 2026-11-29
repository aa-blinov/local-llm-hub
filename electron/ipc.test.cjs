// The page and the window have to agree on the names of the messages between them, and on the kind
// of each one: a synchronous question answered asynchronously is a page that waits forever.
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');

const preload = fs.readFileSync(path.join(__dirname, 'preload.cjs'), 'utf8');
const main = fs.readFileSync(path.join(__dirname, 'main.cjs'), 'utf8');

test('every message the page sends, the window listens for', () => {
  const sent = [...preload.matchAll(/ipcRenderer\.(sendSync|send|invoke)\('([^']+)'/g)]
    .map((match) => ({ kind: match[1], channel: match[2] }));
  assert.ok(sent.length >= 1, 'the preload sends nothing');

  for (const { kind, channel } of sent) {
    const listen = kind === 'invoke' ? 'ipcMain\\.handle' : 'ipcMain\\.on';
    assert.match(main, new RegExp(`${listen}\\('${channel}'`), `main.cjs does not answer ${channel}`);
  }
});

test('every message the window sends the page, the page listens for', () => {
  const sent = [...main.matchAll(/webContents\.send\('([^']+)'/g)].map((match) => match[1]);
  assert.ok(sent.length >= 1, 'the window sends nothing');

  for (const channel of sent) {
    assert.match(preload, new RegExp(`listen\\('${channel}'`), `preload.cjs does not listen on ${channel}`);
  }
});
