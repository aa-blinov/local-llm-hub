# Local LLM Hub

[![ci](https://github.com/aa-blinov/local-llm-hub/actions/workflows/ci.yml/badge.svg)](https://github.com/aa-blinov/local-llm-hub/actions/workflows/ci.yml)
[![house style](https://github.com/aa-blinov/local-llm-hub/actions/workflows/house-style.yml/badge.svg)](https://github.com/aa-blinov/local-llm-hub/actions/workflows/house-style.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-green)](LICENSE)
[Landing](https://aa-blinov.github.io/local-llm-hub/) · [Latest release](https://github.com/aa-blinov/local-llm-hub/releases/latest)

A web panel for running language models on a Mac with Apple Silicon. Pick a model and an engine, start the assistant with one button, check its answers, and keep an eye on memory. Everything runs locally, with no cloud.

## The three screens

**Simple** - four steps from an empty Mac to an answer. A finished step folds into one line, so Start sits on the first screen instead of below it.

![Simple view: the program is installed and the model is on disk, the assistant is ready to start, the question field waits below](docs/screenshots/simple.png)

**Settings** - what starts and what the Mac can hold, the port the program listens on, the token for gated models, and the program's own log.

![Settings view: launch, the status of a program that is not running, memory of the Mac, general settings and the log](docs/screenshots/settings.png)

**Programs and models** - engines and models with one action each, a repository to add by name, folders to search for models already on the disk, and a memory calculator for the current Mac and common 16–128 GB configurations.

![Programs and models view: engine and model lists, a repository field and the folders to search](docs/screenshots/components.png)

## Installation

**Requirements**

- A Mac with Apple Silicon (M1 or newer). Verified on macOS 27.2 with 48 GB of memory.
- About 20 GB of free disk space for one model.
- Xcode Command Line Tools (the installer offers to install them).

**Quick start**

1. Download the repository and double-click `install.command`.
2. Wait for the installation to finish. The panel opens at http://127.0.0.1:8765.
3. Follow the four steps on screen: install the model program, download a model, start the assistant, ask a question.

**From the terminal**

```bash
./scripts/bootstrap.sh --engine mlx        # mlx, llamacpp or both
```

The installer creates the environment, installs the packages, builds llama.cpp when needed, sets up autostart and opens the panel.

## What it does

- **Five engines.** MLX (`mlx_vlm.server`), Apple's `mlx-lm`, `rapid-mlx` and `oMLX` for models in MLX format, llama.cpp (`llama-server`, Metal) for GGUF. oMLX adds continuous batching and tiered SSD caching and requires macOS 15+. You choose the engine during installation or in the interface, and one downloaded model can be served by any engine that reads its format.
- **Memory check before start.** The panel estimates the weights, the KV cache, the prefix cache and the measured prefill peak for the chosen conversation length. It warns you before the model loads, in plain words, and Start becomes a second action named "Start anyway" so a warning is not a wall.
- **Memory calculator.** The Programs and models screen compares the current Mac with common 16, 24, 32, 48, 64, 96 and 128 GB configurations. For oMLX SSD-offload models it counts resident weights separately from KV pages stored on disk.
- **Qwen 4 35B-A3B.** The catalog includes the oQ4e + MTP build for oMLX: 32.8 GiB on disk, about 20.9 GiB resident with SSD N-gram offload, and 192k verified on a 48 GB Mac.
- **Long conversations, less memory.** For MLX models the KV cache can be stored in 8-bit or 4-bit (4-bit is the default). Context sizes run from 32k to 256k tokens; the panel shows which of them fit this Mac.
- **Automatic restart.** If an engine crashes, it restarts by itself, at most three times in ten minutes. Every event is written to a local history.
- **Model downloads** from Hugging Face in the background, with progress, resume after an interruption and cancel. Gated models are supported with a token.
- **Existing models.** Point the panel at a folder with models (an external drive, LM Studio) and it uses them without downloading again.
- **opencode integration.** A button writes a `local-hub` provider into the opencode configuration with the context selected in the panel and a 32k output limit. Other providers are left untouched, and a backup is created first.
- **Settings.** Autostart at login, start view, download folder, the port the program listens on, token, swap warning threshold. Light, dark or automatic theme.
- **Each program keeps its own settings.** Model, conversation length, reading step and prefix-cache choices are remembered per engine, so switching MLX to llama.cpp and back restores what you had rather than starting over.

The app writes to disk in its data folder - the project folder for a clone, `~/Library/Application Support/Local LLM Hub` for the window - and to a few standard locations: the Hugging Face cache, the opencode configuration (`~/.config/opencode/`) and, if autostart is on, a launch agent in `~/Library/LaunchAgents/`. Settings that contain a token are stored in `config/settings.json` with owner-only permissions, and they are excluded from git.

## Development

```bash
uv venv --python 3.12 .venv
uv pip install --python .venv/bin/python -e '.[dev]'
.venv/bin/python -m llm_hub              # panel on http://127.0.0.1:8765
.venv/bin/python -m pytest tests         # tests: offline, no models required
cd frontend && npm install && npm run build   # rebuild the interface into src/llm_hub/static/app (commit the result)
npm install && npm start                 # the macOS window in development
npm test                                 # the window's own tests: window state, menus, strip
npm run dist:mac                         # package it into release/ (dmg)
CSC_IDENTITY_AUTO_DISCOVERY=false npm run dist:dir   # a quick unpacked build, ad-hoc signed
```

Layout:

- `src/llm_hub/` — backend: configuration, engines, process supervisor, downloads, memory check, HTTP API.
- `frontend/` — interface (Svelte 5 on the monos-ui kit). Build it with `cd frontend && npm install && npm run build`; the built page lands in `src/llm_hub/static/app/`.
- `config/registry.json` — engines, models and presets.
- `scripts/` — installation, launchd agent, launcher.
- `electron/` — the macOS window: it starts the panel and shows the page, and adds what a Mac application is expected to have (menu bar, Dock menu, an About panel, a window that remembers where it was). Packaged with electron-builder. It takes the Python from `LLM_HUB_PYTHON`, from the interpreter it used last time, from a bundled `Contents/Resources/python` or from the clone's `.venv`, in that order. A bundle with its own interpreter is not built yet, so a copy in Applications needs a clone on the same Mac: it finds one the first time it is opened from beside it, and remembers the path (in `window/interpreter.txt` of its data folder) from then on.

The architecture is described in [`docs/architecture.md`](docs/architecture.md), and [`docs/adding-an-engine.md`](docs/adding-an-engine.md) shows how a new engine becomes an entry in the registry. Conventions and pitfalls for contributors and coding agents are in [`AGENTS.md`](AGENTS.md). To propose a change, see [`CONTRIBUTING.md`](CONTRIBUTING.md).

## Known limitations

- macOS only. Memory and process checks use macOS tools (`vm_stat`, `sysctl`).
- The memory estimate is approximate. Hybrid models are estimated from their full-attention layers; the GGUF KV cache is not estimated.
- A loaded model is not unloaded automatically when another one starts: stop the current one first.
- The setup has been tested on one machine. A clean installation on another Mac has not been verified yet.
- Starting `install.command` by double-click in Finder has not been tested; use the terminal command above if it does not open.

## Security

Settings, including a Hugging Face token, are stored in `config/settings.json` with owner-only permissions and are excluded from git. To report a vulnerability, follow [`SECURITY.md`](SECURITY.md).

## License

MIT. See [LICENSE](LICENSE). © Alexander Blinov.
