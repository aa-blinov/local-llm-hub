# Troubleshooting

Start with the row and its job log in **Programs and models**, then the program log in **Settings**. Most failures name the next action in the interface; this page explains the common cases.

## The application does not open

The release build is ad-hoc signed and not notarized. If macOS blocks the first launch:

1. Open System Settings → Privacy & Security.
2. Find the blocked Local LLM Hub entry and choose **Open Anyway**.
3. Launch the application again.

If the window shows a Python error, the application could not find a usable interpreter. Keep a clone with `.venv` on the same Mac, or set `LLM_HUB_PYTHON` to a Python 3.12 environment. The remembered path is stored in:

```text
~/Library/Application Support/Local LLM Hub/window/interpreter.txt
```

## oMLX Install fails or the row stays Not installed

In 1.2.0 oMLX no longer installs through Homebrew. It uses the official release wheel in an isolated virtual environment:

```text
~/.omlx/bin/omlx
~/Library/Application Support/Local LLM Hub/.omlx/venv
```

Check the install job log. The panel selects the latest official macOS wheel matching its Python ABI. If no matching wheel exists, the log tells you to install oMLX from its GitHub release page and try again.

A stale Homebrew installation at `/opt/homebrew/bin/omlx` is not the binary this recipe manages. Use the panel's **Remove** action for the wheel installation, or inspect the job log before deleting anything by hand.

## Your Command Line Tools are too outdated

This Homebrew error can block source builds such as llama.cpp. It does not block the oMLX wheel installer.

For llama.cpp, update Command Line Tools or install a compatible Xcode/CLT pair, then run the install job again. Do not delete `/Library/Developer/CommandLineTools` as a first step.

## The panel port is already in use

The source panel defaults to `127.0.0.1:8765`. The Electron application chooses a free port, so its URL can differ from an older source panel or launch-agent copy.

Check the listeners:

```bash
lsof -iTCP -sTCP:LISTEN | grep python
```

Stop the older panel or change the port in Settings while no model is running. Do not assume the process on 8765 is the application window.

## A newly shipped model is missing after an update

The data folder keeps its own registry copy. Since 1.2.0, the merge adds models introduced by a newer shipped registry while preserving user edits to existing models.

If the model is still missing:

1. Restart the panel.
2. Check **Programs and models → Refresh** if available.
3. Inspect `config/registry.json` in the data folder.
4. As a last resort, back up the file and let the panel recreate it from the shipped registry.

## Qwen 4 does not start

Qwen 4 requires oMLX on macOS 15+ and **Trust Remote Code** enabled for the model. The panel writes that flag, SSD N-gram offload, MTP and the selected context into its own oMLX profile before every start, so enabling Trust Remote Code in the separate oMLX window does not affect models launched by the panel.

On a 48 GB Mac, select **196,608 tokens (192k)**. The 512k and 1M values are not the verified everyday configuration. If the load reaches the memory limit, lower the context and close other memory-heavy applications.

If an HTTP 409 says the model is unavailable after a load failure, the panel's cached oMLX profile still has `trust_remote_code: false` (for example after an update). Restart the model from the panel so the registry settings are written again. The active profile is inside the data folder, in `cache/omlx/model_settings.json`; the panel's logs are in its data folder too.

If the log reports a missing `xgrammar` package, the oMLX environment predates the grammar extra in the install recipe. Reinstall oMLX from **Programs and models** so the panel adds `xgrammar==0.2.9` and `apache-tvm-ffi==0.1.11` to its isolated environment.

## The model is installed but Start says it does not fit

The estimate includes weights, KV cache, runtime overhead, prefix cache and the measured prefill peak. Try, in order:

1. Select a smaller context.
2. Disable prefix cache for a short test.
3. Select 4-bit KV for MLX models that support it.
4. Close other applications.
5. Use **Free memory** in Settings.

**Start anyway** is available when you accept the risk. It does not increase the Mac's memory.

## The engine crashes during a long prompt

Check the program log and the memory trend. Long prefill can spike above the steady-state estimate. Lower the context or prefill step. For Qwen 4, stay at or below the verified 192k configuration on a 48 GB Mac.

## A download stops or resumes from zero

Downloads use the Hugging Face cache and should resume. Check free disk space and the job log. For a gated repository, save a token with read access in Settings and retry. The token is masked in the interface and never printed in the log.

## opencode was not updated

The panel edits `~/.config/opencode/` as JSONC and creates a backup. If the file is locked, read-only or uses syntax the parser cannot accept, the action reports an error instead of overwriting it. Close other editors, check file permissions and retry. Other providers should remain unchanged.

## Useful logs

Application data folder:

```text
~/Library/Application Support/Local LLM Hub
```

Source clone data folder:

```text
logs/panel.out
logs/history.jsonl
logs/jobs/
```

Open the data folder from the application's Help menu. When reporting a problem, include the version, macOS version, Mac model, engine, model, selected context and the relevant log excerpt. Remove tokens and personal paths before sharing.
