<script>
  // Settings view: four focused tabs - Launch, Status, General and Diagnostics - so the page
  // stays short and each job has one home. The fields, options and messages are the panel's own.
  import { Badge, Button, Card, Checkbox, DescriptionList, Grid, LineChart, Meter, Notice, Prose, Select, Stack, Switch, Tabs, TextArea, TextField } from '@monos/ui';
  import {
    catalog, status, appSettings, adv, verdictAdv, actMsg, dlStateMsg, ocMsg,
    settingsMsg, ctxAdviced, chatBusy,
    engineOptions, presetOptions, modelsForEngine, contextChoices,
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
  import { friendly } from '../api.js';

  $: c = $catalog;
  $: a = $adv;
  $: engine = c ? c.engines[a.engine] : null;
  $: modelCase = c && c.models ? c.models[a.model] : null;
  $: ctxChoices = c ? contextChoices(c, a.engine, a.model) : [];
  $: prefillChoices = engine ? engine.prefill_choices : [];
  $: showMlx = a.engine === 'mlx';
  $: engineOk = !!(engine && engine.binary_ok);
  $: modelOk = !!(modelCase && modelCase.exists);
  $: modelInfoText = modelCase
    ? [(modelCase.simple || {}).size, (modelCase.simple || {}).about].filter(Boolean).join('. ')
    : '';
  $: ctxOptions = ctxChoices.map((v) => ({
    value: String(v),
    label: `${v.toLocaleString('en-US')} tokens${v % 1024 === 0 ? ` (${v / 1024}k)` : ''}`,
  }));
  $: ctxText = a.ctx && a.ctx !== '' ? ctxOptions.find((o) => o.value === String(a.ctx))?.label || `${Number(a.ctx).toLocaleString('en-US')} tokens` : 'automatic';
  $: selectionText = [modelCase && modelCase.label, engine && engine.label, ctxText].filter(Boolean).join(' · ');
  $: connectionItems = c ? [
    { term: 'OpenAI base URL', description: `http://127.0.0.1:${c.port}/v1` },
    { term: 'opencode provider', description: 'local-hub' },
  ] : [];

  let settingsTab = 'launch';
  const settingsTabs = [
    { id: 'launch', label: 'Launch' },
    { id: 'status', label: 'Status' },
    { id: 'general', label: 'General' },
    { id: 'diagnostics', label: 'Diagnostics' },
  ];

  $: running = !!($status && $status.running);
  $: statusWord = !$status ? 'Checking…' : $status.ready ? 'Assistant ready' : $status.running ? 'Loading…' : 'Stopped';
  $: statusTone = !$status ? 'neutral' : $status.ready ? 'success' : $status.running ? 'warning' : 'neutral';
  $: statusDot = !$status ? '' : $status.ready ? 'ok-bg' : $status.running ? 'wait-bg' : 'off-bg';

  // Reads the catalog reactively: the status can arrive before the catalog does.
  $: statusRows = $status ? deriveStatusRows($status, $catalog) : [];
  $: memoryRows = $status ? deriveMemoryRows($status) : [];
  // The kit's list takes terms and descriptions; the swap figure is left out because it is a bar.
  const asItems = (rows) => rows
    .filter(([term]) => !term.startsWith('Swap'))
    .map(([term, description]) => ({ term, description }));
  $: statusItems = asItems(statusRows);
  $: memoryItems = asItems(memoryRows);
  // The trends: five minutes of samples taken on the panel's own poll.
  $: rssTrend = column($samples, 'rss');
  $: memLabels = clockLabels($samples);
  $: memSeries = [series('Free', $samples, 'free'), series('Swap used', $samples, 'swap')];
  // The charts keep their box while they have nothing to draw: a block that grows when a program
  // starts is the one thing the panel must not do.
  $: enough = $samples.length > 2;
  const chartPlaceholder = 'The trend appears after a few measurements, about ten seconds.';
  $: swapUsed = $status && $status.memory ? $status.memory.swap_used_gib : null;
  $: swapTotal = $status && $status.memory ? $status.memory.swap_total_gib : null;
  $: loadErrText = $status && $status.load_error ? 'Loading error: ' + friendly($status.load_error) : '';
  $: launchMessage = loadErrText || $actMsg;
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
  $: dirty = !!draft && !!$appSettings && (
    draft.autostart !== !!$appSettings.autostart ||
    draft.start_view !== ($appSettings.start_view || 'simple') ||
    draft.download_dir.trim() !== ($appSettings.download_dir || '').trim() ||
    draft.hf_token !== ($appSettings.hf_token ? '••••' : '') ||
    +draft.swap_warn_gb !== +$appSettings.swap_warn_gb ||
    +draft.engine_port !== +$appSettings.engine_port
  );
  $: settingsError = !!$settingsMsg && !$settingsMsg.startsWith('Saved');
  $: ocError = !!$ocMsg && !$ocMsg.startsWith('opencode settings updated');
  async function saveSettings() {
    if (!draft) return;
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
  <div>
    <div class="card-head settings-head">
      <h1 class="panel-title">Settings</h1>
      <p class="status-line" aria-live="polite"><span class="dot {statusDot}" aria-hidden="true"></span>{statusWord}</p>
    </div>
    <p class="intro">Choose what the assistant runs with, watch its memory, adjust the panel and open diagnostics.</p>
  </div>

  <Tabs items={settingsTabs} value={settingsTab} on:change={(e) => (settingsTab = e.detail)} variant="line" label="Settings sections" />

  {#if settingsTab === 'launch'}
    <Stack gap="lg">
      <Grid min="22rem" gap="lg" class="items-start">
        <Card padding="lg" class="shadow-none">
          <h2 class="panel-title">Model</h2>
          <Select label="Ready-made setup" options={[{ value: '', label: 'Own settings' }, ...presetOptions(c)]} value={a.preset} on:change={(e) => applyPreset(e.detail.value)} />
          <p class="hint" use:linkHint>A ready-made set: Chat for questions, Coding for programs.</p>

          <Select label="Program for the model" class="block" options={engineOptions(c)} value={a.engine} on:change={(e) => setAdvEngine(e.detail.value)} />
          <p class="hint" use:linkHint>{showMlx
            ? 'It runs the model. MLX is faster on Apple Silicon and has the prefix cache and compressed memory on the right.'
            : 'It runs the model. Its runtime options are managed by the program and the model.'}</p>
          {#if c && !engineOk}
            <p class="hint warn" use:linkHint>This program is not installed yet. Install it in Programs and models.</p>
          {/if}

          <Select label="Model" class="block" options={modelsForEngine(c, a.engine)} value={a.model} on:change={(e) => setAdvModel(e.detail.value)} />
          <p class="hint" use:linkHint>{modelInfoText}</p>
          <div class="row-actions">
            <span class="hint fill">{$dlStateMsg}</span>
            {#if modelCase && modelCase.exists}
              <span class="muted">On disk. Nothing to download.</span>
            {:else}
              <Button variant="secondary"
                disabled={!modelCase || !modelCase.can_download}
                on:click={() => startModelDownload(a.model)}>Download model</Button>
            {/if}
          </div>

          {#if ctxChoices.length}
            <Select label="Conversation length, tokens" class="block" options={ctxOptions} value={a.ctx} on:change={(e) => setAdvCtx(e.detail.value)} />
            <p class="hint" use:linkHint>How much text the assistant keeps in mind. More means more memory.</p>
          {:else}
            <p class="hint block" use:linkHint>This program chooses the conversation length itself.</p>
          {/if}
          {#if $ctxAdviced}<p class="hint" use:linkHint>{$ctxAdviced}</p>{/if}
        </Card>

        <Card padding="lg" class="shadow-none">
          <h2 class="panel-title">Runtime</h2>
          {#if showMlx}
            <Select label="Reading step (prefill)" options={prefillChoices.map((p) => ({ value: String(p), label: String(p) }))} value={a.prefill} on:change={(e) => patchAdv({ prefill: e.detail.value })} />
            <p class="hint" use:linkHint>How much text is read at once. Smaller saves memory but is slower.</p>
            <div class="check">
              <Checkbox checked={a.apc} on:change={(e) => patchAdv({ apc: e.target.checked })}>Cache the start of the conversation (APC)</Checkbox>
            </div>
            <p class="hint" use:linkHint>Saves the start of the conversation to disk so it is not re-read for every question.</p>
            <TextField label="Cache limit, GB" class="block" type="number" bind:value={$adv.apcmem} min="1" max="20" step="1" variant="boxed" />
            <Select label="Compress the conversation memory (KV cache)" class="block" options={kvOptions} value={a.kvbits} on:change={(e) => patchAdv({ kvbits: e.detail.value })} />
            <p class="hint" use:linkHint>Stores the conversation in fewer bits: less memory for long contexts, with some loss of quality. 8-bit is close to full precision; 4-bit saves more but can make answers worse.</p>
          {:else}
            <p class="hint" use:linkHint>This program keeps its own prefill and cache settings. Model-specific options are supplied when it starts.</p>
          {/if}

          <h2 class="panel-sub">Saved cache</h2>
          {#if $status}
            <DescriptionList
              layout="inline"
              class="status-list"
              items={[{ term: 'Conversation starts on disk', description: $status.apc_disk_gib == null ? '—' : $status.apc_disk_gib.toFixed(2) + ' GiB' }]}
            />
          {/if}
          <div class="row-actions">
            <Button variant="secondary" disabled={running} on:click={clearCacheAction}>Clear cache</Button>
          </div>
          <p class="hint" use:linkHint>Clear cache deletes the saved conversation starts on disk; the models themselves stay.</p>

          <h2 class="panel-sub">Connection</h2>
          <DescriptionList layout="inline" items={connectionItems} class="status-list" />
          <p class="hint" use:linkHint>Other programs and opencode read the model from this local address while it is running.</p>
        </Card>
      </Grid>

      <Card padding="lg" class="shadow-none settings-run">
        <div class="card-head">
          <h2 class="panel-title">Run</h2>
          <div class="row-actions flush">
            <Button variant={$verdictAdv.verdict === 'risk' ? 'secondary' : 'primary'} disabled={!modelOk || !engineOk || running} on:click={startAdvanced}>{$verdictAdv.verdict === 'risk' ? 'Start anyway' : 'Start'}</Button>
            <Button variant="secondary" disabled={!running} on:click={stopEngineAction}>Stop</Button>
          </div>
        </div>
        <p class="sub">{selectionText}</p>
        {#if c && !modelOk}
          <p class="hint warn" use:linkHint>The model is not downloaded yet. Download it above before starting.</p>
        {/if}
        <Notice tone={{ ok: 'success', tight: 'warning', risk: 'danger' }[$verdictAdv.verdict] || 'info'} class="block">
          {$verdictAdv.message}
        </Notice>
        <p class="hint settings-message" class:bad={!!loadErrText}>{launchMessage || ' '}</p>
      </Card>
    </Stack>
  {:else if settingsTab === 'status'}
    <Grid min="22rem" gap="lg" class="settings-status-grid">
      <Card padding="lg" class="shadow-none">
        <div class="card-head">
          <h2 class="panel-title">Assistant</h2>
          <Badge tone={statusTone} dot>{statusWord}</Badge>
        </div>
        {#if running}
          <DescriptionList layout="inline" items={statusItems} class="status-list" />
          <div class="chart chart-rss">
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
              <p class="hint" use:linkHint>{chartPlaceholder}</p>
            {/if}
          </div>
        {:else}
          <p class="status-line"><span class="dot-idle" aria-hidden="true"></span>Not running</p>
          <p class="hint" use:linkHint>Nothing has been started yet, so there is nothing to measure. The Mac's memory is below.</p>
        {/if}
        <p class="hint bad settings-message">{loadErrText || ' '}</p>
      </Card>

      <Card padding="lg" class="shadow-none">
        <h2 class="panel-title">Mac memory</h2>
        <DescriptionList layout="inline" items={memoryItems} class="status-list" />
        <div class="chart chart-mem">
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
            <p class="hint" use:linkHint>{chartPlaceholder}</p>
          {/if}
        </div>
        <div class="swap-slot">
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
        <p class="hint settings-message" use:linkHint>{$memMsg || ' '}</p>
      </Card>
    </Grid>
  {:else if settingsTab === 'general'}
    <Stack gap="lg">
      {#if draft}
        <Grid min="22rem" gap="lg">
          <Card padding="lg" class="shadow-none">
            <h2 class="panel-title">Startup and appearance</h2>
            <Switch bind:checked={draft.autostart} disabled={loginUnavailable}>Start the panel at login</Switch>
            <p class="hint" use:linkHint>{#if loginUnavailable}This window was started from the source folder, and macOS starts installed applications only. Open the copy in Applications to use this.{:else if $appSettings && $appSettings.in_window}The application opens by itself after you log in. Turn it off if you do not need that.{:else}The assistant starts by itself after a restart. Turn it off if you do not need that.{/if}</p>
            <Select label="Section to open first" class="block" options={viewOptions} bind:value={draft.start_view} />
            <p class="hint" use:linkHint>The view shown when the panel opens.</p>
          </Card>

          <Card padding="lg" class="shadow-none">
            <h2 class="panel-title">Models and storage</h2>
            <TextField label="Folder for downloaded models" type="text" bind:value={draft.download_dir} placeholder="Default folder" variant="boxed" />
            <p class="hint" use:linkHint>Leave empty for the default. Models are currently stored in: {$appSettings.hf_cache_root}</p>
            <TextField label="Hugging Face token" class="block" type="password" bind:value={draft.hf_token} placeholder="Only for models that ask for it" autocomplete="off" variant="boxed" />
            <p class="hint" use:linkHint>Saved on this Mac with permissions only you can read. The log never shows it.</p>
          </Card>

          <Card padding="lg" class="shadow-none">
            <h2 class="panel-title">Runtime and warnings</h2>
            <TextField label="Port for the program" type="number" bind:value={draft.engine_port} variant="boxed" min="1024" max="65535" step="1" />
            <p class="hint" use:linkHint>The program listens here and opencode is pointed at it. Change it when another program already uses 8000; while the program is running the port cannot change.</p>
            <TextField label="Warn when swap usage exceeds, GB" class="block" type="number" bind:value={draft.swap_warn_gb} variant="boxed" min="1" max="64" step="1" />
            <p class="hint" use:linkHint>The Status tab warns when macOS starts using disk space as memory above this amount.</p>
          </Card>

          <Card padding="lg" class="shadow-none">
            <h2 class="panel-title">Integrations</h2>
            <p class="hint" use:linkHint>Update opencode writes the local-hub provider into <code>~/.config/opencode/</code> using the model and context selected in the Launch tab. Other providers and comments stay, and a backup is created first.</p>
            <div class="row-actions">
              <Button variant="secondary" on:click={syncOpencodeAction}>Update opencode</Button>
            </div>
            <p class="hint settings-message" class:good={!!$ocMsg && !ocError} class:bad={ocError}>{$ocMsg || ' '}</p>
          </Card>
        </Grid>

        <Card padding="md" class="shadow-none settings-save">
          <div class="split-actions settings-save-row">
            <p class="hint fill" class:bad={settingsError} class:good={!dirty && !settingsError && !!$settingsMsg}>
              {#if dirty && settingsError}{$settingsMsg}
              {:else if dirty}You have unsaved changes.
              {:else if $settingsMsg}{$settingsMsg}
              {:else}All settings match what the panel is using.{/if}
            </p>
            <Button variant="primary" disabled={!dirty} on:click={saveSettings}>Save settings</Button>
          </div>
        </Card>
      {/if}
    </Stack>
  {:else if settingsTab === 'diagnostics'}
    <Grid min="22rem" gap="lg" class="diag-grid">
      <Stack gap="lg">
        <Card padding="lg" class="shadow-none">
          <h2 class="panel-title">Answer check</h2>
          <TextArea label="Prompt" bind:value={promptText} rows={3} />
          <div class="row-actions end">
            <TextField label="Maximum tokens in the answer" class="flex-1 min-w-0" type="number" bind:value={maxTok} variant="boxed" min="1" max="2048" />
            <Button variant="primary" disabled={!(($status && $status.ready)) || $chatBusy} on:click={sendDiag}>Send</Button>
          </div>
          <p class="hint" use:linkHint>{$status && $status.ready ? 'Sends one prompt to the running model.' : 'Start the assistant first, then check an answer here.'}</p>
          <Prose class="answer chat-answer">
            {#if answerHtml}
              {@html answerHtml}
            {:else}
              <p class="muted">The answer will appear here.</p>
            {/if}
          </Prose>
          <p class="hint settings-message">{diagStat || ' '}</p>
        </Card>

        <Card padding="lg" class="shadow-none histpanel">
          <h2 class="panel-title">History</h2>
          {#if $historyEvents.length}
            <div class="hist-list">
              {#each $historyEvents as e}
                <div class="hist-row"><span class="t">{e.ts.slice(5, 16).replace('T', ' ')}</span> {histText(e)}</div>
              {/each}
            </div>
          {:else}
            <p class="hint" use:linkHint>No events yet.</p>
          {/if}
        </Card>
      </Stack>
      <div class="logpanel-slot">
        <Card padding="lg" class="shadow-none logpanel">
          <div class="card-head">
            <h2 class="panel-title">Program log</h2>
            <Button size="sm" variant="secondary" on:click={refreshLog}>Refresh</Button>
          </div>
          <pre bind:this={logEl} on:scroll={onLogScroll} class:empty={!$logText}>{$logText
            || 'No output yet. The program writes here from the moment it starts; lines appear on their own.'}</pre>
          <p class="hint" use:linkHint>{logAgeText}</p>
        </Card>
      </div>
    </Grid>
  {/if}
</Stack>
