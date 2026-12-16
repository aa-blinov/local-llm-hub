<script>
  // Simple view: four steps in two columns on a wide screen - setup and run on the left,
  // asking on the right. States follow the panel: checking, installed, installing, downloading
  // with progress, ready, loading, stopped.
  import { Badge, Button, Card, Grid, Progress, Select, Notice, Prose, Stack, TextArea } from '@monos/ui';
  import {
    status, comps, verdictSimple, runTransient, simpleModelMsg, simpleEngineMsg, catalog,
    simpleChatStat, chatBusy, lastAnswer, cancelVisible,
    recommendText, recommendButton, simpleModes, simp,
    simpleModelOptions, purposeOptions, compatibleSimplePresets, contextChoices,
    setSimpleModel, setSimplePreset, setSimpleMode, setSimplePurpose,
    refreshRecommend, useRecommendedModel, startModelDownload, cancelModelDownload,
    installEngineForSimple, startSimple, stopEngineAction, sendChatAction, copyAnswer,
  } from '../lib/state.js';
  import { renderAnswer } from '../lib/markup.js';
  import { nowTick } from '../lib/nowTick.js';
  import { friendly } from '../api.js';
  import { linkHint } from '../lib/linkHint.js';

  // The recommended model is fetched when the catalog first arrives and
  // whenever the purpose changes.
  $: if ($catalog && $catalog.presets) void refreshRecommend($simp.purpose);

  let prompt = '';
  let answerHtml = '';
  let sending = false;

  // ---- the reactive replica of renderSimple() ----
  $: model = $simp.model;
  $: info = $catalog && $catalog.models ? $catalog.models[model] : null;
  $: engineKey = info ? info.engine : 'mlx';
  $: engineItem = $comps.find((c) => c.id === `engine:${engineKey}`) || {};
  $: modelItem = $comps.find((c) => c.id === `model:${model}`) || {};
  $: engineOk = !!engineItem.installed;
  $: modelOk = !!(info && info.exists);
  $: engineJob = !!(engineItem.job && engineItem.job.state === 'running');
  $: dl = modelItem.download || null;
  $: running = !!($status && $status.running);
  $: isThis = running && $status.model === model;
  $: loaded = $comps.length > 0; // do not claim nothing is installed before the first answer
  $: ready1 = engineOk && modelOk;
  $: sm = (info && info.simple) || {};

  // step 1
  $: engineText = !loaded ? 'Checking…' : engineOk ? 'Installed'
    : (engineJob ? 'Installing, please wait a few minutes…'
    : ($simpleEngineMsg || 'Not installed. Click “Install”.'));
  $: engineBtnDisabled = !loaded || engineOk || engineJob;
  $: engineBtnHidden = loaded && engineOk;
  $: engineBtnPrimary = loaded && !engineOk && !engineJob;

  // step 2
  $: modelInfoText = info ? `${sm.size || ''}. ${sm.about || ''}` : '';
  // The polling channel only shows through when the steady state has nothing
  // to say, as in the old renderSimple() ordering.
  $: modelCase = modelOk ? 'good' : dl ? 'dl' : (info && !info.can_download) ? 'manual' : '';
  $: modelText = modelCase === 'good' ? 'Model downloaded'
    : modelCase === 'dl' ? 'Downloading…' + (dl.percent == null ? '' : ' ' + dl.percent + '%')
    : modelCase === 'manual' ? 'This model must be placed on disk by hand.'
    : $simpleModelMsg;
  $: modelBtnDisabled = !loaded || modelOk || !!dl || !(info && info.can_download);
  $: modelBtnPrimary = loaded && engineOk && !modelOk && !dl;

  // step 3
  // The choices the selected model can really start with: a fixed-context model (Strata) has no
  // generic Chat/Coding preset to pick, so the select is hidden instead of showing a mode that
  // does not change what runs.
  $: compatiblePresets = compatibleSimplePresets($catalog, model);
  $: simplePresetOptions = compatiblePresets.map(([value, label]) => ({ value, label }));
  $: presetKey = simplePresetOptions.some((o) => o.value === $simp.preset) ? $simp.preset : '';
  $: modelChoices = contextChoices($catalog, engineKey, model);
  $: desiredCtx = presetKey && $catalog.presets[presetKey]
    ? Number($catalog.presets[presetKey].ctx) : (modelChoices.length ? Number(modelChoices[0]) : null);
  $: profileHint = desiredCtx
    ? `Uses ${Math.round(desiredCtx / 1024)}k context from its engine profile.`
    : 'Uses the context length stored in its engine profile.';
  $: runMatches = isThis && $status && $status.opts && (desiredCtx == null || Number($status.opts.ctx) === desiredCtx);
  $: runText = $runTransient.until > $nowTick ? $runTransient.text
    : isThis && $status.ready ? 'The assistant is running. Type your question below.'
    : isThis ? 'Loading, this takes about a minute…' + ($status.load_error ? ' ' + friendly($status.load_error) : '')
    : running ? 'Another model is running. Switch to this one when you are ready.'
    : !ready1 ? 'Complete steps 1 and 2 first.'
    : 'The assistant is stopped. Click “Start” when you are ready.';
  $: runGood = isThis && $status.ready && $runTransient.until <= $nowTick;
  $: startDisabled = !ready1 || (running && isThis && runMatches);
  $: startPrimary = ready1 && (!running || !isThis || !runMatches);
  $: startLabel = !running ? 'Start' : isThis ? (runMatches ? 'Running' : 'Apply changes') : 'Switch';
  $: stopDisabled = !running;

  async function changePreset(value) {
    await setSimplePreset(value);
    // Changing the mode of the model that is already running applies it right away: the panel
    // stops the old process and starts the same model with the new preset, without a manual stop.
    if (running && isThis) await startSimple();
  }

  // step 4
  $: chatReady = isThis && $status && $status.ready;

  // one current action, one indicator
  $: loaderState = engineJob ? { label: 'Installing the model program', pct: null, indet: true }
    : dl ? { label: 'Downloading the model', pct: dl.percent, indet: false }
    : running && !isThis ? { label: 'Another assistant is running', pct: null, indet: true }
    : isThis && $status && !$status.ready ? { label: 'Loading the model into memory, about a minute', pct: null, indet: true }
    : $chatBusy ? { label: 'Thinking about the answer', pct: null, indet: true }
    : null;
  $: loaderVisible = !!loaderState;
  $: loaderLabel = loaderState ? loaderState.label : '';
  $: loaderPct = loaderState && loaderState.pct != null ? Math.round(loaderState.pct) : '';

  // A finished step folds into its own line: what is done does not need a screen, only a way back.
  let openStep1 = false;
  let openStep2 = false;
  $: step1Folded = engineOk && !openStep1;
  $: step2Folded = modelOk && !openStep2;
  $: engineDoneText = engineOk
    ? `Installed${info && info.engine ? ' — ' + ($catalog.engines[info.engine] ? $catalog.engines[info.engine].label : info.engine) : ''}`
    : '';
  // The folded line names the model the way the list names it, not by its key: "Groot 19B-A3B,
  // OptiQ 4-bit on disk", not "groot-19b-a3b-optiq4 on disk". The engine is already named in step 1,
  // so its bracket is dropped here.
  $: modelTitle = (info && info.label ? info.label : model).replace(/\s*\([^()]*\)\s*$/, '');
  $: modelDoneText = modelOk ? `${modelTitle} on disk` : '';

  async function send() {
    if ($chatBusy) return;
    simpleChatStat.set('Thinking… An answer usually takes 2–30 seconds.');
    answerHtml = '';
    sending = true;
    const r = await sendChatAction(prompt, 600, $simp.mode);
    sending = false;
    if (r.ok) {
      answerHtml = renderAnswer(r.answer);
      simpleChatStat.set(`Answered in ${r.seconds} s.`);
    } else {
      simpleChatStat.set(friendly(r.error));
    }
  }
