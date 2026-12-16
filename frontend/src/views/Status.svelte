<script>
  // Status view: the assistant's current state and the Mac's memory, with five-minute trends.
  import { Badge, Button, Card, DescriptionList, Grid, LineChart, Meter, Stack } from '@monos/ui';
  import {
    catalog, status, appSettings, deriveStatusRows, deriveMemoryRows, freeMemoryAction, memMsg,
  } from '../lib/state.js';
  import { samples, clockLabels, series, column } from '../lib/history.js';
  import { linkHint } from '../lib/linkHint.js';
  import { friendly } from '../api.js';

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
  $: memWarnText = $status && $status.memory && $status.memory.swap_used_gib != null
    && $status.memory.swap_used_gib > (($appSettings && $appSettings.swap_warn_gb) || 12)
    ? 'The disk is being used as memory, so work will be slower. Close other programs.' : '';
</script>

<Stack gap="lg" class="pb-8">
  <div class="view-head">
    <h1 class="panel-title">Status</h1>
    <p class="status-line" aria-live="polite"><span class="dot {statusDot}" aria-hidden="true"></span>{statusWord}</p>
  </div>

  <Grid min="22rem" gap="lg" class="settings-status-grid items-start">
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
            <div class="chart-empty">
              <span class="sec-title">Collecting measurements</span>
              <p class="hint" use:linkHint>{chartPlaceholder}</p>
            </div>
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
          <div class="chart-empty">
            <span class="sec-title">Collecting measurements</span>
            <p class="hint" use:linkHint>{chartPlaceholder}</p>
          </div>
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
</Stack>
