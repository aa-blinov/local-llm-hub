// The panel's logic layer: everything the old app.js did with shared state.
// Module-level variables became Svelte stores; DOM writes became store
// updates. The views read these and bind their fields to them.
import { writable, get } from 'svelte/store';
import { recordSample } from './history.js';
import {
  friendly, getStatus, getCatalog, getLog, getHistory, getComponents,
  getSettings, getModelDirs, getUserModels, getDownloadState, getJob, getRecommend,
  getContextAdvice, getPreflight, startEngine, stopEngine, clearCache, syncOpencode, freeMemory, installHomebrew,
  sendChat, saveSettings, startDownload, cancelDownload, installComponent, uninstallComponent,
  addModelDir, removeModelDir, addUserModel, removeUserModel,
} from '../api.js';
import { gib, fmt } from './markup.js';
import { toast } from './toastBridge.js';
import { confirmBox } from './confirm.js';

// Labels for the simple view. Keys come from config/registry.json.
export const SIMPLE_PRESETS = {
  chat: 'Chat — for conversations and questions (quick start)',
  coding: 'Coding — for code (remembers more text)',
};

// ---- shared data ----
export const catalog = writable(null);
export const status = writable(null);
export const comps = writable([]);
// The panel's own verdict: a program needs Homebrew and this Mac has none. Nothing to offer otherwise.
export const brewMissing = writable(false);
export const brewMsg = writable('');
export const appSettings = writable(null);
export const logText = writable('');
export const logAt = writable(0);          // when the log was last read, so the page can say how old it is
export const historyEvents = writable([]);
export const statusError = writable(false); // "panel unavailable"

// memory verdicts of the two launch views; the last verdict being "risk" makes
// Start ask first.
export const verdictAdv = writable({ verdict: '', message: 'Checking memory…' });
export const verdictSimple = writable({ verdict: '', message: 'Checking whether there is enough memory…' });
export const simpleRisk = writable(false);

// fields of the Settings launch panel (the old #launch selects and options)
export const adv = writable({
  preset: '', engine: '', model: '', ctx: '', prefill: '',
  apc: true, apcmem: 6, kvbits: '4',
});
export const ctxAdviced = writable(false); // context advice keeps the short cache limit until the user handled it

// fields of the Simple view (the old #s-* controls)
export const simp = writable({ purpose: 'agent', model: '', preset: 'chat', mode: '' });
export const simpleModes = writable([]); // sampling modes of the selected model

// messages that several actions write through
export const actMsg = writable('');                 // Settings launch: what the last action did
export const dlStateMsg = writable('');             // Settings: state of the model download
export const simpleModelMsg = writable('');         // Simple step 2 text (downloads and errors)
export const simpleEngineMsg = writable('');        // Simple step 1 text
export const ocMsg = writable('');                  // opencode sync result
export const hfMsg = writable('');                  // add-a-model result
export const folderMsg = writable('');              // model folders result
export const settingsMsg = writable('');            // settings save result
export const chatBusy = writable(false);
export const lastAnswer = writable('');
export const cancelVisible = writable(false);       // Cancel download button in Simple
export const recommendedKey = writable(null);
export const recommendText = writable('');
export const recommendButton = writable(false);
export const jobPanel = writable(null);             // { id, label, log, running } while a job is watched
export const folders = writable({ dirs: [], found: [] });
export const userModels = writable([]);

// ---- option builders (the old fillModels / fillCtx / fillPrefill / fillModes) ----
// Downloaded models first, with the state in the label so a closed field and an open list both say it.
const modelOptionsFrom = (entries) => entries
  .sort(([, a], [, b]) => Number(!!b.exists) - Number(!!a.exists))
  .map(([value, info]) => ({
    value,
    label: `${info.label} — ${info.exists ? 'downloaded' : 'not downloaded'}`,
    downloaded: !!info.exists,
  }));

// The model to select when the list opens: keep the saved one when it is on disk, otherwise pick
// the first downloaded one, and only fall back to the saved/first entry when nothing is downloaded.
function preferredModel(options, wanted, c) {
  const saved = options.find((o) => o.value === wanted);
  if (saved && c.models[wanted] && c.models[wanted].exists) return wanted;
  const downloaded = options.find((o) => c.models[o.value] && c.models[o.value].exists);
  if (downloaded) return downloaded.value;
  if (saved) return wanted;
  return options[0] ? options[0].value : '';
}

export const modelsForEngine = (c, engineKey) => {
  if (!c) return [];
  return modelOptionsFrom(Object.entries(c.models)
    .filter(([, info]) => (info.engines || [info.engine]).includes(engineKey)));
};

export const engineOptions = (c) => {
  if (!c) return [];
  return Object.entries(c.engines)
    .map(([k, e]) => ({ value: k, label: e.label + (e.binary_ok ? '' : ' (not installed)') }));
};

