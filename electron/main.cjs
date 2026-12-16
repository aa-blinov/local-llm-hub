// The macOS window around the panel.
//
// It holds no interface of its own: it starts `python -m llm_hub` as a child process, tells it
// where to keep its files and which free port to listen on, waits until it answers, and gives
// the page the whole window. Everything the user sees is src/llm_hub/static/app.
//
// What the window does have is everything a Mac application is expected to have: a title bar
// drawn by the page with the system's traffic lights in it (titlebar.cjs), a menu bar and a Dock
// menu that speak the system's language (menu.cjs), a window that opens where it was left
// (window-state.cjs), an About panel, and a panel process that is restarted after the machine
// has slept instead of leaving the page talking to nothing.
const {
  app, BrowserWindow, Menu, Tray, dialog, ipcMain, nativeImage, nativeTheme, powerMonitor, screen, session, shell,
} = require('electron');
const { spawn } = require('node:child_process');
const fs = require('node:fs');
const net = require('node:net');
const os = require('node:os');
const path = require('node:path');

const { titleBarOptions } = require('./titlebar.cjs');
const { isPanelCrash } = require('./panel-exit.cjs');
const { buildDockMenu, buildMenuTemplate } = require('./menu.cjs');
const {
  DEFAULT_HEIGHT, DEFAULT_WIDTH, MIN_HEIGHT, MIN_WIDTH,
  boundsOnScreen, readWindowState, writeWindowState,
} = require('./window-state.cjs');
const { readInterpreter, writeInterpreter } = require('./interpreter.cjs');
const { isRunning } = require('./process-state.cjs');
const { splashOptions, splashPath } = require('./splash.cjs');
const {
  startingTrayState, trayMenuTemplate, trayState, trayTooltip,
} = require('./tray.cjs');

const APP_NAME = 'Local LLM Hub';
const APP_HOST = '127.0.0.1';
const APP_DATA_DIR = 'Local LLM Hub';
const READY_TIMEOUT_MS = 90000;
// The panel stops its engine first and waits up to 20 s for it, so the window gives it longer than
// that before insisting: a cut-off shutdown leaves a loaded model behind, in a session of its own.
const STOP_TIMEOUT_MS = 25000;
// Long enough for the network stack to come back after a wake, short enough not to feel stuck.
const RECOVERY_DELAY_MS = 2000;

// The two colours the page paints itself, from the kit's Gruvbox palette: the window shows them
// before the first paint, so opening it does not flash white, and behind the system's own moments.
const LIGHT_BACKGROUND = '#fbf1c7';
const DARK_BACKGROUND = '#282828';

// The window shows one local origin and nothing else.
const SECURE_WEB_PREFERENCES = Object.freeze({
  nodeIntegration: false,
  contextIsolation: true,
  sandbox: true,
});

// The page needs no permission but the clipboard: no camera, no microphone, no location.
const ALLOWED_PERMISSIONS = new Set(['clipboard-read', 'clipboard-sanitized-write']);

// The name the system shows: the Dock, the menu bar, the window title. A copy run from the
// repository would answer "Electron" without this line.
app.setName(APP_NAME);
// Chromium's own profile gets a folder of its own, so the panel's data folder holds only the
// panel's files: settings, logs, cache, installed programs. Both follow LLM_HUB_HOME.
app.setPath('userData', windowFolder());

let mainWindow = null;
let splashWindow = null;
let backend = null;
let backendPort = null;
let appOrigin = null;
let quitting = false;
// A page that keeps dying is not worth reloading twice: the second time the system asks.
let reloadsLeft = 1;
// The menu bar status item: its menu is rebuilt from the panel's own /api/status answers.
let tray = null;
let trayCatalog = null;
let trayCatalogAt = 0;
let trayCurrent = startingTrayState();
let trayRefreshTimer = null;
let trayRefreshing = null;

// MARK: - folders and interpreter

