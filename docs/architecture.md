# Architecture

The application has three layers: a FastAPI backend, an interface built from Svelte sources into `static/app/`, and external engine processes. A macOS window (`electron/`) is an optional fourth thing on top: it holds no interface of its own, it starts the backend and shows the page.

## Backend

`app.py` creates the application. On startup it loads the registry (`config.py`): engines, models, presets and folders. Models from user folders are added on top of the registry (`localscan.py`).

`config.shipped_registry()` is the one place that knows where this version's registry is: in a clone it is
`ROOT/config/registry.json`, inside an application bundle it is the copy beside the package in `Contents/Resources`,
because there `ROOT` is `Contents`. A data folder is filled from that file, and only the panel's own registry is taught
what a newer version knows - missing fields, changed recipes and models added by a newer release. User edits to existing
models are preserved.

The application refuses requests that did not come from this Mac: a `Host` that is not `127.0.0.1`, `localhost` or
`::1`, or an `Origin` from another page, gets a refusal with a sentence in it. The API has no password, and two of its
actions ask macOS for one.

`supervisor.py` keeps one engine process. It knows which model is running, checks readiness through `/health`, and restarts the engine after a failure. Every event (start, stop, failure, request) is written to `logs/history.jsonl`. Its status carries the uptime of the process and the figures of the last answer, and the test chat records them, so a slow engine is visible without opening the log.

`engines.py` builds the launch command for each engine. A new engine is usually an entry in the registry; an adapter class is needed only when a record cannot describe its launch or readiness check.

## Downloads and components

`downloads.py` downloads models in the background through `huggingface_hub`. Progress is calculated from the size of the blob files relative to the repository size. After an interruption, the download continues.

`components.py` installs and removes engines and models. Operations run as background jobs, and each one writes its own log.
Job and download state is persisted: a clean shutdown stops the work, and after a hard restart the next panel stops a
recorded process group only when its process identity still matches.
An engine is a record in `config/registry.json`: the install recipe (`pip`, `source`, `brew` or an official release
`wheel`), the removal recipe, the command that starts it, the address that says it is ready, and the note the list shows.
A wheel recipe creates an isolated venv, installs the matching official macOS wheel and exposes a CLI shim. oMLX uses
this path so installation does not depend on Homebrew or the system Command Line Tools version. `engines.py` builds the
command from the record unless the engine has its own adapter. See [`adding-an-engine.md`](adding-an-engine.md).

## Memory

`preflight.py` estimates the weights, the KV cache, runtime overhead and the measured prefill peak. For hybrid models, the KV cache is calculated only for the full-attention layers, using `config.json`. A model can declare its size in the registry before it is downloaded. oMLX models can also declare resident weights and KV-on-SSD, so the estimate counts the N-gram table and KV pages separately from RAM.

`maintenance.py` hands back the memory the system holds as a cache: it runs `/usr/sbin/purge` through macOS's own
administrator prompt, so no password is stored anywhere. Swap cannot be emptied by a command, and the module says so
instead of pretending. `POST /api/memory/free` is the one caller.

The same module finds Homebrew - its two folders first, then `PATH`, because a panel started from the window does not
inherit a terminal's environment - and opens Homebrew's own installer in Terminal when a recipe needs it and the Mac
has none (`POST /api/homebrew/install`). The installer is brew.sh's command written into the cache folder as a
`.command` file, so `open -a Terminal` runs it without macOS asking the panel for permission to control Terminal.

## Folders

`POST /api/model-dirs/add` takes one path or many (`path`, `paths`) and adds them in one go: the search walks each path
and stops at the first model it meets, so a folder of models, a whole drive and a single model folder are the same
request. Paths that are missing or already in the list are reported while the others are still added.

## Interface

A Svelte 5 application built on the monos-ui kit. Build it with `cd frontend && npm install && npm run build`; the built page and its assets land in `static/app/`, which the panel serves at `/`. The styles come from the kit (tokens, themes, fonts); the fonts are bundled into `static/app/assets/`, so the page loads nothing from a remote host. Data is refreshed by polling the API; all network calls live in `frontend/src/api.js`.

## External data

Two folders matter. `ROOT` holds the code and the files that ship with it; `HOME` holds everything the panel writes. They are the same folder for a clone. `LLM_HUB_HOME` moves the second one, which is what the application window uses: the code sits in a read-only bundle, the data goes to `~/Library/Application Support/Local LLM Hub`.