// Context choices come from the engine for servers that expose a list, or from the model's
// measured profile when the engine manages context itself (Qwen 4 on oMLX).
export function contextChoices(c, engineKey, modelKey) {
  const e = c && c.engines ? c.engines[engineKey] : null;
  if (e && (e.ctx_choices || []).length) return e.ctx_choices;
  const m = c && c.models ? c.models[modelKey] : null;
  return (m && m.ctx_choices) || [];
}

// The modes the old panel offered: the presets only. With nothing running, the first one is selected.
export const presetOptions = (c) => (c ? Object.entries(c.presets).map(([k, p]) => ({ value: k, label: p.label })) : []);

export const simpleModelOptions = (c) => {
  if (!c) return [];
  return modelOptionsFrom(Object.entries(c.models)
    .filter(([, info]) => info.simple || info.exists));
};

// Simple modes are presets, but only the ones whose context length the chosen model can actually
// start with (a Strata launch profile fixes its context, so the generic 32k/128k presets do not apply).
export function compatibleSimplePresets(c, modelKey) {
  if (!c || !c.models || !c.models[modelKey]) return [];
  const info = c.models[modelKey];
  const choices = contextChoices(c, info.engine, modelKey).map(Number);
  return Object.entries(SIMPLE_PRESETS)
    .filter(([k]) => c.presets && c.presets[k])
    .filter(([k]) => !choices.length || choices.includes(Number(c.presets[k].ctx)));
}

function preferredSimplePreset(c, modelKey, wanted) {
  const options = compatibleSimplePresets(c, modelKey);
  if (wanted && options.some(([k]) => k === wanted)) return wanted;
  if (options.some(([k]) => k === 'chat')) return 'chat';
  return options.length ? options[0][0] : '';
}

export const purposeOptions = Object.entries({
  agent: 'Agentic coding (uses tools)',
  chat: 'Chat',
  quick: 'Quick answers',
}).map(([value, label]) => ({ value, label }));

// Sampling modes of the selected model; hidden when the model has none.
export function refreshSimpleModes(resetToDefault) {
  const c = get(catalog);
  const s = get(simp);
  const info = c && c.models[s.model];
  const modes = (info && info.modes) || [];
  const keep = s.mode;
  simpleModes.set(modes.map((m) => ({ value: m.key, label: m.label })));
  const keepable = !resetToDefault && modes.some((m) => m.key === keep);
  simp.update((v) => ({
    ...v,
    mode: keepable && keep ? keep : ((info && info.default_mode) || (modes[0] ? modes[0].key : '')),
  }));
}

// ---- catalog ----
function initFromCatalog(c) {
  const d = c.default || {};
  // If the default model is not on disk, open the first engine/model that is downloaded.
  const savedModel = c.models[d.model];
  const downloadedEntry = Object.entries(c.models).find(([, info]) => info.exists);
  const engineKey = savedModel && savedModel.exists
    ? savedModel.engine
    : (downloadedEntry && c.engines[downloadedEntry[1].engine] ? downloadedEntry[1].engine
      : ((savedModel || {}).engine || Object.keys(c.engines)[0]));
  const engineModels = modelsForEngine(c, engineKey);
  const e = c.engines[engineKey];
  const chosenModel = preferredModel(engineModels, d.model, c);
  const choices = contextChoices(c, engineKey, chosenModel);
  adv.update((v) => ({
    ...v,
    preset: '',
    engine: engineKey,
    model: chosenModel,
    ctx: choices.includes(d.ctx) ? String(d.ctx) : (choices.length ? String(choices[0]) : ''),
    prefill: (e.prefill_choices || []).includes(d.prefill) ? String(d.prefill) : (e.prefill_choices && e.prefill_choices.length ? String(e.prefill_choices[0]) : ''),
    apc: d.apc !== false,
    apcmem: d.apc_mem_gb || 6,
    ctxTouched: false,
  }));
  const opts = simpleModelOptions(c);
  const simpleModel = preferredModel(opts, d.model, c);
  simp.update((v) => ({ ...v, model: simpleModel, preset: preferredSimplePreset(c, simpleModel, 'chat') }));
  refreshSimpleModes();
  refreshPreflight();
  refreshCtxAdvice();
}

let catalogStarted = false;
export async function ensureCatalog() {
  if (catalogStarted) return;
  catalogStarted = true;
  try {
    const c = await getCatalog();
    catalog.set(c);
    initFromCatalog(c);
  } catch (e) {
    catalogStarted = false;
  }
}

// ---- context advice ----
// The engine and, for MLX, the KV compression choice are part of the memory estimate.
export function kvQuery() {
  const a = get(adv);
  return `${a.engine ? `&engine=${encodeURIComponent(a.engine)}` : ''}${a.kvbits && a.engine === 'mlx' ? `&kv_bits=${a.kvbits}` : ''}`;
}

