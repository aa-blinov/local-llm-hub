<script>
  // Settings view: the launch and status cards first, then General settings, then Diagnostics - the
  // last section, open, because it is what a person goes to when something is wrong. The fields,
  // options and messages are the panel's own.
  import { Button, Card, Checkbox, DescriptionList, Grid, LineChart, Meter, TextField, Select, Notice, Prose, Stack, TextArea } from '@monos/ui';
  import {
    catalog, status, appSettings, adv, verdictAdv, actMsg, dlStateMsg, ocMsg,
    settingsMsg, ctxAdviced, chatBusy,
    engineOptions, presetOptions, modelsForEngine,
    setAdvEngine, setAdvModel, setAdvCtx, patchAdv, applyPreset,
    startAdvanced, stopEngineAction, clearCacheAction, syncOpencodeAction,
    startModelDownload, sendChatAction, refreshLog, saveSettingsFrom,
    deriveStatusRows, deriveMemoryRows, logText, logAt, historyEvents, historyNames,
    freeMemoryAction, memMsg,
  } from '../lib/state.js';
  import { samples, clockLabels, series, column } from '../lib/history.js';
  import { renderAnswer } from '../lib/markup.js';
  import { onMount } from 'svelte';
  import { linkHint } from '../lib/linkHint.js';
  import { nowTick } from '../lib/nowTick.js';
  import { friendly } from '../api.js';

  $: c = $catalog;
  $: a = $adv;
  $: engine = c ? c.engines[a.engine] : null;
  $: ctxChoices = engine ? engine.ctx_choices : [];
  $: prefillChoices = engine ? engine.prefill_choices : [];
  $: showMlx = a.engine === 'mlx';
  $: modelCase = c && c.models ? c.models[a.model] : null;

  // Reads the catalog reactively: the status can arrive before the catalog does.
  $: statusRows = $status ? deriveStatusRows($status, $catalog) : [];
  $: memoryRows = $status ? deriveMemoryRows($status) : [];
  // The kit's list takes terms and descriptions; the swap figure is left out because it is a bar.
  const asItems = (rows) => rows
    .filter(([term]) => !term.startsWith('Swap'))
    .map(([term, description]) => ({ term, description }));
  $: statusItems = asItems(statusRows);
  // The trends: five minutes of samples taken on the panel's own poll.
  $: rssTrend = column($samples, 'rss');
  $: memLabels = clockLabels($samples);
  $: memSeries = [series('Free', $samples, 'free'), series('Swap used', $samples, 'swap')];
  // The two charts keep their place while they have nothing to draw: a block that grows by 130 px when
  // a program starts is the one thing the panel must not do, so a line of text stands in for the chart.
  $: enough = $samples.length > 2;
  $: rssPlaceholder = 'The trend appears after a few measurements, about ten seconds.';
  $: memoryPlaceholder = 'The trend appears after a few measurements, about ten seconds.';
  $: memoryItems = asItems(memoryRows);
  $: swapUsed = $status && $status.memory ? $status.memory.swap_used_gib : null;
  $: swapTotal = $status && $status.memory ? $status.memory.swap_total_gib : null;
  $: loadErrText = $status && $status.load_error ? 'Loading error: ' + friendly($status.load_error) : '';
  $: memWarnText = $status && $status.memory && $status.memory.swap_used_gib != null
    && $status.memory.swap_used_gib > (($appSettings && $appSettings.swap_warn_gb) || 12)
    ? 'The disk is being used as memory, so work will be slower. Close other programs.' : '';

  const kvOptions = [
    { value: '', label: 'Off (full precision)' },
    { value: '8', label: '8-bit' },
    { value: '4', label: '4-bit (recommended)' },
  ];
  const viewOptions = [
    { value: 'simple', label: 'Simple' },
    { value: 'panel', label: 'Settings' },
    { value: 'components', label: 'Programs and models' },
  ];

  // ---- diagnostics: answer check ----
  let promptText = 'Explain in two sentences why the sky is blue.';
  let maxTok = '600';
  let answerHtml = '';
  let diagStat = '';
  async function sendDiag() {
    diagStat = 'Thinking… An answer usually takes 2–30 seconds.';
    answerHtml = '';
    const r = await sendChatAction(promptText, +maxTok || 600, null);
    diagStat = r.ok ? `Answered in ${r.seconds} s.` : friendly(r.error);
    answerHtml = r.ok ? renderAnswer(r.answer) : '';
  }

  // ---- diagnostics: the log keeps its place when read to the end ----
  let logEl;
  let logStick = true;
  function onLogScroll() {
    logStick = logEl.scrollTop + logEl.clientHeight >= logEl.scrollHeight - 20;
  }
  $: if (logEl && $logText !== undefined) {
    if (logStick) logEl.scrollTop = logEl.scrollHeight;
  }
  // The log is a tail, not a file to open: it is read every two seconds while this view is on
  // screen, and the line under it says how old the last read is. Refresh stays for the moment a
  // person wants the newest words now.
  onMount(() => {
    void refreshLog();
    const timer = setInterval(() => { void refreshLog(); }, 2000);
    return () => clearInterval(timer);
  });
  let ageNow = Date.now();
  onMount(() => {
    const timer = setInterval(() => { ageNow = Date.now(); }, 1000);
    return () => clearInterval(timer);
  });
  $: logAge = $logAt ? Math.max(0, Math.round((ageNow - $logAt) / 1000)) : null;
  $: logAgeText = logAge == null ? 'Not read yet.'
    : logAge < 2 ? 'Updated just now, and every two seconds.'
    : `Updated ${logAge} s ago.`;

  // ---- diagnostics: history ----
  function histText(e) {
    const extra = e.event === 'chat' ? `, ${e.tok_s ?? '—'} tok/s` : (e.exit_code != null ? `, exit code ${e.exit_code}` : '');
    return `${historyNames[e.event] || e.event}${e.model ? ' — ' + e.model : ''}${extra}`;
  }

  // ---- general settings ----
  // A window built in the repository has no login item to offer: macOS starts an installed
  // application, and a development window is not one. The checkbox says so instead of pretending.
  $: loginUnavailable = !!($appSettings && $appSettings.in_window && $appSettings.login_available === false);

  let draft = null;
  $: if ($appSettings && !draft) {
    draft = {
      autostart: !!$appSettings.autostart,
      start_view: $appSettings.start_view || 'simple',
      download_dir: $appSettings.download_dir || '',
      hf_token: $appSettings.hf_token ? '••••' : '',
      swap_warn_gb: $appSettings.swap_warn_gb,
      engine_port: $appSettings.engine_port,
    };
  }
  async function saveSettings() {
    const before = $appSettings;
    const body = {
      autostart: draft.autostart,
      start_view: draft.start_view,
      download_dir: draft.download_dir.trim(),
      hf_token: draft.hf_token,
      swap_warn_gb: +draft.swap_warn_gb,
      engine_port: +draft.engine_port,
    };
    const ok = await saveSettingsFrom(body);
    if (ok) draft = null; // refilled from the saved settings
  }
