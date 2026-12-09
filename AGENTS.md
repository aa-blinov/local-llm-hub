# AGENTS.md

A reference for people and AI agents who work on this project.

## Commands

```bash
uv venv --python 3.12 .venv && uv pip install --python .venv/bin/python -e .
.venv/bin/python -m llm_hub                   # panel, port from config/registry.json (8765)
.venv/bin/python -m pytest tests              # tests, no network and no models
.venv/bin/python -m py_compile src/llm_hub/*.py
cd frontend && npm install && npm run build  # build the interface into static/app/
npm install && npm start                     # the macOS window on the panel, in development
npm test                                     # the window's tests: state, menus, strip (no Electron)
npm run dist:mac                             # package the window into release/ (dmg)
bash -n scripts/bootstrap.sh
```

## Structure

- `src/llm_hub/config.py` — registry and models, model file lookup, the prefix cache folder.
- `src/llm_hub/engines.py` — engine launch commands and readiness checks. An engine is a record in
  `config/registry.json` (install, uninstall, launch, health, note); see `docs/adding-an-engine.md`.
- `src/llm_hub/supervisor.py` — engine process, automatic restart, event log, test chat.
- `src/llm_hub/procs.py` — stopping a background command together with its children.
- `src/llm_hub/downloads.py` — background downloads from Hugging Face.
- `src/llm_hub/components.py` — installing and removing engines and models, including official release wheels in isolated venvs.
- `src/llm_hub/preflight.py` — memory estimate, fit matrix and context advice.
- `src/llm_hub/hardware.py` — current Mac profile and common Apple Silicon memory configurations.
- `src/llm_hub/localscan.py` — finding models in user folders.
- `src/llm_hub/settings.py` — settings, including the token.
- `src/llm_hub/opencode.py` — provider block in the opencode config.
- `src/llm_hub/app.py` — HTTP API.
- `src/llm_hub/static/` — interface.
- `electron/panel-exit.cjs` — whether the end of a panel process is a crash or the exit of a panel that was replaced or stopped on purpose.
- `electron/process-state.cjs` — whether a backend child is still running, including exits by signal.
- `electron/splash.cjs`, `electron/splash.html` — the local startup window shown while the Python panel is not ready.
- `electron/main.cjs` — the macOS window (Electron) around the panel: it starts the panel, waits, shows the page, follows the theme, recovers after a sleep and ties the files below together.
- `electron/titlebar.cjs` — the hidden title bar and where the traffic lights sit.
- `electron/window-state.cjs` — the size and place of the window between launches.
- `electron/menu.cjs` — the menu bar and the Dock menu.
- `electron/preload.cjs` — the five things the page may ask the window (`window.desktop`: what it is, the platform, the title bar height, the menu commands and the theme it sets).
- `electron/*.test.cjs` — the window's tests, run by `npm test`.
- `electron/entitlements.mac.plist` — the entitlements the hardened runtime needs; used only by a signed build.
- `package.json` at the root — the window's own dependencies and the electron-builder configuration.
- `scripts/generate-app-icons.mjs` — the application icon, drawn in Node into build/icon.icns.
- `scripts/adhoc-sign.cjs` — an ad-hoc signature when no Developer ID is present.

## Pitfalls

- Do not commit `config/settings.json`: it contains the token. The file is listed in `.gitignore`.
- Do not add `cache/`, `logs/`, `engines/` or `.venv/` to git: they hold models, builds and logs, several hundred megabytes.
- Model paths in the registry start with `~`. Do not insert absolute paths from your own machine.
- The MLX engine and the llama.cpp engine need different binaries. The `binary_ok` field in the catalog shows whether the binary is present.
- Updating the interface must not move elements: block heights are set in advance.
- Adding an engine is a record in `config/registry.json`, not a branch in `components.py`. Python is for an
  engine a record cannot describe (MLX sets environment variables, llama.cpp adds `--mmproj`).
- A data folder keeps its own copy of the registry, so a new field reaches it only through the merge in
  `config.load`: put new engine knowledge there, never in code that reads the file directly.
- Do not set a font size on `html`: `rem` is read from the root element, so it resizes the kit's spacing and control heights
  too. Body text goes on `body`. Type uses the kit's four steps (20, 14, 12, 11 px), spacing its `--ui-space-*` tokens.