function expandHome(folder) {
  return folder.replace(/^~(?=$|\/)/, os.homedir());
}

/** Files the panel writes: settings, logs, cache, installed programs. */
function dataFolder() {
  if (process.env.LLM_HUB_HOME) return path.resolve(expandHome(process.env.LLM_HUB_HOME));
  return path.join(app.getPath('appData'), APP_DATA_DIR);
}

/** Files the window writes: the Chromium profile and where the window was left. */
function windowFolder() {
  return path.join(dataFolder(), 'window');
}

function logFile() {
  return path.join(dataFolder(), 'logs', 'panel.out');
}

/** The clone a `<clone>/.venv/bin/python` belongs to, when the panel's source is still beside it. */
function cloneSources(python) {
  const clone = path.dirname(path.dirname(path.dirname(python)));
  const marker = path.join(clone, 'src', 'llm_hub', '__init__.py');
  return fs.existsSync(marker) ? { PYTHONPATH: path.join(clone, 'src') } : {};
}

/**
 * The interpreter, in order: LLM_HUB_PYTHON, the one this window used last time, one shipped
 * inside the bundle, then the nearest clone's .venv - the only one that exists today.
 *
 * The second entry is what makes a build opened from Applications work: nothing sits above it to
 * walk up to, so the interpreter that answered once is written down and used again.
 */
function interpreter() {
  // A packaged build carries the panel's source in Contents/Resources, next to the registry it
  // ships. Anything that can run it is enough then: no clone is needed, only an interpreter.
  const packagedSources = path.join(process.resourcesPath, 'llm_hub', '__init__.py');
  const packaged = fs.existsSync(packagedSources) ? { PYTHONPATH: process.resourcesPath } : {};

  const chosen = process.env.LLM_HUB_PYTHON;
  if (chosen && fs.existsSync(chosen)) {
    writeInterpreter(windowFolder(), chosen);
    return { python: chosen, extraEnv: { ...packaged, ...cloneSources(chosen) } };
  }

  const remembered = readInterpreter(windowFolder());
  if (remembered) return { python: remembered, extraEnv: { ...packaged, ...cloneSources(remembered) } };

  const bundled = path.join(process.resourcesPath, 'python', 'bin', 'python3');
  if (fs.existsSync(bundled)) return { python: bundled, extraEnv: packaged };

  for (let folder = app.getAppPath(); ; folder = path.dirname(folder)) {
    const python = path.join(folder, '.venv', 'bin', 'python');
    const marker = path.join(folder, 'src', 'llm_hub', '__init__.py');
    if (fs.existsSync(python) && fs.existsSync(marker)) {
      // The clone's own source, and its engines next to it: the registry finds them there.
      writeInterpreter(windowFolder(), python);
      return { python, extraEnv: { PYTHONPATH: path.join(folder, 'src') } };
    }
    if (path.dirname(folder) === folder) break;
  }
  return null;
}

// MARK: - port and startup

function freePort() {
  return new Promise((resolve, reject) => {
    const server = net.createServer();
    server.once('error', reject);
    server.listen(0, APP_HOST, () => {
      const { port } = server.address();
      server.close(() => resolve(port));
    });
  });
}

/** Homebrew first: an app opened from Finder gets a bare PATH and the panel runs uv, git and cmake. */
function searchPath() {
  const current = process.env.PATH || '/usr/bin:/bin:/usr/sbin:/sbin';
  const known = new Set(current.split(':'));
  const extra = ['/opt/homebrew/bin', '/opt/homebrew/sbin', '/usr/local/bin']
    .filter((folder) => fs.existsSync(folder) && !known.has(folder));
  return [...extra, current].join(':');
}