</script>

<Stack gap="xl" class="pb-8">
  <h1 class="sr-only">Settings: launch the program, its settings, and the diagnostics</h1>
  <!-- The launch and status cards name themselves, so the screen starts with them: a group label that
       only repeats the two titles under it is a third name for the same thing, and it reads as
       belonging to nothing. The two labels further down separate groups whose cards say other words. -->
  <section>
    <Grid min="22rem" gap="lg">
      <Card padding="lg" class="shadow-none">
        <h2 class="panel-title">Launch</h2>
        <Select label="Mode" options={[{ value: '', label: 'Own settings' }, ...presetOptions(c)]} value={a.preset} on:change={(e) => applyPreset(e.detail.value)} />
        <p class="hint" use:linkHint>A ready-made set: Chat for questions, Coding for programs.</p>
        <Notice tone={{ ok: 'success', tight: 'warning', risk: 'danger' }[$verdictAdv.verdict] || 'info'} class="block">
          {$verdictAdv.message}
        </Notice>
        <div class="actions">
          <Button variant={$verdictAdv.verdict === 'risk' ? 'secondary' : 'primary'} disabled={!!($status && $status.running)} on:click={startAdvanced}>{$verdictAdv.verdict === 'risk' ? 'Start anyway' : 'Start'}</Button>
          <Button variant="secondary" disabled={!($status && $status.running)} on:click={stopEngineAction}>Stop</Button>
        </div>
        <p class="hint" style="min-height:2.6em">{$actMsg}</p>

        <Select label="Program for the model" class="block" options={engineOptions(c)} value={a.engine} on:change={(e) => setAdvEngine(e.detail.value)} />
        <p class="hint" use:linkHint>{showMlx
          ? 'It runs the model. MLX is faster on Apple Silicon, and has the prefix cache and the compressed memory below.'
          : 'It runs the model. Cache and compression controls depend on the selected engine.'}</p>
        <Select label="Model" class="block" options={modelsForEngine(c, a.engine)} value={a.model} on:change={(e) => setAdvModel(e.detail.value)} />
        <div class="row-actions">
          <span class="hint fill">{$dlStateMsg || (modelCase && !modelCase.can_download ? 'This model must be placed on disk by hand' : '')}</span>
          {#if modelCase && modelCase.exists}
            <span class="muted">On disk. Nothing to download.</span>
          {:else}
            <Button variant="secondary"
              disabled={!modelCase || !modelCase.can_download}
              on:click={() => startModelDownload(a.model)}>Download model</Button>
          {/if}
        </div>

        {#if ctxChoices.length}
          <Select label="Conversation length, tokens" class="block" options={ctxChoices.map((v) => ({ value: String(v), label: v.toLocaleString('en-US') + ' tokens' }))} value={a.ctx} on:change={(e) => setAdvCtx(e.detail.value)} />
          <p class="hint" use:linkHint>How much text the assistant keeps in mind. More means more memory.</p>
        {:else}
          <p class="hint" use:linkHint>This engine manages conversation length itself.</p>
        {/if}
        <p class="hint" use:linkHint>{$ctxAdviced}</p>

        {#if showMlx}
          <div>
            <Select label="Reading step (prefill)" class="block" options={prefillChoices.map((p) => ({ value: String(p), label: String(p) }))} value={a.prefill} on:change={(e) => patchAdv({ prefill: e.detail.value })} />
            <p class="hint" use:linkHint>How much text is read at once. Smaller saves memory but is slower.</p>
            <div class="check">
              <Checkbox checked={a.apc} on:change={(e) => patchAdv({ apc: e.target.checked })}>Cache the start of the conversation (APC)</Checkbox>
            </div>
            <p class="hint" use:linkHint>Saves the start of the conversation to disk so it is not re-read for every question.</p>
            <TextField label="Cache limit, GB" class="block" type="number" bind:value={$adv.apcmem} min="1" max="20" step="1" variant="boxed" />
            <Select label="Compress the conversation memory (KV cache)" class="block" options={kvOptions} value={a.kvbits} on:change={(e) => patchAdv({ kvbits: e.detail.value })} />
            <p class="hint" use:linkHint>Stores the conversation in fewer bits: less memory for long contexts, with some loss of quality. 8-bit is close to full precision; 4-bit saves more but can make answers worse.</p>
          </div>
        {/if}
        <!-- The cache these fields set is the cache the buttons below measure and empty, and the
             agent that reads the program comes from the same launch: the block ends the card. -->
        <h2 class="panel-sub block">Cache and opencode</h2>
        {#if $status}
          <DescriptionList
            layout="inline"
            class="status-list"
            items={[{ term: 'Saved conversation starts', description: $status.apc_disk_gib == null ? '—' : $status.apc_disk_gib.toFixed(2) + ' GiB' }]}
          />
        {/if}
        <div class="split-actions">
          <Button variant="secondary" disabled={!!($status && $status.running)} on:click={clearCacheAction}>Clear cache</Button>
          <Button variant="secondary" on:click={syncOpencodeAction}>Update opencode</Button>
        </div>
        <p class="hint" use:linkHint>Clear cache deletes the saved conversation starts on disk; the models themselves stay.
          Update opencode writes the provider block into the opencode config and leaves the rest of that file alone.</p>
        <p class="hint" style="min-height:2.6em">{$ocMsg}</p>
      </Card>

      <Card padding="lg" class="shadow-none">
        <h2 class="panel-title">Status</h2>
        {#if $status && $status.running}
          <DescriptionList layout="inline" items={statusItems} class="status-list" />
        {:else}
          <p class="status-line"><span class="dot-idle" aria-hidden="true"></span>Not running</p>
          <p class="hint" use:linkHint>Nothing has been started yet, so there is nothing to measure. The figures below are the Mac's,
            not the program's.</p>
        {/if}
        {#if $status && $status.running}
        <div class="chart" style="min-height:10rem">
          {#if enough}
            <LineChart
              labels={memLabels}
              series={[{ name: 'Used by the program', values: rssTrend }]}
              label="Memory the program uses, last five minutes"
              description="Memory the program uses, last five minutes."
              height={130}
              area
              min={0}
              legend={false}
              labelsHeading="Time"
              format={(v) => v.toFixed(1) + ' GiB'}
            />
          {:else}
            <p class="hint" use:linkHint>{rssPlaceholder}</p>
          {/if}
        </div>
        {/if}
        <p class="hint bad" style="min-height:2.6em">{loadErrText}</p>
        <h2 class="panel-sub">Memory</h2>
        <DescriptionList layout="inline" items={memoryItems} class="status-list" />
        <div class="chart" style="min-height:12.5rem">
          {#if enough}
            <LineChart
              labels={memLabels}
              series={memSeries}
              label="Free memory and swap, last five minutes"
              description="Free memory and swap on disk, last five minutes."
              height={170}
              area
              min={0}
              labelsHeading="Time"
              format={(v) => v.toFixed(1) + ' GiB'}
            />
          {:else}
            <p class="hint" use:linkHint>{memoryPlaceholder}</p>
          {/if}
        </div>
        <div style="min-height:3.5rem">
          {#if swapUsed != null && swapTotal}
            <Meter
              class="block"
              label="Swap (disk used as memory)"
              value={swapUsed}
              max={swapTotal}
              valueText={(used, total) => `${used.toFixed(2)} of ${total.toFixed(0)} GiB`}
            />
          {/if}
        </div>
        <p class="hint warn" use:linkHint>{memWarnText}</p>
        <div class="row-actions">
          <Button variant="secondary" on:click={freeMemoryAction}>Free memory</Button>
        </div>
        <p class="hint" use:linkHint>Emptying the cache the system keeps gives RAM back at once; macOS asks for your password for it.
          Swap on disk is not cleared by this: only a restart empties it.</p>
        <p class="hint" style="min-height:2.6em">{$memMsg}</p>
      </Card>
    </Grid>
  </section>

  <!-- General settings -->
  <section>
    <h2 class="sec-title">General settings</h2>
    <Card padding="lg" class="shadow-none">
      {#if draft}
        <Checkbox bind:checked={draft.autostart} disabled={loginUnavailable}>Start the panel at login</Checkbox>
        <p class="hint" use:linkHint>{#if loginUnavailable}This window was started from the source folder, and macOS starts installed applications only. Open the copy in Applications to use this.{:else if $appSettings && $appSettings.in_window}The application opens by itself after you log in. Turn it off if you do not need that.{:else}The assistant starts by itself after a restart. Turn it off if you do not need that.{/if}</p>
        <Select label="Section to open first" class="block" options={viewOptions} bind:value={draft.start_view} />
        <TextField label="Folder for downloaded models" class="block" type="text" bind:value={draft.download_dir} placeholder="Default folder" variant="boxed" />
        <p class="hint" use:linkHint>Models are currently stored in: {$appSettings.hf_cache_root}</p>
        <TextField label="Hugging Face token" class="block" type="password" bind:value={draft.hf_token} placeholder="Only for models that ask for it" autocomplete="off" variant="boxed" />
        <p class="hint" use:linkHint>Saved on this Mac with permissions only you can read. The log never shows it.</p>
        <TextField label="Warn when swap usage exceeds, GB" class="block" type="number" bind:value={draft.swap_warn_gb} variant="boxed" min="1" max="64" step="1" />
        <TextField label="Port for the program" class="block" type="number" bind:value={draft.engine_port} variant="boxed" min="1024" max="65535" step="1" />
        <p class="hint" use:linkHint>The program listens here and opencode is pointed at it. Change it when another program already uses
          8000; while the program is running the port cannot change.</p>
        <div class="row-actions"><Button variant="primary" on:click={saveSettings}>Save settings</Button></div>
        <p class="hint" use:linkHint>{$settingsMsg}</p>
      {/if}
    </Card>
  </section>

  <!-- Diagnostics: the last section, open. It is what a person opens when something is wrong. -->
  <section>
    <h2 class="sec-title">Diagnostics</h2>
    <Grid min="22rem" gap="lg" class="diag-grid">
      <!-- The log runs to the bottom of the section: it is the block a person scrolls. -->
      <Stack gap="lg">
        <Card padding="lg" class="shadow-none">
          <h2 class="panel-title">Answer check</h2>
          <TextArea label="Prompt" bind:value={promptText} rows={4} />
          <TextField label="Maximum tokens in the answer" class="block" type="number" bind:value={maxTok} variant="boxed" min="1" max="2048" />
          <div class="actions"><Button variant="primary" disabled={!(($status && $status.ready)) || $chatBusy} on:click={sendDiag}>Send</Button></div>
          <p class="hint" use:linkHint>{diagStat}</p>
          <Prose class="answer">{@html answerHtml}</Prose>
        </Card>
        <Card padding="lg" class="shadow-none histpanel">
          <h2 class="panel-title">History</h2>
          {#if $historyEvents.length}
            {#each $historyEvents as e}
              <div class="hist-row"><span class="t">{e.ts.slice(5, 16).replace('T', ' ')}</span> {histText(e)}</div>
            {/each}
          {:else}
            <p class="hint" use:linkHint>No events yet.</p>
          {/if}
        </Card>
      </Stack>
      <Card padding="lg" class="shadow-none logpanel">
        <div class="card-head">
          <h2 class="panel-title">Program log</h2>
          <Button size="sm" variant="secondary" on:click={refreshLog}>Refresh</Button>
        </div>
        <pre bind:this={logEl} on:scroll={onLogScroll} class:empty={!$logText}>{$logText
          || 'No output yet. The program writes here from the moment it starts; lines appear on their own.'}</pre>
        <p class="hint" use:linkHint>{logAgeText}</p>
      </Card>
    </Grid>
  </section>

</Stack>
