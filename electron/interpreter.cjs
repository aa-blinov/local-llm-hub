// The window remembers which Python runs the panel.
//
// A build opened from Applications has no clone above it to walk up to, so the interpreter that
// answered once is written down beside the window's own state and used again. One line of plain
// text, so a person can read it and change it by hand; a path that has gone is ignored and the
// search starts over instead of failing.

const fs = require('node:fs');
const path = require('node:path');

const FILE = 'interpreter.txt';

function interpreterPath(userDataDir) {
  return path.join(userDataDir, FILE);
}

/** The interpreter written down, or null when there is none or it has gone. */
function readInterpreter(userDataDir) {
  try {
    const line = fs.readFileSync(interpreterPath(userDataDir), 'utf8').split('\n')[0].trim();
    if (!line) return null;
    return fs.existsSync(line) ? line : null;
  } catch {
    return null;
  }
}

/** Write it down. A failure here only costs the next launch a search, so nothing is reported. */
function writeInterpreter(userDataDir, pythonPath) {
  if (!pythonPath || !fs.existsSync(pythonPath)) return;
  try {
    fs.mkdirSync(userDataDir, { recursive: true });
    fs.writeFileSync(interpreterPath(userDataDir), `${pythonPath}\n`);
  } catch {
    // The search runs again next time.
  }
}

module.exports = { readInterpreter, writeInterpreter, interpreterPath };
