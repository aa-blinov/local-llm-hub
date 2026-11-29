const test = require('node:test');
const assert = require('node:assert/strict');

const { DOCS_URL, ISSUES_URL, buildDockMenu, buildMenuTemplate } = require('./menu.cjs');

/** The menu with every command recorded instead of performed. */
function menu(development = false) {
  const calls = [];
  const record = (name) => (...args) => calls.push([name, ...args]);
  const options = {
    appName: 'Local LLM Hub',
    sendCommand: record('command'),
    openDataFolder: record('data'),
    showLog: record('log'),
    openDocumentation: record('docs'),
    openIssues: record('issues'),
    focusWindow: record('focus'),
    development,
  };
  return { template: buildMenuTemplate(options), calls, options };
}

function find(template, label) {
  return template.find((entry) => entry.label === label);
}

function click(entry) {
  // The entry is a real menu item in the application; here its click is just a function.
  assert.equal(typeof entry.click, 'function', `${JSON.stringify(entry)} has no click`);
  entry.click();
}

test('the menu bar starts with the application and holds About, Settings and Quit', () => {
  const { template, calls } = menu();
  const appMenu = template[0];
  assert.equal(appMenu.label, 'Local LLM Hub');
  const roles = appMenu.submenu.map((entry) => entry.role).filter(Boolean);
  assert.ok(roles.includes('about'));
  assert.ok(roles.includes('services'));
  assert.ok(roles.includes('quit'));

  const settings = appMenu.submenu.find((entry) => entry.label === 'Settings…');
  assert.equal(settings.accelerator, 'Cmd+,');
  click(settings);
  assert.deepEqual(calls, [['command', 'settings']]);
});

test('Edit acts on the field that holds the cursor', () => {
  const roles = find(menu().template, 'Edit').submenu.map((entry) => entry.role).filter(Boolean);
  for (const role of ['undo', 'redo', 'cut', 'copy', 'paste', 'selectAll']) {
    assert.ok(roles.includes(role), `Edit has no ${role}`);
  }
});

test('View reloads and zooms, and the inspector is only in a copy from the repository', () => {
  const roles = (development) => find(menu(development).template, 'View').submenu
    .map((entry) => entry.role).filter(Boolean);
  for (const role of ['reload', 'forceReload', 'resetZoom', 'zoomIn', 'zoomOut', 'togglefullscreen']) {
    assert.ok(roles(false).includes(role), `View has no ${role}`);
  }
  assert.ok(!roles(false).includes('toggleDevTools'));
  assert.ok(roles(true).includes('toggleDevTools'));
});

test('Window is the system’s own menu', () => {
  const template = menu().template;
  assert.equal(template[template.length - 2].role, 'windowMenu');
});

test('Help opens the documentation, the issue list, the data folder and the log', () => {
  const { template, calls } = menu();
  const help = template[template.length - 1];
  assert.equal(help.role, 'help');

  const entry = (label) => help.submenu.find((item) => item.label === label);
  click(entry('Documentation'));
  click(entry('Report an Issue'));
  click(entry('Open Data Folder'));
  click(entry('Show Panel Log'));

  assert.deepEqual(calls, [['docs', DOCS_URL], ['issues', ISSUES_URL], ['data'], ['log']]);
  assert.equal(entry('Show Panel Log').accelerator, 'Cmd+L');
});

test('the Dock menu opens the window and the two folders', () => {
  const calls = [];
  const record = (name) => () => calls.push(name);
  const template = buildDockMenu({
    focusWindow: record('focus'),
    openDataFolder: record('data'),
    showLog: record('log'),
  });
  assert.deepEqual(template.map((entry) => entry.label), ['Show Panel', 'Open Data Folder', 'Show Panel Log']);
  template.forEach(click);
  assert.deepEqual(calls, ['focus', 'data', 'log']);
});
