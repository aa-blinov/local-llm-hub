<script>
  // Application shell: sidebar on desktop, pill tabs on narrow screens, and the
  // four sections selected by the hash (#simple, #status, #panel, #components).
  import { onMount } from 'svelte';
  import { AlertDialog, Button, Container, SidebarItem, Stack, Tabs, Toaster } from '@monos/ui';
  import { themeChoice as themeChoiceStore, cycleTheme } from './lib/theme.js';
  import { view, initRouting, route } from './lib/view.js';
  import {
    status, statusError, runningLabel,
    refreshStatus, loadComponents, loadSettings, loadUserModels,
    refreshLog, refreshHistory,
  } from './lib/state.js';
  import { confirmState, answerConfirm } from './lib/confirm.js';
  import Simple from './views/Simple.svelte';
  import Status from './views/Status.svelte';
  import Settings from './views/Settings.svelte';
  import ComponentsView from './views/ComponentsView.svelte';

  const tabItems = [
    { id: 'simple', label: 'Simple' },
    { id: 'status', label: 'Status' },
    { id: 'panel', label: 'Settings' },
    { id: 'components', label: 'Models' },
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

  const dotClass = (s) => !s ? '' : s.ready ? 'ok-bg' : s.running ? 'wait-bg' : 'off-bg';
  const stateText = (s) => $statusError ? 'panel unavailable' : !s ? '—' : s.ready ? 'assistant ready' : s.running ? 'loading…' : 'stopped';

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
      if (command === 'status') location.hash = '#status';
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
    <SidebarItem href="#status" active={$view === 'status'} class="min-h-11">Status</SidebarItem>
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
  <main>
    {#if $view === 'simple'}
      <Container size="lg" padded={false}><Simple /></Container>
    {:else if $view === 'status'}
      <Container size="lg" padded={false}><Status /></Container>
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