function backendEnvironment(port) {
  return {
    ...process.env,
    LLM_HUB_HOME: dataFolder(),
    LLM_HUB_UI_PORT: String(port),
    // Opening a window shows the panel; the Start button stays the only thing that loads a model.
    LLM_HUB_AUTOSTART: process.env.LLM_HUB_AUTOSTART ?? '0',
    // The panel follows this window out, even when the window is killed instead of quit.
    LLM_HUB_PARENT_PID: String(process.pid),
    // Bytecode is cached in the data folder, never beside the code: the code of a packaged build lives
    // inside the signed bundle, and a file written there breaks the signature macOS checks at launch.
    PYTHONPYCACHEPREFIX: path.join(dataFolder(), 'cache', 'pycache'),
    PYTHONUNBUFFERED: '1',
    PATH: searchPath(),
  };
}

async function startBackend() {
  const found = interpreter();
  if (!found) {
    throw new Error('The Python environment for the panel was not found. Build it with uv in the repository, or set LLM_HUB_PYTHON.');
  }

  const folders = path.dirname(logFile());
  fs.mkdirSync(folders, { recursive: true });
  const log = fs.openSync(logFile(), 'a');

  const port = await freePort();
  const child = spawn(found.python, ['-m', 'llm_hub'], {
    cwd: dataFolder(),
    env: { ...backendEnvironment(port), ...found.extraEnv },
    stdio: ['ignore', log, log],
  });
  backend = child;
  child.on('exit', (code, signal) => {
    const wasCrash = isPanelCrash(child, backend, { quitting, stoppedOnPurpose: child.stoppedOnPurpose });
    if (backend === child) backend = null;
    if (wasCrash) handlePanelExit(code, signal);
  });
  backendPort = port;
  return port;
}

function logTail(lines = 40) {
  try {
    return fs.readFileSync(logFile(), 'utf8').split('\n').slice(-lines).join('\n').trim();
  } catch {
    return '';
  }
}

async function waitForPanel(port) {
  const deadline = Date.now() + READY_TIMEOUT_MS;
  const url = `http://${APP_HOST}:${port}/api/status`;
  while (Date.now() < deadline) {
    if (!isRunning(backend)) {
      throw new Error(`The panel stopped while starting (${backend?.signalCode || backend?.exitCode || 'unknown'}).`);
    }
    try {
      const response = await fetch(url, { signal: AbortSignal.timeout(2000) });
      if (response.ok) return;
    } catch {
      // Not up yet.
    }
    await new Promise((resolve) => setTimeout(resolve, 400));
  }
  throw new Error('The panel did not answer in time.');
}

function showPanel(port) {
  appOrigin = `http://${APP_HOST}:${port}`;
  if (mainWindow && !mainWindow.isDestroyed()) {
    mainWindow.loadURL(`${appOrigin}/`);
    return;
  }
  createWindow();
}

function createSplash() {
  if (splashWindow && !splashWindow.isDestroyed()) return;
  splashWindow = new BrowserWindow({
    ...splashOptions(screen.getPrimaryDisplay()),
    webPreferences: { ...SECURE_WEB_PREFERENCES },
  });
  splashWindow.once('ready-to-show', () => {
    if (splashWindow && !splashWindow.isDestroyed()) splashWindow.show();
  });
  splashWindow.on('closed', () => { splashWindow = null; });
  splashWindow.loadFile(splashPath());
}

function closeSplash() {
  const win = splashWindow;
  splashWindow = null;
  if (win && !win.isDestroyed()) win.close();
}

// MARK: - window

function firstBackground() {
  return nativeTheme.shouldUseDarkColors ? DARK_BACKGROUND : LIGHT_BACKGROUND;
}

