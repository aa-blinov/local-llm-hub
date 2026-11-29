// The page's only way to the window.
//
// The page draws the top strip and asks the window to move, so it has to know that it sits in
// the window and how tall that strip is. The menu sends the page a command when a menu entry
// belongs to the page rather than to the window (Settings shows the Settings view).
//
// Nothing else is exposed: no Node, no Electron, no file system.
const { contextBridge, ipcRenderer } = require('electron');

// The same number as TITLEBAR_HEIGHT in electron/titlebar.cjs, which a sandboxed preload cannot
// require. A test reads both files and fails when the two disagree.
const TITLEBAR_HEIGHT = 40;

function listen(channel, callback) {
  const handler = (_event, ...args) => callback(...args);
  ipcRenderer.on(channel, handler);
  return () => ipcRenderer.removeListener(channel, handler);
}

contextBridge.exposeInMainWorld('desktop', {
  isDesktop: true,
  platform: process.platform,
  titlebarHeight: TITLEBAR_HEIGHT,
  // The menu's commands that belong to the page: today only `settings`.
  onMenuCommand: (callback) => listen('menu:command', callback),
  // The appearance the person chose - system, dark or light. The page paints itself from the kit;
  // the window takes the same mode for the colour behind the first paint and for its dialogs.
  setTheme: (mode) => ipcRenderer.send('theme:changed', String(mode || 'system')),
  // Whether the application opens at login, and how to ask for it. A packaged application owns this
  // setting; a copy run from a folder has nothing to register, and says so.
  getLogin: () => ipcRenderer.invoke('login:get'),
  setLogin: (openAtLogin) => ipcRenderer.invoke('login:set', !!openAtLogin),
});
