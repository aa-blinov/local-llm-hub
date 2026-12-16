<script>
  // Programs and models view: engines and models with install and remove,
  // adding a model from Hugging Face, model folders, the job log.
  import { Badge, Button, Card, Select, Stack, Table, TextArea, TextField } from '@monos/ui';
  import {
    catalog, comps, folders, userModels, jobPanel, hfMsg, folderMsg,
    brewMissing, brewMsg, installHomebrewAction, engineOptions,
    componentAction, cancelWatchedJob,
    addHfModel, removeHfModel, addFolder, removeFolder,
  } from '../lib/state.js';
  import { friendly, getModelFit } from '../api.js';
  import { linkHint } from '../lib/linkHint.js';

  let hfRepo = '';
  const folderHint = 'One folder per line';
  const folderExample = 'For example: /Volumes/Models, ~/.lmstudio/models or ~/Documents/my-model';
  let folderPath = '';

  let fitModel = 'qwen4-35b-a3b-oq4e-mtp';
  let fitEngine = 'omlx';
  let fitData = null;
  let fitLoading = false;
  $: if ($catalog) {
    if (!$catalog.models[fitModel]) fitModel = Object.keys($catalog.models)[0] || '';
    const info = $catalog.models[fitModel];
    if (info && !(info.engines || [info.engine]).includes(fitEngine)) fitEngine = info.engine;
  }
  $: fitModelOptions = $catalog
    ? Object.entries($catalog.models).map(([value, info]) => ({ value, label: info.label }))
    : [];
  $: fitEngineOptions = $catalog && fitModel
    ? engineOptions($catalog).filter((option) => {
        const info = $catalog.models[fitModel];
        return info && (info.engines || [info.engine]).includes(option.value);
      })
    : [];
  $: if ($catalog && fitModel && fitEngine) void refreshFit();

  async function refreshFit() {
    fitLoading = true;
    fitData = await getModelFit(fitModel, fitEngine);
    fitLoading = false;
  }

  const fitColumns = [
    { key: 'label', label: 'Mac configuration' },
    { key: 'ram', label: 'RAM', align: 'right' },
    { key: 'ctx', label: 'Context', align: 'right' },
    { key: 'memory', label: 'Peak RAM / SSD', align: 'right' },
    { key: 'verdict', label: 'Fit' },
  ];
  const gib = (value) => (value == null ? '—' : value.toFixed(1) + ' GiB');
  $: fitRows = fitData && fitData.rows
    ? fitData.rows.map((row) => ({
        ...row,
        ram: row.ram_gib == null ? '—' : row.ram_gib.toFixed(0) + ' GB',
        ctx: row.ctx == null ? '—' : row.ctx.toLocaleString('en-US') + ' tokens',
        need: gib(row.need_gib),
        ssd: gib(row.ssd_cache_gib),
        memory: `${gib(row.peak_gib)} / ${gib(row.ssd_cache_gib)}`,
      }))
    : [];

  // The job log keeps its place when read to the end, like the program log.
  let jobEl;
  let jobStick = true;
  function onJobScroll() {
    if (jobEl) jobStick = jobEl.scrollTop + jobEl.clientHeight >= jobEl.scrollHeight - 20;
  }
  $: if (jobEl && $jobPanel) {
    if (jobStick) jobEl.scrollTop = jobEl.scrollHeight;
  }

  const rowExtra = (c) => {
    if (c.download) return c.download.percent == null ? 'downloading…' : `downloading ${c.download.percent}%`;
    if (c.job && c.job.state === 'running') return c.job.action === 'install' ? 'installing…' : 'removing…';
    if (c.job && c.job.state === 'error') return 'error: ' + friendly(c.job.error || '');
    return '';
  };
  $: engines = $comps.filter((c) => c.kind === 'engine');
  $: models = $comps.filter((c) => c.kind === 'model');
  const sizeText = (c) => (c.size_gib == null ? '—' : c.size_gib.toFixed(2) + ' GiB');

  // The kit's table: one column per fact, the number at the right edge of its column, the action in
  // the last column, which is the corner every action in the panel keeps.
  const componentColumns = (first) => [
    { key: 'label', label: first },
    { key: 'size', label: 'Size', align: 'right' },
    { key: 'status', label: 'Status' },
    { key: 'action', label: 'Actions', align: 'right' },
  ];
  const engineColumns = componentColumns('Program');
  const modelColumns = componentColumns('Model');
  const folderColumns = [
    { key: 'path', label: 'Folder' },
    { key: 'action', label: 'Actions', align: 'right' },
  ];
  const foundColumns = [
    { key: 'label', label: 'Model' },
    { key: 'path', label: 'Path' },
    { key: 'status', label: 'Status' },
  ];
  const userColumns = [
    { key: 'label', label: 'Model' },
    { key: 'repo', label: 'Repository' },
    { key: 'action', label: 'Actions', align: 'right' },
  ];

  // The tables want a key per row and nothing else: the lists come from the API as they are.
  $: folderRows = $folders.dirs.map((path) => ({ id: path, path }));
  $: foundRows = $folders.found.map((model) => ({ id: model.path, ...model }));

  async function onFolderAdd() {
    const added = await addFolder(folderPath);
    if (added) folderPath = '';
  }
  async function onFolderRemove(path) {
    await removeFolder(path);
  }