function createWindow() {
  const saved = readWindowState(windowFolder());
  const bounds = saved && boundsOnScreen(saved, screen.getAllDisplays())
    ? { x: saved.x, y: saved.y, width: saved.width, height: saved.height }
    : { width: DEFAULT_WIDTH, height: DEFAULT_HEIGHT };
  // A width or a height without a position: the system places it, which is right for a first run.
  if (bounds.x === undefined) delete bounds.x;
  if (bounds.y === undefined) delete bounds.y;

  mainWindow = new BrowserWindow({
    ...bounds,
    minWidth: MIN_WIDTH, // the page's own narrow breakpoint
    minHeight: MIN_HEIGHT,
    title: APP_NAME,
    show: false,
    backgroundColor: firstBackground(),
    ...titleBarOptions(),
    webPreferences: {
      ...SECURE_WEB_PREFERENCES,
      preload: path.join(__dirname, 'preload.cjs'),
    },
  });

  mainWindow.once('ready-to-show', () => {
    mainWindow.show();
    closeSplash();
  });
  guardNavigation(mainWindow);
  watchRenderer(mainWindow);
  mainWindow.on('close', (event) => {
    if (!mainWindow || mainWindow.isDestroyed()) return;
    // The normal bounds, so a maximised or full-screen window comes back at its own size.
    writeWindowState(windowFolder(), mainWindow.getNormalBounds());
    if (!quitting) {
      // The red close button hides the window like the system's own menu bar apps: the panel and
      // its model keep running, and the menu bar item stays the way back in.
      event.preventDefault();
      mainWindow.hide();
    }
  });
  mainWindow.on('closed', () => { mainWindow = null; });
  mainWindow.loadURL(`${appOrigin}/`);
  reloadsLeft = 1;
}

/** The page belongs to 127.0.0.1. Anything else is a link out, and the default browser shows it. */
function guardNavigation(win) {
  const inside = (url) => url.startsWith(`${appOrigin}/`) || url.startsWith('devtools://');

  win.webContents.on('will-navigate', (event, url) => {
    if (inside(url)) return;
    event.preventDefault();
    shell.openExternal(url);
  });

  win.webContents.setWindowOpenHandler(({ url }) => {
    if (inside(url)) return { action: 'allow', overrideBrowserWindowOptions: { webPreferences: SECURE_WEB_PREFERENCES } };
    shell.openExternal(url);
    return { action: 'deny' };
  });

  // The page never hosts one: a webview would be a second origin inside the window.
  win.webContents.on('will-attach-webview', (event) => event.preventDefault());
}

/** A page that dies comes back once; after that the system asks, because something is wrong. */
function watchRenderer(win) {
  win.webContents.on('render-process-gone', (_event, details) => {
    if (quitting || win.isDestroyed()) return;
    if (reloadsLeft > 0) {
      reloadsLeft -= 1;
      setTimeout(() => { if (!win.isDestroyed()) win.reload(); }, 1000);
      return;
    }
    showFailure(`The panel's window stopped (${details.reason}). Reopen the application.`);
  });
}

function focusWindow() {
  if (!mainWindow || mainWindow.isDestroyed()) return;
  if (mainWindow.isMinimized()) mainWindow.restore();
  // Opening the application again, from the Dock or from Finder, must raise its window even when
  // another application is in front: without this the window stays where it was.
  app.focus({ steal: true });
  mainWindow.show();
  mainWindow.focus();
}

// MARK: - menus and the About panel

function openFolderOrFile(target) {
  if (!fs.existsSync(target)) {
    shell.openPath(path.dirname(target));
    return;
  }
  shell.openPath(target);
}

function menuOptions() {
  return {
    appName: APP_NAME,
    sendCommand: sendMenuCommand,
    openDataFolder: () => shell.openPath(dataFolder()),
    showLog: () => openFolderOrFile(logFile()),
    openDocumentation: (url) => shell.openExternal(url),
    openIssues: (url) => shell.openExternal(url),
    focusWindow,
    development: !app.isPackaged,
  };
}

function applyMenus() {
  const options = menuOptions();
  Menu.setApplicationMenu(Menu.buildFromTemplate(buildMenuTemplate(options)));
  if (app.dock) app.dock.setMenu(Menu.buildFromTemplate(buildDockMenu(options)));
}