// Context advice from this Mac's total memory. Until the user picks a context,
// the field follows the advice.
export async function refreshCtxAdvice() {
  const a = get(adv);
  const key = a.model;
  const c = get(catalog);
  if (!key || !c || !c.models[key]) { ctxAdviced.set(''); return; }
  if (!contextChoices(c, a.engine, key).length) { ctxAdviced.set(''); return; }
  const result = await getContextAdvice(key, kvQuery());
  const mlxNote = a.engine === 'mlx' && result && result.ok
    ? ` Reading step ${result.prefill}, prefix cache ${result.apc_mem_gb} GB.` : '';
  const text = !result || !result.ok ? (result && result.message) || '' : result.message + mlxNote;
  ctxAdviced.set(text);
  if (!a.ctxTouched && result && result.ok && result.ctx) {
    adv.update((v) => ({ ...v, ctx: String(result.ctx) }));
    refreshPreflight();
  }
}

// ---- memory check ----
let preflightTimer = null;
export function refreshPreflight() {
  clearTimeout(preflightTimer);
  return new Promise((resolve) => {
    preflightTimer = setTimeout(() => { Promise.resolve(doPreflight()).then(resolve, resolve); }, 200);
  });
}

async function doPreflight() {
  const c = get(catalog);
  const a = get(adv);
  if (a.model && a.ctx) {
    const v = await getPreflight(`model=${encodeURIComponent(a.model)}&ctx=${a.ctx}${kvQuery()}`);
    verdictAdv.set({
      verdict: v.verdict || '',
      message: v.verdict === 'unknown' ? (v.message || 'Memory check is not available') : v.message,
    });
  }
  const s = get(simp);
  const compatible = compatibleSimplePresets(c, s.model);
  const presetKey = compatible.some(([k]) => k === s.preset) ? s.preset : '';
  const info = c && c.models ? c.models[s.model] : null;
  const choices = contextChoices(c, info && info.engine, s.model);
  const ctxSimple = presetKey && c.presets[presetKey] ? c.presets[presetKey].ctx : (choices.length ? choices[0] : 32768);
  if (s.model) {
    const v = await getPreflight(`model=${encodeURIComponent(s.model)}&ctx=${ctxSimple}`);
    // The panel's own sentence carries the numbers, so it is the one shown; the only thing added
    // here is the next step that is actually open to this person - and Chat is offered only when
    // Chat is not the mode already chosen.
    const said = v.message || '';
    const chatCtx = compatible.some(([k]) => k === 'chat') ? c.presets.chat.ctx : null;
    const smaller = chatCtx != null && s.preset !== 'chat' && ctxSimple > chatCtx;
    // The panel's sentence already says what to do with a risk; only the smaller-mode hint is new.
    const next = smaller ? ' The Chat mode keeps less text and fits more easily.' : '';
    const advice = {
      ok: { tone: 'success', message: said || 'There is enough memory.' },
      tight: { tone: 'warning', message: (said || 'Memory is tight.') + ' Close large apps such as a browser with many tabs.' },
      risk: { tone: 'danger', message: (said || 'There may not be enough memory.') + next },
    }[v.verdict] || { tone: 'neutral', message: said || 'Memory check is not available.' };
    verdictSimple.set({ verdict: v.verdict || '', message: advice.message, tone: advice.tone });
    simpleRisk.set(v.verdict === 'risk');
  }
}

// ---- field handlers of the Settings launch panel ----
// What was chosen for each program, so switching back and forth does not throw work away: the four
// fields one program does not have (prefix cache, its limit, the compressed memory) belong to the
// program that has them, and each program keeps its own conversation length.
const perEngine = {};

export function setAdvEngine(key) {
  const c = get(catalog);
  const e = c.engines[key];
  const models = modelsForEngine(c, key);
  const first = (list) => String(list && list.length ? list[0] : '');
  adv.update((v) => {
    // Remember where we were before leaving this program.
    if (v.engine && v.engine !== key) perEngine[v.engine] = { ...v };
    const kept = perEngine[key];
    const keepModel = models.some((o) => o.value === v.model) ? v.model
      : (kept && models.some((o) => o.value === kept.model) ? kept.model : (models[0] ? models[0].value : ''));
    const choices = contextChoices(c, key, keepModel).map(String);
    const keepCtx = choices.includes(String(v.ctx)) && String(v.ctx) !== '' ? v.ctx
      : (kept && choices.includes(String(kept.ctx)) && String(kept.ctx) !== '' ? kept.ctx
        : (choices.length ? choices[0] : ''));
    const prefillOk = (e.prefill_choices || []).map(String).includes(String(v.prefill)) && String(v.prefill) !== '';
    const keepPrefill = prefillOk ? v.prefill
      : (kept && (e.prefill_choices || []).map(String).includes(String(kept.prefill)) ? kept.prefill : first(e.prefill_choices));
    const cache = kept && e.key === 'mlx'
      ? { apc: kept.apc, apcmem: kept.apcmem, kvbits: kept.kvbits }
      : { apc: v.apc, apcmem: v.apcmem, kvbits: v.kvbits };
    return { ...v, engine: key, model: keepModel, ctx: keepCtx, prefill: keepPrefill,
      ctxTouched: kept ? !!kept.ctxTouched : false, ...cache };
  });
  refreshPreflight();
  refreshCtxAdvice();
}