</script>

<Stack gap="lg" class="pb-8">
  <div class="view-head">
    <h1 class="panel-title">Programs and models</h1>
  </div>
<Card padding="lg" class="shadow-none">
  <h2 class="panel-title">Programs for models</h2>
  {#if $brewMissing}
    <p class="hint" use:linkHint>Some programs arrive from Homebrew, and this Mac has none. The button opens Terminal
      with Homebrew's own installer from brew.sh: Homebrew asks for your password there and takes a few
      minutes. When it finishes, press Install on the program you want.</p>
    <div class="row-actions">
      <Button variant="primary" on:click={installHomebrewAction}>Install Homebrew</Button>
    </div>
    <p class="hint" style="min-height:2.6em">{$brewMsg}</p>
  {/if}
  <Table columns={engineColumns} rows={engines} rowKey="id" caption="Programs for models" emptyLabel="No programs">
    <svelte:fragment slot="cell" let:row let:column>
      {#if column.key === 'label'}
        <div class="font-medium">{row.label}</div>
        <div class="sub">{row.note}{rowExtra(row) ? ', ' + rowExtra(row) : ''}</div>
      {:else if column.key === 'size'}
        <span class="tabular-nums whitespace-nowrap">{sizeText(row)}</span>
      {:else if column.key === 'status'}
        <div class="status-badges">
          <Badge tone={row.installed ? 'success' : undefined} class="status-badge border border-line rounded-full px-2">
            {row.installed ? 'installed' : 'not installed'}
          </Badge>
          {#if row.experimental}
            <Badge tone="warning" class="status-badge border border-line rounded-full px-2">experimental</Badge>
          {/if}
        </div>
      {:else if column.key === 'action'}
        <div class="row-actions flush">
          {#if row.can_install}
            <Button size="sm" variant="primary" disabled={!!(row.download || (row.job && row.job.state === 'running'))} on:click={() => componentAction('install', row.id, row.label)}>Install</Button>
          {/if}
          {#if row.can_uninstall}
            <Button size="sm" variant="secondary" disabled={!!(row.download || (row.job && row.job.state === 'running'))} on:click={() => componentAction('uninstall', row.id, row.label)}>Remove</Button>
          {/if}
        </div>
      {/if}
    </svelte:fragment>
  </Table>

  <h2 class="panel-sub">Models</h2>
  <Table columns={modelColumns} rows={models} rowKey="id" caption="Models" emptyLabel="No models">
    <svelte:fragment slot="cell" let:row let:column>
      {#if column.key === 'label'}
        <div class="font-medium">{row.label}</div>
        <div class="sub">{row.note}{rowExtra(row) ? ', ' + rowExtra(row) : ''}</div>
      {:else if column.key === 'size'}
        <span class="tabular-nums whitespace-nowrap">{sizeText(row)}</span>
      {:else if column.key === 'status'}
        <div class="status-badges">
          <Badge tone={row.installed ? 'success' : undefined} class="status-badge border border-line rounded-full px-2">
            {row.installed ? 'installed' : 'not installed'}
          </Badge>
          {#if row.experimental}
            <Badge tone="warning" class="status-badge border border-line rounded-full px-2">experimental</Badge>
          {/if}
        </div>
      {:else if column.key === 'action'}
        <div class="row-actions flush">
          {#if row.can_install}
            <Button size="sm" variant="primary" disabled={!!(row.download || (row.job && row.job.state === 'running'))} on:click={() => componentAction('install', row.id, row.label)}>Install</Button>
          {/if}
          {#if row.can_uninstall}
            <Button size="sm" variant="secondary" disabled={!!(row.download || (row.job && row.job.state === 'running'))} on:click={() => componentAction('uninstall', row.id, row.label)}>Remove</Button>
          {/if}
        </div>
      {/if}
    </svelte:fragment>
  </Table>

  <h2 class="panel-sub">Memory calculator</h2>
  <p class="hint" use:linkHint>Estimates the conversation length for this Mac and common Apple Silicon configurations. SSD offload keeps the N-gram table and KV pages on disk; the prefill peak still has to fit in RAM.</p>
  <div class="row-actions end">
    <Select label="Model" options={fitModelOptions} value={fitModel} on:change={(e) => { fitModel = e.detail.value; refreshFit(); }} />
    <Select label="Program" options={fitEngineOptions} value={fitEngine} on:change={(e) => { fitEngine = e.detail.value; refreshFit(); }} />
  </div>
  <div class="block" style="min-height:18rem;overflow-x:auto">
    {#if fitLoading && !fitData}
      <p class="hint" use:linkHint>Calculating memory…</p>
    {:else if fitData && fitData.ok}
      <p class="hint" use:linkHint>{fitData.formula}</p>
      <Table columns={fitColumns} rows={fitRows} rowKey="key" caption="Model fit by Mac configuration" emptyLabel="No configurations">
        <svelte:fragment slot="cell" let:row let:column>
          {#if column.key === 'label'}
            <div class="font-medium">{row.current ? 'This Mac — ' : ''}{row.label}</div>
          {:else if column.key === 'verdict'}
            <Badge tone={row.verdict === 'fits' ? 'success' : row.verdict === 'unknown' ? undefined : 'warning'} class="border border-line rounded-full px-2">
              {row.verdict === 'fits' ? 'fits' : row.verdict === 'unknown' ? 'unknown' : 'too small'}
            </Badge>
          {:else}
            <span class="tabular-nums whitespace-nowrap">{row[column.key]}</span>
          {/if}
        </svelte:fragment>
      </Table>
    {:else}
      <p class="hint" use:linkHint>Choose a model to see the memory estimate.</p>
    {/if}
  </div>

  <h2 class="panel-sub">Add a model from Hugging Face</h2>
  <p class="hint" use:linkHint>Paste a repository name, for example mlx-community/Qwen3.6-27B-4bit. The app checks it first. Nothing is downloaded until you press Install.</p>
  <div class="row-actions end">
    <TextField label="Repository on Hugging Face" bind:value={hfRepo} placeholder="owner/model-name" variant="boxed" class="flex-1 min-w-0" />
    <Button variant="primary" on:click={() => { addHfModel(hfRepo).then((ok) => { if (ok) hfRepo = ''; }); }}>Add repository</Button>
  </div>
  <p class="hint" style="min-height:2.6em">{$hfMsg}</p>

  {#if $userModels.length}
    <Table columns={userColumns} rows={$userModels} rowKey="key" caption="Models added by repository" emptyLabel="No models added yet">
      <svelte:fragment slot="cell" let:row let:column>
        {#if column.key === 'label'}
          <div>{row.label}</div>
          <div class="hint">{row.engine}</div>
        {:else if column.key === 'repo'}
          <span class="break-all">{row.repo}</span>
        {:else if column.key === 'action'}
          <div class="row-actions flush">
            <Button size="sm" variant="quiet" on:click={() => removeHfModel(row.key)}>Remove from list</Button>
          </div>
        {/if}
      </svelte:fragment>
    </Table>
  {:else}
    <p class="hint" use:linkHint>Nothing added by hand yet. A repository pasted above appears here, and its files are only downloaded when you press Install.</p>
  {/if}
</Card>

<Card padding="lg" class="shadow-none">
  <h2 class="panel-title">Where models live</h2>
  <p class="hint" use:linkHint>Models already on this Mac are not downloaded again. Add a folder of models, a whole drive, or one
    model folder itself - the search stops at the first model it meets, so one folder adds exactly one model. One path per
    line.</p>
  <div class="row-actions end">
    <TextArea label="Folders to search" bind:value={folderPath} rows={3} class="flex-1 min-w-0" placeholder={folderHint} />
    <Button variant="primary" on:click={onFolderAdd}>Add folder</Button>
  </div>
  <p class="hint" use:linkHint>{folderExample}</p>
  <p class="hint" style="min-height:2.6em">{$folderMsg}</p>

  <div class="block">
    {#if folderRows.length}
      <Table columns={folderColumns} rows={folderRows} rowKey="id" caption="Folders searched" emptyLabel="No folders yet">
        <svelte:fragment slot="cell" let:row let:column>
          {#if column.key === 'path'}
            <span class="break-all">{row.path}</span>
          {:else if column.key === 'action'}
            <div class="row-actions flush">
              <Button size="sm" variant="quiet" on:click={() => onFolderRemove(row.path)}>Remove</Button>
            </div>
          {/if}
        </svelte:fragment>
      </Table>
    {:else}
      <p class="hint" use:linkHint>No folders yet.</p>
    {/if}
  </div>

  <h2 class="panel-sub">Models found there</h2>
  {#if foundRows.length}
    <Table columns={foundColumns} rows={foundRows} rowKey="id" caption="Models found in folders" emptyLabel="Nothing found">
      <svelte:fragment slot="cell" let:row let:column>
        {#if column.key === 'label'}
          <div class="font-medium">{row.label}</div>
        {:else if column.key === 'path'}
          <span class="hint break-all">{row.path}</span>
        {:else if column.key === 'status'}
          <Badge tone="success" class="border border-line rounded-full px-2 normal-case">ready</Badge>
        {/if}
      </svelte:fragment>
    </Table>
  {:else}
    <p class="hint" use:linkHint>Nothing found. Make sure the folder contains a model (a folder with config.json and .safetensors files, or .gguf files).</p>
  {/if}
</Card>

{#if $jobPanel}
  <Card padding="lg" class="shadow-none">
    <h2 class="panel-title">Operation log <span class="hint inline-block ml-3">{$jobPanel.label}</span></h2>
    <div class="row-actions">
      {#if $jobPanel.running}
        <Button variant="quiet" on:click={cancelWatchedJob}>Cancel</Button>
      {/if}
    </div>
    <pre bind:this={jobEl} on:scroll={onJobScroll} style="max-height:220px">{$jobPanel.log}</pre>
  </Card>
{/if}
</Stack>