</script>

<Stack gap="xl" class="pb-8">
  <h1 class="sr-only">Simple: four steps from an empty Mac to an answer</h1>
  <div class="view-head">
    <h1 class="panel-title">Simple</h1>
    {#if loaderVisible}
      <div class="simple-loading" aria-live="polite">
        <div class="ld-top">
          <span class="simple-loading-text">{loaderLabel}</span>
          <span class="ld-pct">{loaderPct !== '' ? loaderPct + '%' : ''}</span>
        </div>
        <Progress value={loaderPct === '' ? 0 : loaderPct} indeterminate={loaderState ? loaderState.indet : false} label={loaderLabel} size="sm" />
      </div>
    {/if}
  </div>

  <Grid min="24rem" gap="xl" class="items-start">
    <Stack gap="xl">
      <div class="step" class:done={engineOk}>
        <div class="num">1</div>
        <div>
          <div class="step-head">
            <h2>Install the model program</h2>
            {#if engineOk}
              <Badge tone="success" class="border border-line rounded-full px-2">done</Badge>
              {#if !openStep1}<Button size="sm" variant="quiet" on:click={() => (openStep1 = true)}>Change</Button>{/if}
            {/if}
          </div>
          {#if engineOk && !openStep1}<p class="step-summary muted" title={engineDoneText}>{engineDoneText}</p>{/if}
          {#if !step1Folded}
            <p class="explain">The program that runs models on your Mac. Install once: 3–5 minutes.</p>
            <Card padding="md" class="shadow-none">
              <div class="msg">{engineText}</div>
              {#if !engineBtnHidden}
                <div class="row-actions">
                  <Button variant={engineBtnPrimary ? 'primary' : 'secondary'} disabled={engineBtnDisabled} on:click={installEngineForSimple}>Install</Button>
                </div>
              {/if}
            </Card>
          {/if}
        </div>
      </div>

      <div class="step" class:done={modelOk}>
        <div class="num">2</div>
        <div>
          <div class="step-head">
            <h2>Choose and download a model</h2>
            {#if modelOk}
              <Badge tone="success" class="border border-line rounded-full px-2">done</Badge>
              {#if !openStep2}<Button size="sm" variant="quiet" on:click={() => (openStep2 = true)}>Change</Button>{/if}
            {/if}
          </div>
          {#if modelOk && !openStep2}<p class="step-summary muted" title={modelDoneText}>{modelDoneText}</p>{/if}
          {#if !step2Folded}
            <p class="explain">The model is the assistant's knowledge. It downloads once and takes disk space.</p>
            <Card padding="md" class="shadow-none">
              <Select label="What do you need it for?" options={purposeOptions} value={$simp.purpose} on:change={(e) => setSimplePurpose(e.detail.value)} />
              <div class="row-actions" style="align-items:center">
                <span class="muted" style="flex:1 1 auto;min-width:0">{$recommendText}</span>
                {#if $recommendButton}
                  <Button variant="secondary" on:click={useRecommendedModel}>Use the recommended model</Button>
                {/if}
              </div>
              {#if $recommendButton}
                <p class="hint" use:linkHint>The model chosen below is a different one, and it stays on disk. This button switches to the
                  recommended model and downloads it if it is not here yet.</p>
              {/if}
              <Select label="Model" class="block" options={simpleModelOptions($catalog)} value={model} on:change={(e) => setSimpleModel(e.detail.value)} />
              <p class="hint" use:linkHint>{modelInfoText}</p>
              {#if $simpleModes.length >= 2}
                <Select label="How it answers" class="block" options={$simpleModes} value={$simp.mode} on:change={(e) => setSimpleMode(e.detail.value)} />
              {/if}
              <div class="row-actions">
                {#if modelOk}
                  <span class="muted">On disk{sm.size ? ', ' + sm.size : ''}. Nothing to download.</span>
                {:else}
                  <Button variant={modelBtnPrimary ? 'primary' : 'secondary'} disabled={modelBtnDisabled} on:click={() => startModelDownload(model)}>Download model</Button>
                {/if}
                {#if $cancelVisible}
                  <Button variant="quiet" on:click={cancelModelDownload}>Cancel download</Button>
                {/if}
              </div>
              {#if !modelOk}
                <div class="msg">{modelText}</div>
              {/if}
            </Card>
          {/if}
        </div>
      </div>

      <div class="step" class:done={isThis && $status && $status.ready}>
        <div class="num">3</div>
        <div>
          <div class="step-head"><h2>Start the assistant</h2>{#if isThis && $status && $status.ready}<Badge tone="success" class="border border-line rounded-full px-2">done</Badge>{/if}</div>
          <Card padding="lg" class={'shadow-none ' + (ready1 ? '' : 'opacity-60')}>
            {#if simplePresetOptions.length}
              <Select label="Mode" options={simplePresetOptions} value={presetKey} on:change={(e) => changePreset(e.detail.value)} />
            {:else}
              <p class="hint simple-prefix">{profileHint}</p>
            {/if}
            {#if $verdictSimple}
              <Notice tone={$verdictSimple.tone || 'info'} class="block">{$verdictSimple.message}</Notice>
            {/if}
            <div class="actions">
              <Button variant={$verdictSimple.verdict === 'risk' ? 'secondary' : (startPrimary ? 'primary' : 'secondary')} disabled={startDisabled} on:click={startSimple}>{$verdictSimple.verdict === 'risk' ? 'Start anyway' : startLabel}</Button>
              <Button variant="secondary" disabled={stopDisabled} title={stopDisabled ? 'The assistant is not running' : 'Stop the assistant'} on:click={stopEngineAction}>Stop</Button>
            </div>
            <div class="msg" class:good={runGood}>{runText}</div>
          </Card>
        </div>
      </div>
    </Stack>

    <div class="step" class:done={false}>
      <div class="num">4</div>
      <div>
        <h2>Ask the assistant</h2>
        <Card padding="lg" class={'shadow-none ' + (chatReady ? '' : 'opacity-60')}>
          <div class="row-actions end">
            <TextArea label="Your question" class="flex-1 min-w-0" bind:value={prompt} placeholder="For example: explain in simple words what a model is" rows={3} />
            <Button variant="primary" disabled={!chatReady || $chatBusy} on:click={send}>Send</Button>
          </div>
          <div class="card-head block">
            <h2 class="panel-sub">Answer</h2>
            <Button size="sm" variant="secondary" disabled={!$lastAnswer || $chatBusy || sending} title={$lastAnswer ? 'Copy the last answer' : 'There is no answer to copy yet'} on:click={copyAnswer}>Copy answer</Button>
          </div>
          <Prose class="answer chat-answer">
            {#if answerHtml}
              {@html answerHtml}
            {:else}
              <p class="muted">{sending || $chatBusy ? 'Thinking…' : 'The answer will appear here.'}</p>
            {/if}
          </Prose>
          <p class="hint chat-stat" id="s-chatstat">{$simpleChatStat || ' '}</p>
          <p class="hint chat-note">The assistant can make mistakes. Check important facts in reliable sources.</p>
        </Card>
      </div>
    </div>
  </Grid>
</Stack>