export function setAdvModel(key) {
  // ctxTouched = false: until the user picks a context, the field follows the advice.
  adv.update((v) => ({ ...v, model: key, ctxTouched: false }));
  refreshCtxAdvice();
  refreshPreflight();
}

export function setAdvCtx(value) {
  adv.update((v) => ({ ...v, ctx: value, ctxTouched: true }));
  refreshPreflight();
}

export function patchAdv(patch, recheck = true) {
  adv.update((v) => ({ ...v, ...patch }));
  if (recheck) refreshPreflight();
}

export function applyPreset(key) {
  const c = get(catalog);
  const p = c && c.presets[key];
  if (!p) { adv.update((v) => ({ ...v, preset: key })); return; }
  const engineKey = p.engine && c.engines[p.engine] ? p.engine : (c.engines[p.engine] ? p.engine : '');
  if (!engineKey) return;  // the preset names an engine this build does not have: nothing to apply
  adv.update((v) => {
    const e = c.engines[engineKey];
    const first = (list) => String(list && list.length ? list[0] : '');
    const models = modelsForEngine(c, engineKey);
    const model = models.some((o) => o.value === p.model) ? p.model : (models[0] ? models[0].value : '');
    const choices = contextChoices(c, engineKey, model);
    return {
      ...v,
      preset: key,
      engine: engineKey,
      model,
      ctx: choices.includes(p.ctx) ? String(p.ctx) : (choices.length ? String(choices[0]) : ''),
      prefill: (e.prefill_choices || []).includes(p.prefill) ? String(p.prefill) : first(e.prefill_choices),
      apc: p.apc !== false,
      apcmem: p.apc_mem_gb || v.apcmem,
      ctxTouched: true,
    };
  });
  refreshCtxAdvice();
  refreshPreflight();
}

// ---- field handlers of the Simple view ----
export function setSimpleModel(key) {
  const c = get(catalog);
  simp.update((v) => ({ ...v, model: key, preset: preferredSimplePreset(c, key, v.preset) }));
  refreshSimpleModes(true); // onchange with reset: modes fall back to the model's default
  refreshPreflight();
  cancelVisible.set(false);
}

export function setSimplePreset(key) {
  simp.update((v) => ({ ...v, preset: key }));
  return refreshPreflight();
}

export function setSimpleMode(key) { simp.update((v) => ({ ...v, mode: key })); }
export function setSimplePurpose(purpose) { refreshRecommend(purpose); }

// ---- the recommended model for this Mac ----
export async function refreshRecommend(purpose) {
  const r = await getRecommend(purpose);
  recommendedKey.set(r.ok ? r.key : null);
  recommendText.set(r.ok ? `Recommended: ${r.label}. ${r.reason}` : (r.message || 'No recommendation.'));
  const simpV = get(simp);
  recommendButton.set(!!r.ok && r.key !== simpV.model);
}

export function useRecommendedModel() {
  const key = get(recommendedKey);
  if (!key) return;
  setSimpleModel(key);
}

// ---- downloads ----
export async function startModelDownload(key) {
  const c = get(catalog);
  const info = c.models[key];
  if (!info) return;
  const size = (info.simple || {}).size || '';
  const yes = await confirmBox(`Download "${info.label}"${size ? ' (' + size + ')' : ''}? It can take 10 to 40 minutes. You can close this window; the download continues.`,
    { ok: 'Download', cancel: 'Not now' });
  if (!yes) return;
  const r = await startDownload(key);
  if (!r.ok) { flashMsg(simpleModelMsg, friendly(r.error)); dlStateMsg.set(friendly(r.error)); return; }
  dlStateMsg.set('Downloading…');
  cancelVisible.set(true);
  pollDownload(key);
}

export async function cancelModelDownload() {
  // The download that is running, not the model in the list: the list can move on while a download
  // continues, and the cancel button then looked like it belonged to another model.
  const key = get(downloadKey) || get(simp).model;
  await cancelDownload(key);
}

// The model whose download the page is watching, so Cancel stops that one.
export const downloadKey = writable('');

function pollDownload(key) {
  downloadKey.set(key);
  let failures = 0;
  const timer = setInterval(async () => {
    let d;
    try {
      d = await getDownloadState(key);
    } catch (e) {
      d = { ok: false };
    }
    if (!d || d.ok === false) {
      failures += 1;
      if (failures >= 5) {
        clearInterval(timer);
        downloadKey.set('');
        dlStateMsg.set('The panel is not answering, so the download cannot be followed. Check that it is running.');
      }
      return;
    }
    failures = 0;
    const pct = d.percent == null ? '' : ` ${d.percent}%`;
    cancelVisible.set(d.state === 'running');
    if (d.state === 'cancelled') {
      clearInterval(timer);
      downloadKey.set('');
      simpleModelMsg.set('Download cancelled. The files so far are kept; the next download continues from there.');
      dlStateMsg.set('');
    } else if (d.state === 'running') {
      dlStateMsg.set('Downloading…' + pct);
      simpleModelMsg.set('Downloading…' + pct + '. You can do other things meanwhile.');
    } else if (d.state === 'done') {
      clearInterval(timer);
      downloadKey.set('');
      dlStateMsg.set('Done. The model is on disk.');
      simpleModelMsg.set('The model is downloaded.');
      catalog.set(await getCatalog());
      refreshStatus();
    } else if (d.state === 'error') {
      clearInterval(timer);
      downloadKey.set('');
      simpleModelMsg.set(d.error || 'The download was interrupted. Click “Download model” again.');
      dlStateMsg.set('');
    }
  }, 2000);
  return timer;
}

