<script>
  // Confirmation dialog in place of window.confirm. The question text is the
  // panel's own; the answers come back through the promise in confirm.js.
  //
  // The kit's own AlertDialog is not used here: it always draws a framed Cancel
  // and a filled confirm, which is the pair this dialog wants. What
  // this dialog does take from it is the alert role and the cursor starting on
  // Cancel, so a stray Return does not answer "OK" to a question about stopping
  // the assistant.
  import { Modal, Button } from '@monos/ui';
  import { confirmState, answerConfirm } from '../lib/confirm.js';

  let cancelButton;
</script>

<Modal
  open={$confirmState !== null}
  role="alertdialog"
  on:close={() => answerConfirm(false)}
  showClose={false}
  closeOnBackdrop={false}
  initialFocus={cancelButton?.buttonEl ?? null}
>
  {#if $confirmState}
    <p class="text-sm leading-relaxed">{$confirmState.message}</p>
  {/if}
  <svelte:fragment slot="footer">
    <Button variant="secondary" bind:this={cancelButton} on:click={() => answerConfirm(false)}>Cancel</Button>
    <Button variant="primary" on:click={() => answerConfirm(true)}>OK</Button>
  </svelte:fragment>
</Modal>
