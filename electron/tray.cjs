// The macOS menu bar status item: a small template icon whose click opens the current assistant
// state, with a Stop action while a model is running and ways back into the window.
//
// The panel stays the source of truth: this module only turns what /api/status and /api/catalog
// answer into menu labels, and the window asks those two endpoints on a timer.

function formatUptime(seconds) {
  if (seconds == null || Number.isNaN(Number(seconds))) return '—';
  const value = Math.max(0, Math.round(Number(seconds)));
  if (value < 60) return `${value} s`;
  if (value < 3600) return `${Math.floor(value / 60)} min`;
  const hours = Math.floor(value / 3600);
  const minutes = Math.floor((value % 3600) / 60);
  return minutes ? `${hours} h ${minutes} min` : `${hours} h`;
}

function startingTrayState() {
  return {
    phase: 'starting',
    word: 'Starting…',
    model: '',
    lines: [{ label: 'Assistant', value: 'Starting the panel…' }],
    canStop: false,
  };
}

function trayState(status, catalog, error) {
  if (error || !status) {
    return {
      phase: 'unavailable',
      word: 'Panel unavailable',
      model: '',
      lines: [{ label: 'Assistant', value: error || 'The panel is not answering.' }],
      canStop: false,
    };
  }
  if (!status.running) {
    return {
      phase: 'stopped',
      word: 'Stopped',
      model: 'No model running',
      lines: [],
      canStop: false,
    };
  }
  const model = status.model_label || status.model || 'Assistant';
  const engine = catalog && catalog.engines && status.engine ? catalog.engines[status.engine] : null;
  const engineLabel = (engine && engine.label) || status.engine || '—';
  const ctx = status.opts && status.opts.ctx ? Number(status.opts.ctx) : null;
  const lastAnswer = status.last_answer
    ? `${status.last_answer.completion_tokens ?? '—'} tokens, ${status.last_answer.tok_s ?? '—'} tok/s`
    : '—';
  const lines = [
    { label: 'Program', value: engineLabel },
    { label: 'Conversation', value: ctx ? `${ctx.toLocaleString('en-US')} tokens` : '—' },
    { label: 'Running for', value: formatUptime(status.uptime_s) },
    { label: 'Last answer', value: lastAnswer },
  ];
  if (status.load_error) lines.push({ label: 'Problem', value: String(status.load_error) });
  return {
    phase: status.ready ? 'running' : 'loading',
    word: status.ready ? 'Running' : 'Loading…',
    model,
    lines,
    canStop: true,
  };
}

function trayTooltip(state) {
  if (!state) return 'Local LLM Hub';
  if (state.model) return `Local LLM Hub — ${state.word}: ${state.model}`;
  return `Local LLM Hub — ${state.word}`;
}

function trayMenuTemplate(state, actions) {
  const current = state || startingTrayState();
  const template = [{
    label: current.model ? `${current.word} — ${current.model}` : current.word,
    enabled: false,
  }];
  for (const line of current.lines || []) {
    template.push({ label: `${line.label}: ${line.value}`, enabled: false });
  }
  if (current.canStop && actions.stop) {
    template.push({ type: 'separator' }, { label: 'Stop Assistant', click: actions.stop });
  }
  template.push(
    { type: 'separator' },
    { label: 'Open Local LLM Hub', click: actions.show },
  );
  if (actions.status) template.push({ label: 'Status…', click: actions.status });
  if (actions.settings) template.push({ label: 'Settings…', click: actions.settings });
  template.push(
    { type: 'separator' },
    { label: 'Quit Local LLM Hub', click: actions.quit },
  );
  return template;
}

module.exports = {
  formatUptime,
  startingTrayState,
  trayState,
  trayTooltip,
  trayMenuTemplate,
};