// ---- install the engine from the Simple view ----
export async function installEngineForSimple() {
  const c = get(catalog);
  const s = get(simp);
  const key = c.models[s.model].engine;
  const label = c.engines[key].label;
  const yes = await confirmBox(`Install "${label}"? It takes about 2 GB and 3–5 minutes. You can close this window; the install continues.`,
    { ok: 'Install', cancel: 'Not now' });
  if (!yes) return;
  const r = await installComponent(`engine:${key}`);
  if (!r.ok) { flashMsg(simpleEngineMsg, friendly(r.error)); return; }
  watchJob(r.job, label);
  loadComponents();
}

// ---- start and stop ----
export async function startAdvanced() {
  const a = get(adv);
  if (get(verdictAdv).verdict === 'risk') {
    const yes = await confirmBox('This model may not fit in memory. Starting it can slow the Mac down a lot or fail. Start anyway?',
    { ok: 'Start anyway', cancel: 'Cancel' });
    if (!yes) return;
  }
  actMsg.set('Starting…');
  // The engine is part of the request: one model folder can run on more than one engine.
  const body = { model: a.model, engine: a.engine };
  if (a.ctx !== '') body.ctx = +a.ctx;
  if (a.engine === 'mlx') {
    body.prefill = +a.prefill;
    body.apc = a.apc;
    body.apc_mem_gb = +a.apcmem;
    if (a.kvbits) body.kv_bits = +a.kvbits;
  }
  const r = await startEngine(body);
  actMsg.set(r.ok ? 'The assistant is starting. The model loads in 1–2 minutes.' : friendly(r.error));
  refreshStatus();
}

export async function startSimple() {
  const s = get(simp);
  if (get(simpleRisk)) {
    const yes = await confirmBox('This model may not fit in memory. Starting it can slow the Mac down a lot or fail. Start anyway?',
    { ok: 'Start anyway', cancel: 'Cancel' });
    if (!yes) return;
  }
  const before = get(status);
  const switching = !!(before && before.running);
  say(switching ? 'Switching…' : 'Starting…');
  if (switching) {
    const stopped = await stopEngine();
    if (!stopped.ok) {
      say(friendly(stopped.error || 'Could not stop the running model.'), 10000);
      refreshStatus();
      return;
    }
  }
  const c = get(catalog);
  const body = { model: s.model };
  if (compatibleSimplePresets(c, s.model).some(([k]) => k === s.preset)) {
    body.preset = s.preset;
  } else {
    const info = c && c.models ? c.models[s.model] : null;
    const choices = contextChoices(c, info && info.engine, s.model);
    if (choices.length) body.ctx = choices[0];
  }
  const r = await startEngine(body);
  say(r.ok ? (switching ? 'Switching the assistant. This takes about a minute.' : 'The assistant is starting. This takes about a minute.') : friendly(r.error), 10000);
  refreshStatus();
}

export async function stopEngineAction() {
  const r = await stopEngine();
  actMsg.set(r.ok ? 'Stopped.' : 'Could not stop. Check the log.');
  say(r.ok ? 'The assistant is stopped.' : 'Could not stop. Check the program log.');
  refreshStatus();
}

// Quick actions of the top-bar running control: stop, or switch to a downloaded model.
export async function quickStopModel() {
  const r = await stopEngine();
  if (!r.ok) toast({ description: friendly(r.error || 'Could not stop the running model.'), tone: 'danger' });
  else toast({ description: 'The assistant is stopped.' });
  refreshStatus();
  return !!(r && r.ok);
}

export async function quickStartModel(key) {
  const c = get(catalog);
  const info = c && c.models ? c.models[key] : null;
  if (!info) return false;
  const current = get(status);
  if (current && current.running) {
    const stopped = await stopEngine();
    if (!stopped.ok) {
      toast({ description: friendly(stopped.error || 'Could not stop the running model.'), tone: 'danger' });
      refreshStatus();
      return false;
    }
  }
  const engineKey = info.engine;
  const choices = contextChoices(c, engineKey, key).map(Number);
  const a = get(adv);
  let ctx = null;
  if (a.model === key && a.engine === engineKey && a.ctx !== '' && choices.includes(+a.ctx)) ctx = +a.ctx;
  else if (choices.length) {
    const preferred = Number((c.default || {}).ctx);
    ctx = choices.includes(preferred) ? preferred : choices[0];
  }
  const body = { model: key, engine: engineKey };
  if (ctx != null) body.ctx = ctx;
  const r = await startEngine(body);
  if (!r.ok) {
    toast({ description: friendly(r.error), tone: 'danger' });
    refreshStatus();
    return false;
  }
  toast({ description: `Starting ${info.label}…` });
  refreshStatus();
  return true;
}