Settings are kept in `config/settings.json` (with the token, permissions 600). Logs go to `logs/`. Models are cached in the default Hugging Face folder or in the folder chosen by the user. The registry is copied once into the data folder, so later runs keep the user's edits; `LLM_HUB_REGISTRY` overrides the whole question. The opencode file is read as JSONC; sync replaces only `provider.local-hub`, preserves comments elsewhere and writes through an atomic replacement.

The engine keeps its prefix cache in `cache/apc/` inside the data folder (`LLM_HUB_HOME`, the clone by default). `LLM_HUB_APC_DIR` moves it, and one answer is used everywhere: the engine environment, the disk figure in Status and the Clear cache button all read the same folder, so the panel cannot report a size for a folder the engine is not writing to.

A background command is stopped together with its children (`procs.kill_group`): installs, builds and downloads run in their own process group, and a cancel sends one signal to the group instead of leaving a compiler or a downloader behind.

## Application window

`electron/` is an Electron window, the same stack as the Monos application the interface kit comes from: it starts `python -m llm_hub` as a child process with `LLM_HUB_HOME`, a free `LLM_HUB_UI_PORT`, `LLM_HUB_AUTOSTART=0` and `LLM_HUB_PARENT_PID`, waits for `/api/status`, and loads the page. Closing it stops the panel, which stops the engine; a panel whose window was killed stops itself.

The window is split by duty, and each file has its own test: `titlebar.cjs` hides the system's title bar and places the traffic lights in the strip the page leaves empty, `window-state.cjs` remembers the size and the place of the window, `menu.cjs` builds the menu bar and the Dock menu, `preload.cjs` gives the page the few things it needs (that it sits in the window, the height of the strip, the menu's Settings command, the chosen theme). `splash.cjs` and `splash.html` show a local startup window while the backend is not ready. `main.cjs` ties them together: it also follows the page's theme into the window's appearance, restarts the panel after the machine has slept, reloads a page that died, and denies the page every permission but the clipboard.

Packaging is electron-builder with `scripts/generate-app-icons.mjs` for the icon and `scripts/adhoc-sign.cjs` for a build without a Developer ID. That build carries no hardened runtime: with an ad-hoc signature dyld refuses to load the bundled framework, so the flag and the entitlements in `electron/entitlements.mac.plist` go with a real identity, which is also what notarization needs.

## Memory estimate

One formula, used by the pre-start check and by the context advice:

    needed = weights + KV cache + overhead + prefix cache

- **weights**: size of the model files on disk.
- **KV cache**: `full_attention_layers × 2 × kv_heads × head_dim × 2 bytes × context`. The numbers come from the model's `config.json`. For Ornith and the other Qwen 3.5/3.6 MoE models this is 20 KiB per token; 128k tokens is about 2.5 GiB.
- **overhead**: activation buffers and runtime memory above weights and KV, measured with MLX at a 512-token prefill step. Each model stores its measured points in `config/registry.json` (`memory.overhead_gib`, at 8k, 32k, 64k and 128k tokens) and the value is interpolated between them. Measured points are 8k, 32k, 64k, 128k and 256k tokens (128k and 256k from a 289k-token prompt). Above the measured range, and for models without measurements, the generic rule applies: 0.6 GiB plus 1.15 GiB per 64k tokens, which is slightly above the measured curve.
- **prefix cache**: the `apc_mem_gb` cap (6 GB on Macs with 48 GB or more, 2 GB below). The engine never exceeds this cap, so the full cap is counted.

The advice compares `needed` with 75% of the Mac's total memory and picks the largest context that fits. The 75% share is a planning margin, not a measured limit. When a model publishes `memory.prefill_peak_gib`, the higher of the steady-state need and that measured peak is used, so a context that would spike above the Metal limit is not recommended.

`GET /api/model-fit` applies the same formula to the current Mac and to common 16–128 GB configurations from `hardware.py`. For an SSD-offload engine the formula is `RAM = resident weights + runtime overhead`; KV is reported as SSD cache, while the prefill peak still has to fit in RAM.

Measured with MLX, prefill step 512: the KV term matches the formula within about 0.2 GiB up to 64k. The overhead above weights and KV grows faster than linearly: about 2.8 GiB at 128k and 5.1 GiB at 256k for the Qwen 3.5/3.6 family.
