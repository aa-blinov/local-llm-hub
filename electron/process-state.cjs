'use strict';

/** A child is running only while neither exitCode nor signalCode says it ended. */
function isRunning(child) {
  return !!child && child.exitCode === null && child.signalCode == null;
}

module.exports = { isRunning };