export async function clearCacheAction() {
  const r = await clearCache();
  actMsg.set(r.ok ? 'Cache cleared.' : friendly(r.error));
  refreshStatus();
}

export async function syncOpencodeAction() {
  const a = get(adv);
  const r = await syncOpencode({ ctx: Number(a.ctx) || undefined });
  ocMsg.set(r.ok
    ? `opencode settings updated: ${r.models} models, context ${Number(r.context).toLocaleString('en-US')}. A backup was created.` + (r.note ? ' ' + r.note : '')
    : r.error);
}

// ---- chat (both views) ----
// Transient message in step 3: shown for a moment, then the state takes over.
export const runTransient = writable({ text: '', until: 0 });
let transientTimer = null;
function say(text, ms = 8000) {
  runTransient.set({ text, until: Date.now() + ms });
  clearTimeout(transientTimer);
  transientTimer = setTimeout(() => runTransient.set({ text: '', until: 0 }), ms);
}

// A message that the next state render would overwrite in the old panel; here
// it clears itself after a short moment.
function flashMsg(store, text, ms = 8000) {
  store.set(text);
  clearTimeout(store.__timer);
  store.__timer = setTimeout(() => store.set(''), ms);
}

// The chat request itself; the views render whatever comes back.
export async function sendChatAction(prompt, maxTokens, mode) {
  chatBusy.set(true);
  const r = await sendChat({ prompt, max_tokens: maxTokens, mode: mode || null });
  chatBusy.set(false);
  if (r.ok) lastAnswer.set(r.answer);
  refreshStatus();
  refreshHistory();
  return r;
}

export async function copyAnswer() {
  try {
    await navigator.clipboard.writeText(get(lastAnswer));
    simpleChatStat.set('Answer copied. Paste it into Word or Pages.');
  } catch (e) {
    simpleChatStat.set('Could not copy. Select the answer with the mouse and press Command+C.');
  }
}

export const simpleChatStat = writable('');

// ---- status, log, history ----
function matchingPresetKey(c, s) {
  if (!c || !s || !s.running || !s.opts) return '';
  const compatible = compatibleSimplePresets(c, s.model);
  return (Object.entries(c.presets).find(([k, p]) => p.ctx === s.opts.ctx
    && (p.model === s.model || compatible.some(([ck]) => ck === k))) || [''])[0];
}

export function runningLabel(s) {
  // Which mode is running: find the preset with the same model or a Simple-compatible context length.
  const c = get(catalog);
  if (!s.running || !c) return '';
  const names = { chat: 'Chat', coding: 'Coding', long: 'Long context' };
  const hit = matchingPresetKey(c, s);
  const mode = hit ? (names[hit] || c.presets[hit].label) : 'Custom settings';
  return `${mode}, ${s.model_label || s.model}`;
}

let lastSyncedRun = null;
function syncRunningMode(s) {
  // The mode field shows the running mode whenever it changes.
  const c = get(catalog);
  const runKey = matchingPresetKey(c, s);
  if (runKey !== lastSyncedRun) {
    lastSyncedRun = runKey;
    if (runKey) {
      adv.update((v) => ({ ...v, preset: runKey }));
      // Step 3 shows the same mode as the header, so a beginner never sees
      // "Chat" while Coding runs.
      if (SIMPLE_PRESETS[runKey] && compatibleSimplePresets(c, s.model).some(([k]) => k === runKey)) {
        simp.update((v) => ({ ...v, preset: runKey }));
      }
    }
  }
  return runKey;
}

export async function refreshStatus() {
  try {
    const s = await getStatus();
    statusError.set(false);
    status.set(s);
    // Every poll is a point on the trend: the memory of the Mac has one whether an engine runs or
    // not, and the program's own figure is empty while it is stopped, so two runs never join.
    recordSample(s);
    if (!get(catalog)) await ensureCatalog();
    syncRunningMode(s);
  } catch (e) {
    statusError.set(true);
  }
}

export function deriveStatusRows(s, c = get(catalog)) {
  return [
    ['Program', s.running && c && c.engines[s.engine] ? c.engines[s.engine].label : '—'],
    ['Model', s.model_label || '—'],
    ['Process ID', fmt(s.pid)],
    ['Used by the program', fmt(s.rss_gib, ' GiB')],
    ['Conversation length', s.opts ? Number(s.opts.ctx).toLocaleString('en-US') : '—'],
    ['Automatic restarts (10 min)', fmt(s.restarts_recent)],
    ['Running for', uptime(s.uptime_s)],
    ['Last answer', lastAnswerText(s.last_answer)],
    ['Port', c ? c.port : '—'],
  ];
}