- Restarting the panel from its own request cuts off that request. For autostart, only the agent file is written.
- Emoji are not used in project files.
- The application icon is generated from `scripts/generate-app-icons.mjs` by `npm run icons`. Do not add a PNG or an .icns by hand: change the drawing.
- `npm install` may skip Electron's binary download when npm gates install scripts. Then run `node node_modules/electron/install.js` once, or `npm start` will hang.
- With a code-signing certificate in the keychain, `npm run dist` signs every file with a timestamp and takes many minutes. For a quick local build use `CSC_IDENTITY_AUTO_DISCOVERY=false npm run dist:dir`; without an identity, `scripts/adhoc-sign.cjs` signs the bundle ad hoc and `codesign --verify` passes.
- The window takes the interpreter from `LLM_HUB_PYTHON` first, then the path it wrote down last time (`window/interpreter.txt` in the data folder), then a bundled `Contents/Resources/python`, then the `.venv` of the nearest clone. A packaged build therefore needs a clone on the same Mac - it finds it once and remembers it; a bundle that carries its own interpreter is not built yet.
- `frontend/vendor/monos-ui/` is copied from aa-blinov/monos-ui (MIT). Do not edit it by hand; take a newer copy from the kit instead (see its VERSION file).
- A `./...` path in the registry means the data folder (`LLM_HUB_HOME`). When only the code folder has that path, the code folder is used, which is how the window finds the engines of the clone with its data in Application Support.
- Everything the panel writes goes to `HOME` (`LLM_HUB_HOME`, the project folder by default). Do not add a new absolute path to `ROOT` for settings, logs or cache: the application window runs from a read-only bundle, and `config.ROOT` there is not writable.
- Vertical spacing is three numbers and no others: 16 px between blocks (`.block` for a field that follows a block), 24 px above a sub-heading or a section caption, 4 px for a hint under its own control. Do not write `mt-3`, `mt-4` or `style="margin-top: …"` in a view: the gap belongs to the pair of blocks and lives in `app.css`.
- The panel is built with `cd frontend && npm install && npm run build` (Svelte 5 on the monos-ui kit). Do not add another framework without a decision in DESIGN.md.
- An action is the kit's `Button` with its rank: `primary` for the one action a block waits for, `secondary` beside it, `quiet` for a word inside a sentence. Do not go back to `variant="text"` with `font-normal`, and do not add a fill by hand. Action rows are right-aligned (`.actions`, `.row-actions`), an action that belongs to a card's heading is `.card-head`: the title on the left, the button in the right corner, on one line; and two actions that belong to two different things are `.split-actions`, one at each edge.
- A list of things that carry several facts is the kit's `Table` with a `cell` slot, not a grid of divs: one column per fact, actions in the last column aligned right. The `.comp` grid it replaced is gone from `app.css`; do not bring it back.
- A form field is the kit's `Select`, `TextField` or `TextArea` with its `label`; the hint that explains it is a `<p class="hint">` under the control (or the field's own `hint` where the size must match the kit). Do not write `<label>` and do not add a second label style.
- The appearance is one mode written to `data-mode`: `system`, `dark` or `light`, `system` by default. The kit resolves `system` in CSS, so the page must not compute light or dark itself; the window is told the same mode (`window.desktop.setTheme`) so its frame and dialogs match. The palette is Gruvbox (`data-theme`).
- In the window the system's title bar is hidden and the page draws the strip above the sidebar: the sidebar's `padding-top` and the drag region are the `html[data-shell="electron"]` rules in `frontend/src/app.css`. A new control in the sidebar needs `no-drag` there, or it stops taking clicks.
- `TITLEBAR_HEIGHT` is written twice, in `electron/titlebar.cjs` and in `electron/preload.cjs`: a sandboxed preload cannot require a file. Keep the two equal; `electron/titlebar.test.cjs` fails when they drift.
- The build carries no hardened runtime. With an ad-hoc signature and the runtime flag, dyld refuses to load the bundled framework ("different Team IDs") and the application does not start at all. Turn the flag on together with a Developer ID, which also signs the nested binaries with `electron/entitlements.mac.plist`.
- A window shown by a second launch needs `app.focus({ steal: true })` in `focusWindow`: `mainWindow.focus()` alone leaves the window behind another application.
- Do not send events to the page's modules directly: the menu asks the page through `window.desktop.onMenuCommand`, and the page owns its views. Adding a menu entry means adding a command name to `electron/menu.cjs` and handling it in `frontend/src/App.svelte`.

## Working rules

- Keep changes small and verify them: syntax, tests, a run in the browser.
- Error messages for the user are written in plain language and always say what to do.
- Public artifacts (screenshots, descriptions) must not contain tokens, paths to personal files or account data.