function sendMenuCommand(command) {
  if (!mainWindow || mainWindow.isDestroyed()) return;
  mainWindow.webContents.send('menu:command', command);
}

function applyAboutPanel() {
  app.setAboutPanelOptions({
    applicationName: APP_NAME,
    applicationVersion: app.getVersion(),
    version: `Electron ${process.versions.electron}`,
    copyright: 'MIT. Alexander Blinov.',
    credits: 'A local panel for MLX and llama.cpp models.',
  });
}

// MARK: - theme, permissions, sleep

/**
 * The appearance the person chose decides the window's too: the dialogs, the menu bar's own panels
 * and the colour behind the first paint follow the mode, and "system" follows the system. The page
 * writes "system" for that one; an older copy of the page wrote nothing at all.
 */
function applyTheme(mode) {
  const choice = mode === 'dark' || mode === 'light' ? mode : 'system';
  nativeTheme.themeSource = choice;
  const dark = choice === 'dark' || (choice === 'system' && nativeTheme.shouldUseDarkColors);
  if (mainWindow && !mainWindow.isDestroyed()) {
    mainWindow.setBackgroundColor(dark ? DARK_BACKGROUND : LIGHT_BACKGROUND);
  }
}

function tightenPermissions() {
  const allowed = (permission) => ALLOWED_PERMISSIONS.has(permission);
  session.defaultSession.setPermissionRequestHandler((_contents, permission, callback) => {
    callback(allowed(permission));
  });
  session.defaultSession.setPermissionCheckHandler((_contents, permission) => allowed(permission));
}

/** True when the panel answers. A panel that is merely busy still answers: /api/status is cheap. */
/**
 * Whether the panel still answers. The status handler asks the engine whether it is ready, reads the
 * memory of the Mac and measures the cache, so a busy engine can take a few seconds: a short timeout
 * here would decide that a healthy panel is dead and reload the model for nothing.
 */
async function panelAnswers(timeoutMs = 15000) {
  if (!appOrigin) return false;
  try {
    const response = await fetch(`${appOrigin}/api/status`, { signal: AbortSignal.timeout(timeoutMs) });
    return response.ok;
  } catch {
    return false;
  }
}

async function stopBackendAndWait() {
  if (!isRunning(backend)) {
    backend = null;
    return;
  }
  const child = backend;
  child.stoppedOnPurpose = true;
  await new Promise((resolve) => {
    child.once('exit', resolve);
    child.kill('SIGTERM');
    setTimeout(() => {
      if (isRunning(child)) child.kill('SIGKILL');
      resolve();
    }, STOP_TIMEOUT_MS).unref();
  });
  if (backend === child) backend = null;
}

/**
 * Start the panel again and give the page the new address. An engine that was loading is gone
 * with the old process; the status line says so, and the Start button is where it was.
 */
let restarting = null;

/**
 * Start the panel again and give the page the new address. An engine that was loading is gone
 * with the old process; the status line says so, and the Start button is where it was.
 *
 * Only one restart runs at a time. A crash and a wake can ask for one in the same second, and the
 * second would stop the panel the first is waiting for.
 */
function restartPanel() {
  if (restarting) return restarting;
  restarting = (async () => {
    await stopBackendAndWait();
    const port = await startBackend();
    await waitForPanel(port);
    showPanel(port);
    panelDied = 0; // a panel that is back is not a panel that keeps dying
    healedAt = Date.now();
  })().finally(() => {
    restarting = null;
  });
  return restarting;
}

/** After a wake: the sleep may have taken the panel with it, and the page would ask a port that is gone. */
async function recoverAfterSleep() {
  if (quitting) return;
  if (await panelAnswers()) return;
  await restartPanel();
}

function recoverQuietly() {
  recoverAfterSleep().catch((error) => {
    if (!quitting) showFailure(`The panel did not come back after the sleep: ${error.message}`);
  });
}