function uptime(seconds) {
  if (seconds == null) return '—';
  const m = Math.floor(seconds / 60);
  if (m < 1) return `${Math.round(seconds)} s`;
  if (m < 60) return `${m} min`;
  const h = Math.floor(m / 60);
  return `${h} h ${m % 60} min`;
}

function lastAnswerText(info) {
  if (!info) return '—';
  const speed = info.tok_s == null ? '' : `, ${info.tok_s} tokens per second`;
  return `${info.completion_tokens} tokens in ${info.seconds} s at ${info.at}${speed}`;
}

export function deriveMemoryRows(s) {
  const m = s.memory || {};
  // A missing field shows "—", not NaN.
  const both = (x, y) => (x == null || y == null ? null : x + y);
  return [
    ['Free now', gib(m.free_gib)],
    ['Available including cache (free + inactive)', gib(both(m.free_gib, m.inactive_gib))],
    ['Active', gib(m.active_gib)],
    ['Inactive (system cache)', gib(m.inactive_gib)],
    ['Wired (system)', gib(m.wired_gib)],
    ['Compressed', gib(m.compressor_gib)],
    ['Swap (disk used as memory)', m.swap_used_gib == null ? '—' : `${m.swap_used_gib} of ${m.swap_total_gib} GiB`],
  ];
}

export async function refreshLog() {
  try {
    const { log } = await getLog();
    logText.set(log);
    logAt.set(Date.now());
  } catch (e) {}
}

export async function refreshHistory() {
  try {
    const { events } = await getHistory();
    historyEvents.set(events.slice(0, 40));
  } catch (e) {}
}

export const historyNames = {
  start: 'Start', stop: 'Stop', crash: 'Crash', restart: 'Automatic restart',
  gave_up: 'Restarts exhausted', chat: 'Question', cache_cleared: 'Cache cleared', watchdog_error: 'Watchdog error',
};

// ---- components ----
export async function loadComponents() {
  loadFolders();
  try {
    const { items, brew } = await getComponents();
    comps.set(items);
    brewMissing.set(!!(brew && brew.missing));
  } catch (e) {
    return;
  }
  // reveal a job that started elsewhere (a fresh install, a download)
  const running = get(comps).find((c) => c.job && c.job.state === 'running');
  const watched = get(jobPanel);
  if (running && (!watched || watched.id !== running.job.id)) watchJob(running.job.id, running.label);
}

export async function componentAction(act, id, label) {
  if (act === 'uninstall') {
    const yes = await confirmBox(`Remove "${label}"? Its files will be deleted. You can install it again later.`,
    { ok: 'Remove', cancel: 'Keep it' });
    if (!yes) return null;
    const r = await uninstallComponent(id);
    if (!r.ok) { toast({ description: friendly(r.error), tone: 'danger' }); return null; }
    watchJob(r.job, label);
  } else {
    const r = await installComponent(id);
    if (!r.ok) { toast({ description: friendly(r.error), tone: 'danger' }); return null; }
    if (r.job) watchJob(r.job, label);
    else toast({ description: 'The model download has started. Progress is shown in its row.' });
  }
  loadComponents();
  return true;
}

export async function cancelWatchedJob() {
  const watched = get(jobPanel);
  if (watched) await cancelJob(watched.id);
}

// One watcher for one job, exactly as the old panel kept.
let jobWatchTimer = null;
let jobWatchId = null;

export function watchJob(jobId, label) {
  if (jobWatchTimer) clearInterval(jobWatchTimer);
  jobWatchId = jobId;
  jobPanel.set({ id: jobId, label: label || '', log: '', running: true });
  const tick = async () => {
    const j = await getJob(jobId);
    if (!j || j.ok === false || j.detail) {
      // The panel was restarted and the job with it: keeping the block would poll a 404 for ever.
      clearInterval(jobWatchTimer);
      jobWatchTimer = null;
      jobWatchId = null;
      jobPanel.set(null);
      return;
    }
    jobPanel.update((p) => (p && p.id === jobId ? { ...p, log: j.log, running: j.state === 'running' } : p));
    if (j.state !== 'running' && jobWatchId === jobId) {
      clearInterval(jobWatchTimer);
      jobWatchTimer = null;
      jobWatchId = null;
      jobPanel.set(null);
      loadComponents();
      refreshStatus();
    }
  };
  jobWatchTimer = setInterval(tick, 2000);
  tick();
}

// ---- model folders ----
export async function loadFolders() {
  try {
    const d = await getModelDirs();
    folders.set({ dirs: d.dirs || [], found: d.found || [] });
  } catch (e) {}
}

// One path or several: a folder with models, a drive, or a single model folder - the search stops
// at the first model it meets, so a single model folder adds exactly that model.
export async function addFolder(text) {
  const paths = String(text).split(/[\n;]/).map((p) => p.trim()).filter(Boolean);
  if (!paths.length) { folderMsg.set('Paste the path to a folder.'); return false; }
  const r = await addModelDir(paths);
  if (!r.ok) { folderMsg.set(r.error); return false; }
  const added = (r.added || []).length;
  const found = r.found ? `Models found: ${r.found}.` : 'No models in these folders yet.';
  folderMsg.set(added > 1 ? `Added ${added} folders. ${found}` : found);
  if (r.note) folderMsg.set(`${added > 1 ? `Added ${added} folders. ` : ''}${found} Not added: ${r.note}`);
  await afterFolderChange();
  return true;
}

