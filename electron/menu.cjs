// The menus: the one in the menu bar and the one under the Dock icon.
//
// A macOS application answers in the menu bar, and the panel is no exception. The standard
// commands come from the system's own roles, so they are named, keyed and placed the way every
// other application names, keys and places them: Edit acts on the field that holds the cursor,
// Window holds Minimize and Zoom, Hide and Quit sit where the system puts them.
//
// What the panel adds is small and its own: Settings (⌘,) shows the Settings view of the page,
// and two entries open the places a person needs when something goes wrong - the folder the
// panel writes and its log.
//
// The same commands are in the Dock menu, because a Dock icon should be a way in, not a picture.

const DOCS_URL = 'https://github.com/aa-blinov/local-llm-hub#readme';
const ISSUES_URL = 'https://github.com/aa-blinov/local-llm-hub/issues';

/**
 * The menu bar.
 *
 * `sendCommand` asks the page to do something (`settings`); everything else the window does
 * itself. `development` adds the inspector: a packaged copy has no use for it.
 */
function buildMenuTemplate(options) {
  const { appName, sendCommand, openDataFolder, showLog, openDocumentation, openIssues, development } = options;

  const view = [
    { role: 'reload' },
    { role: 'forceReload' },
    { type: 'separator' },
    { role: 'resetZoom' },
    { role: 'zoomIn' },
    { role: 'zoomOut' },
    { type: 'separator' },
    { role: 'togglefullscreen' },
  ];
  if (development) view.push({ type: 'separator' }, { role: 'toggleDevTools' });

  return [
    {
      label: appName,
      submenu: [
        { role: 'about' },
        { type: 'separator' },
        { label: 'Settings…', accelerator: 'Cmd+,', click: () => sendCommand('settings') },
        { type: 'separator' },
        { role: 'services' },
        { type: 'separator' },
        { role: 'hide' },
        { role: 'hideOthers' },
        { role: 'unhide' },
        { type: 'separator' },
        { role: 'quit' },
      ],
    },
    {
      label: 'Edit',
      submenu: [
        { role: 'undo' },
        { role: 'redo' },
        { type: 'separator' },
        { role: 'cut' },
        { role: 'copy' },
        { role: 'paste' },
        { role: 'pasteAndMatchStyle' },
        { role: 'delete' },
        { role: 'selectAll' },
      ],
    },
    { label: 'View', submenu: view },
    { role: 'windowMenu' },
    {
      role: 'help',
      submenu: [
        { label: 'Documentation', click: () => openDocumentation(DOCS_URL) },
        { label: 'Report an Issue', click: () => openIssues(ISSUES_URL) },
        { type: 'separator' },
        { label: 'Open Data Folder', click: () => openDataFolder() },
        { label: 'Show Panel Log', accelerator: 'Cmd+L', click: () => showLog() },
      ],
    },
  ];
}

/** The menu under the Dock icon: the two ways in that make sense when no window is in front. */
function buildDockMenu(options) {
  const { focusWindow, openDataFolder, showLog } = options;
  return [
    { label: 'Show Panel', click: () => focusWindow() },
    { label: 'Open Data Folder', click: () => openDataFolder() },
    { label: 'Show Panel Log', click: () => showLog() },
  ];
}

module.exports = { DOCS_URL, ISSUES_URL, buildMenuTemplate, buildDockMenu };