/**
 * The panel stopped on its own. Once it is started again without a word: an application that heals
 * itself is better than a dialog. A second death is worth reporting, with the log to read.
 */
let panelDied = 0;
let healedAt = 0; // when the last automatic restart succeeded

function handlePanelExit(code, signal) {
  // A death long after the previous one is a new problem, not the second of a pair.
  if (healedAt && Date.now() - healedAt > 10 * 60 * 1000) panelDied = 0;
  if (!mainWindow || mainWindow.isDestroyed()) return;
  panelDied += 1;
  if (panelDied > 1) {
    showFailure(`The panel stopped again while the window was open (${signal || code}). The log says why.`);
    return;
  }
  restartPanel().catch((error) => {
    if (!quitting) showFailure(`The panel stopped and did not come back: ${error.message}`);
  });
}

// MARK: - menu bar status item

function trayIcon() {
  const icon = nativeImage.createFromPath(path.join(__dirname, 'trayTemplate.png'));
  icon.setTemplateImage(true);
  return icon;
}

function openWindow() {
  if (mainWindow && !mainWindow.isDestroyed()) {
    focusWindow();
    return;
  }
  if (backendPort !== null && isRunning(backend)) showPanel(backendPort);
}

function openSection(section) {
  if (mainWindow && !mainWindow.isDestroyed()) {
    focusWindow();
    sendMenuCommand(section);
    return;
  }
  if (backendPort === null || !isRunning(backend)) return;
  showPanel(backendPort);
  if (mainWindow && !mainWindow.isDestroyed()) {
    mainWindow.webContents.once('did-finish-load', () => sendMenuCommand(section));
  }
}

function openSettings() {
  openSection('settings');
}

function openStatus() {
  openSection('status');
}

async function stopFromTray() {
  if (!appOrigin) return;
  try {
    await fetch(`${appOrigin}/api/stop`, { method: 'POST', signal: AbortSignal.timeout(STOP_TIMEOUT_MS) });
  } catch {
    // The next refresh reports that the panel did not answer.
  }
  await refreshTray();
}

function trayActions() {
  return {
    stop: stopFromTray,
    show: openWindow,
    status: openStatus,
    settings: openSettings,
    quit: () => app.quit(),
  };
}

function refreshTray() {
  if (!tray || tray.isDestroyed()) return Promise.resolve();
  if (trayRefreshing) return trayRefreshing;
  trayRefreshing = (async () => {
    const origin = appOrigin;
    if (!origin) {
      trayCurrent = startingTrayState();
    } else {
      let status = null;
      let error = '';
      try {
        const response = await fetch(`${origin}/api/status`, { signal: AbortSignal.timeout(8000) });
        if (!response.ok) throw new Error(`HTTP ${response.status}`);
        status = await response.json();
        if (status && status.running && (!trayCatalog || Date.now() - trayCatalogAt > 30000)) {
          const catalogResponse = await fetch(`${origin}/api/catalog`, { signal: AbortSignal.timeout(8000) });
          if (catalogResponse.ok) {
            trayCatalog = await catalogResponse.json();
            trayCatalogAt = Date.now();
          }
        }
      } catch {
        error = 'The panel is not answering.';
      }
      trayCurrent = status
        ? trayState(status, trayCatalog, null)
        : trayState(null, trayCatalog, error || 'The panel is not answering.');
    }
    if (tray && !tray.isDestroyed()) {
      tray.setToolTip(trayTooltip(trayCurrent));
    }
  })().finally(() => { trayRefreshing = null; });
  return trayRefreshing;
}

function showTrayMenu() {
  if (!tray || tray.isDestroyed()) return;
  void refreshTray();
  tray.popUpContextMenu(Menu.buildFromTemplate(trayMenuTemplate(trayCurrent, trayActions())));
}