// ---- memory -----------------------------------------------------------------------------------
export const memMsg = writable('');

export async function freeMemoryAction() {
  const yes = await confirmBox(
    'macOS will ask for your password: handing memory back needs it. The command that runs is purge, which empties the cache the system keeps. Swap on disk is not cleared by this - only a restart clears it. Continue?');
  if (!yes) return;
  memMsg.set('Asking macOS…');
  const r = await freeMemory();
  memMsg.set(r.ok ? 'Memory freed. The figures below are already the new ones.' : friendly(r.error));
  refreshStatus();
}

// ---- Homebrew ---------------------------------------------------------------------------------
// Homebrew's own installer is the one step the panel cannot do quietly: it asks for a password and
// it copies files into the system. The button opens Terminal on that installer and stops there.
export async function installHomebrewAction() {
  const yes = await confirmBox(
    'Terminal will open with Homebrew\'s own installer from brew.sh. Homebrew asks for your password there and takes a few minutes. Start engines only after it finishes. Continue?');
  if (!yes) return;
  brewMsg.set('Opening Terminal…');
  const r = await installHomebrew();
  brewMsg.set(r.ok
    ? 'Terminal is open with Homebrew\'s installer. When it finishes, this page notices by itself: the note above disappears.'
    : friendly(r.error));
  loadComponents();
}

export async function removeFolder(path) {
  const r = await removeModelDir(path);
  folderMsg.set('Folder removed from the list. Models found: ' + r.found + '.');
  await afterFolderChange();
}

async function afterFolderChange() {
  catalog.set(await getCatalog());
  // as in app.js: the simple model list drops models that are gone
  const c = get(catalog);
  const s = get(simp);
  const opts = simpleModelOptions(c);
  const model = opts.some((o) => o.value === s.model) ? s.model : (opts[0] ? opts[0].value : '');
  simp.update((v) => ({ ...v, model }));
  refreshSimpleModes();
  loadFolders();
  loadComponents();
  refreshStatus();
}

// ---- models added from Hugging Face ----
export async function loadUserModels() {
  try {
    const { models } = await getUserModels();
    userModels.set(models);
  } catch (e) {}
}

export async function addHfModel(repo) {
  const clean = repo.trim();
  if (!clean) return;
  hfMsg.set('Checking the repository on Hugging Face…');
  const r = await addUserModel(clean);
  if (!r.ok) { hfMsg.set(r.error); return false; }
  hfMsg.set(`Added ${r.label} (${r.engine}, about ${r.size_gib} GiB). Press Install in the list above to download it.`);
  catalog.set(await getCatalog());
  loadComponents();
  loadUserModels();
  return true;
}

export async function removeHfModel(key) {
  const r = await removeUserModel(key);
  if (!r.ok) { hfMsg.set(r.error); return; }
  catalog.set(await getCatalog());
  loadComponents();
  loadUserModels();
}

// ---- general settings ----
export async function loadSettings() {
  try {
    const s = await getSettings();
    appSettings.set(s);
    try { localStorage.setItem('start_view', s.start_view); } catch (e) {}
    // This address has no theme of its own yet (a new port after a restart): take the panel's.
    if (s.theme && !localStorage.getItem('theme')) applyTheme(s.theme, false);
    // In the window the login item belongs to the application, not to a launchd agent.
    if (s.in_window && window.desktop?.getLogin) {
      const login = await window.desktop.getLogin();
      appSettings.update((v) => ({ ...v, autostart: !!login.openAtLogin, login_available: !!login.available }));
    }
  } catch (e) {}
}

export async function saveSettingsFrom(body) {
  const prev = get(appSettings);
  // The application is what macOS starts at login, so the window sets that and the panel does not
  // write an agent of its own: an agent would start a second panel with its own model.
  let inWindow = false;
  if (prev.in_window && window.desktop?.setLogin) {
    const login = await window.desktop.setLogin(!!body.autostart);
    inWindow = true;
    appSettings.update((v) => ({ ...v, autostart: !!login.openAtLogin, login_available: !!login.available }));
  }
  const r = await saveSettings(inWindow ? { ...body, autostart: undefined } : body);
  if (!r.ok) { settingsMsg.set(r.error); return false; }
  const changedAutostart = body.autostart !== !!prev.autostart;
  settingsMsg.set('Saved.' + (changedAutostart
    ? (inWindow
      ? (body.autostart ? ' The application opens at login from now on.' : ' The application no longer opens at login.')
      : ' The autostart change takes effect after the panel restarts.')
    : ''));
  await loadSettings();
  refreshStatus();
  return true;
}
