# Local LLM Hub

[![ci](https://github.com/aa-blinov/local-llm-hub/actions/workflows/ci.yml/badge.svg)](https://github.com/aa-blinov/local-llm-hub/actions/workflows/ci.yml)
[![house style](https://github.com/aa-blinov/local-llm-hub/actions/workflows/house-style.yml/badge.svg)](https://github.com/aa-blinov/local-llm-hub/actions/workflows/house-style.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-green)](LICENSE)
[Landing](https://aa-blinov.github.io/local-llm-hub/) · [Latest release](https://github.com/aa-blinov/local-llm-hub/releases/latest) · [Documentation](docs/README.md)

A local control panel for language models on Apple Silicon Macs. Pick a model and an engine, start the assistant with one button, check its answers, and see what it will cost in memory before it loads. Everything runs on your Mac; no cloud service is required.

## Download

Get the latest macOS build from [Releases](https://github.com/aa-blinov/local-llm-hub/releases/latest):

- `Local LLM Hub-1.2.0-arm64.dmg` — the Electron application.
- `local_llm_hub-1.2.0-*.whl` and source archive — the Python panel.

The application is ad-hoc signed and not notarized. macOS may ask you to confirm the first launch in System Settings → Privacy & Security.

## Requirements

- Apple Silicon Mac (M1 or newer).
- macOS 12 or newer for the application. oMLX and Qwen 4 require macOS 15 or newer.
- Python 3.12 for the source installation.
- About 20–35 GB of free disk space for one model, depending on the model.
- Xcode Command Line Tools for the source installer and for building llama.cpp. The oMLX wheel installer does not need Homebrew or a particular Command Line Tools version.

The packaged application uses a Python environment from a clone on the same Mac. On first launch it looks for the nearest clone and remembers the interpreter in `window/interpreter.txt`. A fully self-contained interpreter bundle is not built yet.

## Install

### Application

1. Download the DMG from [Releases](https://github.com/aa-blinov/local-llm-hub/releases/latest).
2. Open it and drag **Local LLM Hub** to Applications.
3. Keep a clone of this repository on the same Mac, or install from source first so the application can find `.venv`.
4. Launch **Local LLM Hub**. It starts the panel on a free local port and opens the window.

### From source

```bash
git clone https://github.com/aa-blinov/local-llm-hub.git
cd local-llm-hub
./install.command
```

Or from the terminal:

```bash
./scripts/bootstrap.sh --engine mlx
```

The installer creates `.venv`, installs the panel and the selected engine, sets up autostart and opens the panel at http://127.0.0.1:8765. Use `--engine llamacpp` for GGUF models or `--engine both` for both formats.

## The four screens

**Simple** — four steps from an empty Mac to an answer. A finished step folds into one line, so Start stays on the first screen.

![Simple view](docs/screenshots/simple.png)

**Status** — what the assistant is doing right now, its memory trend and this Mac's memory and swap, with **Free memory**.

**Settings** — launch mode, model, context, cache, port, Hugging Face token and the program log.

![Settings view](docs/screenshots/settings.png)

**Programs and models** — engines and models, repositories to add, folders to search and the memory calculator.

![Programs and models view](docs/screenshots/components.png)

## What it does

- **Six engines.** MLX (`mlx_vlm.server`), Apple's `mlx-lm`, `rapid-mlx` and `oMLX` for MLX-format models; Strata Terminal for prepared Strata profiles with SSD expert streaming; llama.cpp (`llama-server`, Metal) for GGUF. One downloaded MLX model can be served by any engine in its compatibility list.
- **Qwen 4 35B-A3B.** The catalog includes the oQ4e + MTP build for oMLX (32.8 GiB on disk, about 20.9 GiB resident with SSD N-gram offload, 192k context verified on a 48 GB Mac) and the Strata Compact v3 build with 256k context.
- **Menu bar status item.** In the macOS window a monochrome icon sits in the menu bar. Click it to see whether the assistant is stopped, loading or running, which model and program are active, the conversation length, uptime and last answer; from the same menu stop the assistant, reopen the window, open Settings or quit. Closing the window with the red button hides it and keeps the panel running in the menu bar.
- **Memory calculator.** Compare the current Mac with common 16, 24, 32, 48, 64, 96 and 128 GB configurations. SSD-offload models count resident weights and KV pages separately.
- **Pre-start memory check.** Estimate weights, KV cache, prefix cache, runtime overhead and measured prefill peak. A warning offers **Start anyway** instead of blocking the launch.
- **Background downloads.** Hugging Face progress, resume after interruption, cancel and token support for gated models.
- **Existing models.** Add a folder, an external drive or a single model folder. The search stops at the first model it finds.
- **Automatic restart.** A crashed engine restarts at most three times in ten minutes; events are kept in a local history.
- **opencode integration.** Write a `local-hub` provider with the selected context while preserving the rest of the configuration and creating a backup.
- **Per-engine settings.** Model, context, prefill and cache choices are remembered separately for each engine.
- **Local-only API.** Requests from other hosts and origins are refused. Settings with a token are stored with owner-only permissions.

## Models included

| Model | Format | Engines | Download |
| --- | --- | --- | ---: |
| Ornith 1.5 35B-A3B, 4-bit | MLX | MLX, MLX LM, Rapid-MLX, oMLX | 18.2 GiB |
| Qwen 3.6 35B-A3B, OptiQ 4-bit | MLX | MLX, MLX LM, Rapid-MLX, oMLX | 21.9 GiB |
| Qwen 4 35B-A3B, oQ4e + MTP | MLX | oMLX | 32.8 GiB |
| Qwen 4 35B-A3B, Strata Compact v3 (256k) | Strata `.strata` | Strata | ≈27 GiB Strata download |
| Groot 19B-A3B, OptiQ 4-bit | MLX | MLX, MLX LM, Rapid-MLX, oMLX | 12.6 GiB |
| KAT-Coder V2.5 Dev, OptiQ 4-bit | MLX | MLX, MLX LM, Rapid-MLX, oMLX | 20.4 GiB |

See [Models and memory](docs/models.md) for the measured Qwen 4 configuration and context guidance.

## oMLX and Qwen 4

oMLX is installed from its official GitHub release wheel into an isolated virtual environment. The panel creates `~/.omlx/bin/omlx` and detects it as installed. This avoids the old Homebrew tap and system Command Line Tools dependency.

For Qwen 4:

1. Install **oMLX** in Programs and models.
2. Download **Qwen 4 35B-A3B, oQ4e + MTP**.
3. Select **196,608 tokens (192k)** on a 48 GB Mac.
4. Start the model and wait for the status to become ready. The panel writes the model's oMLX
   settings (Trust Remote Code, SSD N-gram offload, MTP and the selected context) into its own
   oMLX profile before launch, so there is nothing to enable in the oMLX window.

TurboQuant KV 4-bit was tested with this build and did not change the Qwen 4 KV cache or memory use, so it is off by default.

## Data and privacy

The app writes to its data folder: the project folder for a clone, or `~/Library/Application Support/Local LLM Hub` for the application. It also uses the Hugging Face cache, `~/.config/opencode/` and, when autostart is enabled, a launch agent in `~/Library/LaunchAgents/`.

`config/settings.json` may contain a Hugging Face token. It is stored with owner-only permissions and excluded from git. The panel does not send model prompts or settings to a cloud service.

## Documentation

- [User guide](docs/user-guide.md) — first run, screens, models, memory and opencode.
- [Models and memory](docs/models.md) — catalog, Qwen 4 measurements and context choices.
- [Troubleshooting](docs/troubleshooting.md) — installation, ports, logs and common failures.
- [Architecture](docs/architecture.md) — backend, engines, downloads, memory and Electron window.
- [Adding an engine](docs/adding-an-engine.md) — registry records and recipes.
- [Contributing](CONTRIBUTING.md) and [agent notes](AGENTS.md).

## Development

```bash
uv venv --python 3.12 .venv
uv pip install --python .venv/bin/python -e '.[dev]'
.venv/bin/python -m llm_hub
.venv/bin/python -m pytest tests
.venv/bin/python -m py_compile src/llm_hub/*.py

cd frontend && npm install && npm run build
npm install && npm test
CSC_IDENTITY_AUTO_DISCOVERY=false npm run dist:mac
```

The frontend build is committed under `src/llm_hub/static/app/`. The release workflow publishes the Python distribution; the macOS DMG is built on a macOS runner and attached to the same release.

## Known limitations

- macOS and Apple Silicon only.
- The packaged application needs a clone with a Python environment on the same Mac.
- Memory estimates are approximate. Hybrid models use full-attention layers; GGUF KV cache is not estimated.
- A loaded model is not unloaded automatically when another starts. Stop the current model first.
- oMLX requires macOS 15+ and remains experimental.
- The setup has been verified on one 48 GB Apple Silicon Mac; clean installs on other configurations still need broader testing.

## Security and license

To report a vulnerability, follow [SECURITY.md](SECURITY.md). Licensed under MIT; see [LICENSE](LICENSE).
