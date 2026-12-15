<script>
  // Application shell: sidebar on desktop, top bar on narrow screens, and the
  // three sections selected by the hash (#simple, #panel, #components).
  import { onMount } from 'svelte';
  import { AlertDialog, Badge, Button, Container, DescriptionList, Icon, Popover, SidebarItem, Stack, Tabs, Toaster } from '@monos/ui';
  import { themeChoice as themeChoiceStore, cycleTheme } from './lib/theme.js';
  import { view, initRouting, route } from './lib/view.js';
  import {
    catalog, status, statusError, runningLabel,
    refreshStatus, loadComponents, loadSettings, loadUserModels,
    refreshLog, refreshHistory, quickStartModel, quickStopModel,
  } from './lib/state.js';
  import { confirmState, answerConfirm } from './lib/confirm.js';
  import { friendly } from './api.js';
  import Simple from './views/Simple.svelte';
  import Settings from './views/Settings.svelte';
  import ComponentsView from './views/ComponentsView.svelte';

  const tabItems = [
    { id: 'simple', label: 'Simple' },
    { id: 'panel', label: 'Settings' },
    { id: 'components', label: 'Programs and models' },
  ];

  // Narrow screens use the pill tab bar; clicking changes the hash, which
  // updates the view store.
  function onTab(e) {
    location.hash = '#' + e.detail;
    route();
  }

  // The button cycles system, dark, light.
  $: themeLabel = 'Theme: ' + ($themeChoiceStore || 'system');

  let narrow = false;
  let runLabel = '';
  $: if ($status) runLabel = runningLabel($status);
  $: viewTitle = $view === 'simple' ? 'Simple' : $view === 'panel' ? 'Settings' : 'Programs and models';

  const dotClass = (s) => !s ? '' : s.ready ? 'ok-bg' : s.running ? 'wait-bg' : 'off-bg';
  const stateText = (s) => $statusError ? 'panel unavailable' : !s ? '—' : s.ready ? 'assistant ready' : s.running ? 'loading…' : 'stopped';

  // Top-bar running control: one glance at the model, plus stop / switch / navigation.
  let runOpen = false;
  let runBusyKey = '';
  let runStopping = false;
  $: running = !!($status && $status.running);
  $: runWord = $statusError ? 'Unavailable' : !$status ? 'Checking…' : $status.ready ? 'Running' : $status.running ? 'Loading…' : 'Stopped';
  $: runTone = $statusError ? 'danger' : !$status ? 'neutral' : $status.ready ? 'success' : $status.running ? 'warning' : 'neutral';
  $: runIconClass = $statusError || ($status && !$status.running) ? 'text-danger-text'
    : !$status ? 'text-ink-faint'
    : $status.ready ? 'text-success-text' : 'text-warning-text';
  $: runModelName = running ? ($status.model_label || $status.model) : 'No model running';
  $: runEngine = running && $catalog && $catalog.engines && $catalog.engines[$status.engine]
    ? $catalog.engines[$status.engine].label : '';
  $: runCtx = running && $status.opts && $status.opts.ctx
    ? Number($status.opts.ctx).toLocaleString('en-US') + ' tokens' : '';
  $: runUptime = running && $status.uptime_s != null
    ? ($status.uptime_s < 60 ? `${Math.round($status.uptime_s)} s` : `${Math.floor($status.uptime_s / 60)} min`) : '';
  $: runLastAnswer = running && $status.last_answer
    ? `${$status.last_answer.completion_tokens ?? '—'} tokens, ${$status.last_answer.tok_s ?? '—'} tok/s` : '—';
  $: runInfo = running ? [
    { term: 'Program', description: runEngine || $status.engine || '—' },
    { term: 'Conversation', description: runCtx || '—' },
    { term: 'Running for', description: runUptime || '—' },
    { term: 'Last answer', description: runLastAnswer },
  ] : [];
  $: runModels = $catalog && $catalog.models
    ? Object.entries($catalog.models).filter(([, m]) => m.exists).map(([key, m]) => ({ key, ...m }))
    : [];

  async function stopFromBar() {
    runStopping = true;
    const ok = await quickStopModel();
    runStopping = false;
    if (ok) runOpen = false;
  }

  async function pickModel(key) {
    runBusyKey = key;
    const ok = await quickStartModel(key);
    runBusyKey = '';
    if (ok) runOpen = false;
  }

  function goFromBar(hash) {
    runOpen = false;
    location.hash = hash;
  }

  onMount(() => {
    const media = window.matchMedia('(max-width: 900px)');
    const syncNarrow = () => { narrow = media.matches; };
    syncNarrow();
    media.addEventListener('change', syncNarrow);
    initRouting();
    loadSettings().then(() => route());
    refreshStatus();
    loadComponents();
    refreshLog();
    refreshHistory();
    // The same polling the panel has always used: status every 4 s,
    // components every 6 s, log every 4 s, history every 8 s.
    const timers = [
      setInterval(refreshStatus, 4000),
      setInterval(loadComponents, 6000),
      setInterval(refreshLog, 4000),
      setInterval(refreshHistory, 8000),
    ];
    // The Simple view needs the component list too, so it stays fresh on every view.
    // previous starts at null so the immediate subscription tick counts: a panel
    // opened straight at #components loads the user models like a later visit does.
    let previous = null;
    const unsub = view.subscribe((v) => {
      if (v === 'components' && previous !== 'components') {
        loadComponents();
        loadUserModels();
      }
      previous = v;
    });
    // The menu's Settings entry belongs to the page: the shell asks for it, the hash switches the view.
    const offMenu = window.desktop?.onMenuCommand?.((command) => {
      if (command === 'settings') location.hash = '#panel';
    });
    return () => {
      timers.forEach(clearInterval);
      media.removeEventListener('change', syncNarrow);
      unsub();
      offMenu?.();
    };
  });
