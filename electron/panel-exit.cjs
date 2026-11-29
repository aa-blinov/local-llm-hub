'use strict';

/**
 * Whether the end of a panel process is news the window has to act on.
 *
 * Two endings look like a crash and are not one: a panel that has just been replaced exits a moment
 * after its replacement started, and a panel that was asked to stop exits because it was told to.
 * Acting on either would kill the panel that is working, or show a failure for something that did
 * not fail.
 */
function isPanelCrash(ended, current, { quitting = false, stoppedOnPurpose = false } = {}) {
  if (quitting) return false;
  if (ended !== current) return false; // a panel that is no longer the one this window runs
  if (stoppedOnPurpose) return false;
  return true;
}

module.exports = { isPanelCrash };
