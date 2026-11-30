// A confirmation dialog in place of window.confirm. The question text is the
// same one the old confirm() calls showed; the answer arrives as a promise.
import { writable } from 'svelte/store';

// { message, ok, cancel, resolve } while a question is on screen, null otherwise. The labels are the
// answer in the words of the question ("Start anyway", "Keep it"), because OK says nothing about
// what is about to happen.
export const confirmState = writable(null);

export function confirmBox(message, labels = {}) {
  return new Promise((resolve) => confirmState.set({
    message,
    ok: labels.ok || 'OK',
    cancel: labels.cancel || 'Cancel',
    resolve,
  }));
}

export function answerConfirm(yes) {
  confirmState.update((state) => {
    if (state) state.resolve(yes);
    return null;
  });
}