function createTray() {
  if (tray && !tray.isDestroyed()) return;
  tray = new Tray(trayIcon());
  tray.setToolTip(trayTooltip(trayCurrent));
  tray.on('click', showTrayMenu);
  tray.on('right-click', showTrayMenu);
  trayRefreshTimer = setInterval(() => { void refreshTray(); }, 3000);
  void refreshTray();
}

// MARK: - lifecycle

function stopBackend() {
  if (!isRunning(backend)) return;
  const child = backend;
  child.stoppedOnPurpose = true;
  child.kill('SIGTERM');
  setTimeout(() => {
    if (isRunning(child)) child.kill('SIGKILL');
  }, STOP_TIMEOUT_MS).unref();
}

function showFailure(message) {
  closeSplash();
  const tail = logTail();
  dialog.showErrorBox(message, tail || 'Open the log to see what happened.');
}

async function boot() {
  try {
    createSplash();
    const port = await startBackend();
    await waitForPanel(port);
    appOrigin = `http://${APP_HOST}:${port}`;
    createWindow();
    void refreshTray();
  } catch (error) {
    showFailure(error.message);
    app.quit();
  }
}

// One window, one panel: a second copy would start a second panel on the same data and then
// fight the first one for the engine port.
if (!app.requestSingleInstanceLock()) {
  app.quit();
} else {
  app.on('second-instance', focusWindow);

  app.whenReady().then(() => {
    applyAboutPanel();
    applyMenus();
    applyTheme('');
    tightenPermissions();
    createTray();
    boot();

    // The machine slept: the panel's port may be gone with it, and the page would keep asking a
    // process that is not there.
    powerMonitor.on('resume', () => {
      setTimeout(recoverQuietly, RECOVERY_DELAY_MS);
    });
    // The system's own appearance changed while the page follows it.
    nativeTheme.on('updated', () => {
      if (!mainWindow || mainWindow.isDestroyed()) return;
      if (nativeTheme.themeSource !== 'system') return;
      mainWindow.setBackgroundColor(firstBackground());
    });
  });

  // The page's appearance, sent on every change and once when the page opens: system, dark or
  // light. The window takes the same one, so its frame and its dialogs never disagree with the page.
  ipcMain.on('theme:changed', (_event, mode) => applyTheme(mode));
  // The application bundle is what macOS opens at login; the panel is inside it, so the window owns
  // the login item. The page asks for it and sets it instead of writing a launchd agent of its own.
  ipcMain.handle('login:get', () => {
    const settings = app.getLoginItemSettings();
    return { openAtLogin: !!settings.openAtLogin, available: app.isPackaged };
  });
  ipcMain.handle('login:set', (_event, openAtLogin) => {
    if (!app.isPackaged) return { openAtLogin: false, available: false };
    app.setLoginItemSettings({ openAtLogin: !!openAtLogin, openAsHidden: false });
    return { openAtLogin: !!app.getLoginItemSettings().openAtLogin, available: true };
  });

  // A windowless application still answers: the Dock icon opens the panel again.
  app.on('activate', () => {
    if (mainWindow && !mainWindow.isDestroyed()) {
      focusWindow();
      return;
    }
    if (backendPort !== null && isRunning(backend)) showPanel(backendPort);
  });

  app.on('window-all-closed', () => {
    // On macOS the menu bar item keeps the application alive after the window is closed.
    if (process.platform !== 'darwin') app.quit();
  });
  app.on('before-quit', () => {
    quitting = true;
    closeSplash();
    stopBackend();
    if (trayRefreshTimer) clearInterval(trayRefreshTimer);
    if (tray && !tray.isDestroyed()) tray.destroy();
    tray = null;
  });
  app.on('quit', stopBackend);

  // A logout or a `kill` from a script should stop the panel as well.
  for (const signal of ['SIGTERM', 'SIGINT']) {
    process.on(signal, () => {
      quitting = true;
      stopBackend();
      app.quit();
    });
  }
}