</script>

<aside class="sidebar">
  <span class="brand">Local LLM Hub</span>
  <Stack as="nav" gap="xs" class="tabs" aria-label="Sections">
    <SidebarItem href="#simple" active={$view === 'simple'} class="min-h-11">Simple</SidebarItem>
    <SidebarItem href="#panel" active={$view === 'panel'} class="min-h-11">Settings</SidebarItem>
    <SidebarItem href="#components" active={$view === 'components'} class="min-h-11 max-[640px]:hidden">Programs and models</SidebarItem>
    <SidebarItem href="#components" active={$view === 'components'} class="min-h-11 min-[641px]:hidden">Models</SidebarItem>
  </Stack>
  {#if narrow}
    <div class="tabs-pill">
      <Tabs items={tabItems} value={$view} on:change={onTab} variant="pill" label="Sections" />
    </div>
  {/if}
  <div class="side-foot">
    <span class="runinfo">{runLabel}</span>
    <span class="state"><span class="dot {dotClass($status)}"></span><span>{stateText($status)}</span></span>
    <Button variant="quiet" on:click={cycleTheme} class="side-theme justify-start text-sm min-h-11" title="System, dark or light theme">{themeLabel}</Button>
  </div>
</aside>

<div class="content-column">
  <header class="topbar relative z-20 flex min-h-[3.25rem] shrink-0 items-center justify-between gap-comfortable border-b border-line bg-canvas px-comfortable py-snug">
    <span class="sec-title text-ink-soft max-sm:hidden">{viewTitle}</span>
    <Popover bind:open={runOpen} label="Assistant running controls" align="end" width="lg">
      <svelte:fragment slot="trigger" let:toggle let:open={isOpen} let:triggerProps>
        <Button
          variant="secondary"
          class="max-w-[70vw] justify-start !normal-case !tracking-normal sm:max-w-[28rem]"
          on:click={toggle}
          {...triggerProps}
          aria-label={`Assistant: ${runWord}. ${runModelName}`}
        >
          <svelte:fragment slot="icon"><Icon name="unread" size={16} class={runIconClass} /></svelte:fragment>
          {runWord} · {runModelName}
          <svelte:fragment slot="trailing"><Icon name="chevron" size={14} class={isOpen ? 'rotate-180' : ''} /></svelte:fragment>
        </Button>
      </svelte:fragment>

      <Stack gap="lg">
        <div class="flex items-start justify-between gap-comfortable">
          <div class="min-w-0">
            <p class="sec-title">Assistant</p>
            <p class="panel-sub mb-0 mt-1 break-words">{runModelName}</p>
          </div>
          <Badge tone={runTone} dot>{runWord}</Badge>
        </div>

        {#if running}
          <DescriptionList layout="inline" items={runInfo} class="status-list" />
          {#if $status.load_error}
            <p class="hint bad">{friendly($status.load_error)}</p>
          {/if}
          <div class="actions">
            <Button variant="secondary" loading={runStopping} disabled={!!runBusyKey} on:click={stopFromBar}>Stop</Button>
          </div>
        {:else if $statusError}
          <p class="hint bad">The panel is not answering. Check that it is running and try again.</p>
        {:else}
          <p class="hint">Start a downloaded model below, or choose a model and settings in Settings.</p>
        {/if}

        <div class="flex items-center justify-between gap-snug border-t border-line pt-comfortable">
          <span class="sec-title">Models on disk</span>
          <span class="muted">{runModels.length}</span>
        </div>
        {#if runModels.length}
          <div class="flex flex-col gap-snug">
            {#each runModels as m (m.key)}
              <div class="flex items-center justify-between gap-comfortable">
                <div class="min-w-0">
                  <div class="font-medium break-words">{m.label}</div>
                  <div class="sub">{($catalog.engines[m.engine] && $catalog.engines[m.engine].label) || m.engine}</div>
                </div>
                {#if running && $status.model === m.key}
                  <Badge tone="success" dot>running</Badge>
                {:else}
                  <Button
                    size="sm"
                    variant={running ? 'secondary' : 'primary'}
                    loading={runBusyKey === m.key}
                    disabled={!!runBusyKey || runStopping}
                    on:click={() => pickModel(m.key)}
                  >{running ? 'Switch' : 'Start'}</Button>
                {/if}
              </div>
            {/each}
          </div>
        {:else}
          <p class="hint">No downloaded models yet. Add or download one in Programs and models.</p>
        {/if}

        <div class="flex justify-between gap-snug border-t border-line pt-snug">
          <Button size="sm" variant="quiet" on:click={() => goFromBar('#components')}>Programs and models</Button>
          <Button size="sm" variant="quiet" on:click={() => goFromBar('#panel')}>Settings</Button>
        </div>
      </Stack>
    </Popover>
  </header>

  <main>
    {#if $view === 'simple'}
      <Container size="md" padded={false}><Simple /></Container>
    {:else if $view === 'panel'}
      <Container size="lg" padded={false}><Settings /></Container>
    {:else}
      <Container size="lg" padded={false}><ComponentsView /></Container>
    {/if}
  </main>
</div>

<AlertDialog
  open={$confirmState !== null}
  title="Please confirm"
  description={$confirmState ? $confirmState.message : ''}
  confirmLabel={$confirmState ? $confirmState.ok : 'OK'}
  cancelLabel={$confirmState ? $confirmState.cancel : 'Cancel'}
  tone="primary"
  on:confirm={() => answerConfirm(true)}
  on:cancel={() => answerConfirm(false)}
/>
<Toaster position="bottom-right" />
