<script>
  // Confirmation dialog in place of window.confirm. The question text is the
  // panel's own; the answers come back through the promise in confirm.js.
  //
  // The kit's AlertDialog is not used here: it always draws a framed Cancel
  // and a filled confirm, which is the pair this dialog wants. What this dialog
  // takes from it is the alert role, a heading the screen reader can announce,
  // and the cursor starting on Cancel, so a stray Return does not answer "OK"
  // to a question about stopping the assistant.
  import { tick } from 'svelte';
  import { Modal, Button } from '@monos/ui';
  import { confirmState, answerConfirm } from '../lib/confirm.js';

  let cancelButton;
  let okButton;
  let opener = null;

  // The dialog has two controls, so keeping Tab inside it is a matter of turning the pair round:
  // without this the next Tab lands on the page behind the scrim, which is not part of the answer.
  function trapTab(event) {
    if (event.key !== 'Tab' || !$confirmState) return;
    const first = cancelButton?.buttonEl;
    const last = okButton?.buttonEl;
    if (!first || !last) return;
    if (event.shiftKey && document.activeElement === first) {
      event.preventDefault();
      last.focus();
    } else if (!event.shiftKey && document.activeElement === last) {
      event.preventDefault();
      first.focus();
    }
  }

  // The Cancel button exists only while the dialog is in the page, so the focus is set after that
  // render rather than handed to the modal before it has anything to focus.
  let open = false;
  $: if ($confirmState) {
    if (!open) opener = document.activeElement;
    open = $confirmState !== null;
    (async () => {
      await tick();
      (cancelButton?.buttonEl ?? null)?.focus();
    })();
  } else if (open) {
    open = false;
    // The dialog is gone; the keyboard goes back to the button that asked the question, not to the
    // top of the page.
    (async () => {
      await tick();
      if (opener && typeof opener.focus === 'function') opener.focus();
      opener = null;
    })();
  }
</script>

<svelte:window on:keydown={trapTab} />

<Modal
  open={$confirmState !== null}
  role="alertdialog"
  title="Please confirm"
  description={$confirmState ? $confirmState.message : ''}
  descriptionClass="mt-1.5 text-sm leading-relaxed"
  on:close={() => answerConfirm(false)}
  showClose={false}
  closeOnBackdrop={false}
  initialFocus={cancelButton?.buttonEl ?? null}
>
  <svelte:fragment slot="footer">
    <Button variant="secondary" bind:this={cancelButton} on:click={() => answerConfirm(false)}>{$confirmState ? $confirmState.cancel : 'Cancel'}</Button>
    <Button variant="primary" bind:this={okButton} on:click={() => answerConfirm(true)}>{$confirmState ? $confirmState.ok : 'OK'}</Button>
  </svelte:fragment>
</Modal>
