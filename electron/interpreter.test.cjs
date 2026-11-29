// What the window owes a build opened from Applications: an interpreter it can find again.
//
// Nothing sits above /Applications to walk up to, so the search has to survive a restart. These
// tests are about the file, not about Electron: read what was written, forget a path that has
// gone, and never throw over a file that cannot be read.

const assert = require('node:assert/strict');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const { test } = require('node:test');

const { interpreterPath, readInterpreter, writeInterpreter } = require('./interpreter.cjs');

function folder() {
  return fs.mkdtempSync(path.join(os.tmpdir(), 'llm-hub-interpreter-'));
}

function interpreter(dir) {
  const python = path.join(dir, '.venv', 'bin', 'python');
  fs.mkdirSync(path.dirname(python), { recursive: true });
  fs.writeFileSync(python, '');
  return python;
}

test('an interpreter that answered once is read again', () => {
  const dir = folder();
  const python = interpreter(dir);
  writeInterpreter(dir, python);
  assert.equal(readInterpreter(dir), python);
  assert.equal(fs.readFileSync(interpreterPath(dir), 'utf8'), `${python}\n`);
});

test('a path that has gone is not returned', () => {
  const dir = folder();
  const python = interpreter(dir);
  writeInterpreter(dir, python);
  fs.rmSync(python);
  assert.equal(readInterpreter(dir), null);
});

test('nothing written down is not a failure', () => {
  assert.equal(readInterpreter(folder()), null);
});

test('a file that is not an interpreter is not written', () => {
  const dir = folder();
  writeInterpreter(dir, path.join(dir, 'nowhere', 'python'));
  assert.equal(fs.existsSync(interpreterPath(dir)), false);
  writeInterpreter(dir, '');
  assert.equal(fs.existsSync(interpreterPath(dir)), false);
});

test('a broken file is ignored instead of thrown', () => {
  const dir = folder();
  fs.writeFileSync(interpreterPath(dir), '\u0000\u0000');
  assert.equal(readInterpreter(dir), null);
});
