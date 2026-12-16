# User guide

Local LLM Hub runs model servers on your Mac and gives them one interface. The panel, the model and the conversation stay on the machine.

## First run

1. Install the application or run `./install.command` from a clone.
2. Open **Simple**.
3. Install the model program. MLX is the default; choose oMLX when you want Qwen 4 or continuous batching.
4. Download a model. The size shown is the download size, not the memory used while the model runs.
5. Choose a mode, press **Start** and wait until the sidebar says **running**.
6. Type a question and press **Send**.

A finished step folds into one line. **Change** opens it again without losing the choices below it.

## Choosing an engine

| Engine | Model format | Use it for |
| --- | --- | --- |
| MLX | MLX | The default Apple Silicon path, prefix cache and compressed KV |
| MLX LM | MLX | Apple's small, predictable server |
| Rapid-MLX | MLX | Coding agents, tool calling and OpenAI/Anthropic-compatible APIs |
| oMLX | MLX | Continuous batching, tiered SSD cache, Qwen 4 and long contexts |
| Strata | Strata `.strata` / GGUF | SSD expert streaming, prepared Strata launch profiles and long contexts |
| llama.cpp | GGUF | Wide architecture support and Metal acceleration |

The model row lists compatible engines. Starting the same model with another engine does not download it again.

## Menu bar status item

In the macOS window the current status lives in the menu bar at the top of the screen. Click the
status icon to see whether the assistant is stopped, loading or running and which model is active,
along with the program, conversation length, uptime and last answer. While a model is running the
same menu offers **Stop Assistant**; it also has **Open Local LLM Hub**, **Status…**, **Settings…**
and **Quit Local LLM Hub**.

Closing the window with the red button hides it instead of quitting: the panel keeps running and
the status stays available in the menu bar. Click **Open Local LLM Hub** or the Dock icon to bring
the window back. The side bar also has a separate **Status** section with the running details and
memory charts.

## Simple

Simple is two columns on a wide screen: the install, model and start steps on the left, and the
question and answer card on the right. On smaller screens the columns stack in order. Each section
has a slim title bar pinned at the top while the page scrolls.

**Chat** is the quick-start mode. **Coding** remembers more text and is intended for work with code. The memory line under the mode is the panel's estimate for the selected model and context.

If the estimate is close to the available memory, the panel says so in plain language. **Start anyway** is a second confirmation, not a hidden override.

## Status

**Status** is its own section in the sidebar. The **Assistant** card describes the running program,
model, process, restarts, last answer and port, with its memory trend. The **Mac memory** card shows
free, available, active, inactive, wired and compressed memory, the free/swap trend and the swap
warning, and offers **Free memory**.

The figures describe the Mac, not only the model. **Free memory** asks macOS to return cached memory
to the free pool. It may ask for an administrator password. Swap is not cleared by this action.

## Settings

Settings has three tabs: **Launch** for choosing what runs and starting it, **General** for panel
behaviour and integrations, and **Diagnostics** for answer checks, history and the program log.

### Launch

- **Ready-made setup** selects a preset of model, context and cache choices; **Own settings** keeps
  your current choices.
- **Program for the model** selects a compatible engine.
- **Model** selects a downloaded model or a model already found on disk.
- **Conversation length** controls how much text the assistant can keep in mind. Longer context uses more memory.
- **Reading step (prefill)** controls how much text is read at once. A smaller step saves memory but can be slower.
- **Prefix cache** saves the beginning of a conversation on disk so it does not have to be read again for every question.
- **KV compression** stores the conversation memory in fewer bits. Four-bit is the default for MLX; long contexts may lose some answer quality.
- **Saved cache** shows the conversation starts on disk and offers **Clear cache**; the models stay.
- **Connection** shows the local OpenAI address and the `local-hub` opencode provider.

**Run** shows the selected model, program and conversation length, the memory check, and the
**Start** / **Stop** actions.

### General

- **Startup and appearance**: autostart at login and the view shown first.
- **Models and storage**: the folder for downloaded models and a Hugging Face token for gated
  repositories. The token is masked in responses and never written to the log.
- **Runtime and warnings**: the panel port (stop the running model before changing it) and the swap
  warning threshold.
- **Integrations**: **Update opencode** writes a `local-hub` provider into `~/.config/opencode/` using
  the model and context selected on the Launch tab, keeps other providers and creates a backup first.

**Save settings** is enabled when something changed, and the line beside it says whether the changes
are saved.

### Diagnostics

**Answer check** sends one prompt to the running model. **History** lists the latest engine events.
**Program log** follows the engine output and scrolls inside its card.

## Programs and models

### Install an engine

Press **Install** beside the engine and watch the job log. A successful job changes the row to **Installed** and **Remove** becomes available.

oMLX is installed from the official release wheel into an isolated environment. Its command is exposed at `~/.omlx/bin/omlx`. The installer chooses a wheel matching the panel's Python version and fails with an instruction if the official release does not provide one.

### Download a model

Press **Download** beside a model. The job can be cancelled. An interrupted download resumes from the Hugging Face cache.

### Add a repository

Paste an `owner/repository` name from Hugging Face and press **Add repository**. The panel reads the model configuration first; nothing is downloaded until you press **Download**.

### Use models already on disk

Add a folder, a drive or a single model folder under **Where models live**. The search stops at the first model it meets, so one path adds one model. A model folder normally contains `config.json` and weight files, or `.gguf` files for llama.cpp.

Files placed by hand are never removed by the model's **Remove** action.

## Memory calculator

The calculator on **Programs and models** answers two questions:

1. Which conversation length fits this Mac?
2. What will the same choice look like on another common Apple Silicon configuration?

For ordinary MLX models it counts weights, KV cache, runtime overhead and prefix cache. For an SSD-offload model such as Qwen 4 it counts resident weights in RAM and reports KV pages as SSD cache. The measured prefill peak still has to fit in RAM.

The planning limit is 75% of total RAM. This is a safety margin, not a measured hardware ceiling. **Fits** means the estimate is below that margin; it does not guarantee every prompt will succeed.

## Qwen 4 on a 48 GB Mac

The catalog entry is `mlx-community/Qwen4-35B-A3B-oQ4e-mtp`.

1. Install oMLX.
2. Download Qwen 4.
3. Enable **Trust Remote Code** in oMLX.
4. Keep SSD N-gram offload enabled.
5. Select **196,608 tokens (192k)**.
6. Start and wait for ready.

Measured with oMLX 0.8.6rc1 on a 48 GB Mac:

- 32.8 GiB download.
- About 20.9 GiB resident weights with SSD N-gram offload.
- 23.5 GiB peak model memory at 192k.
- About 4.3 GiB SSD cache at 192k.
- About 750 prefill tokens per second in the control run.

The 512k benchmark reached 219,136 verified tokens before the memory limit. The catalog recommends 192k for everyday use. TurboQuant KV 4-bit did not change this model's cache in the tested build and is disabled.

## Stopping and switching

Only one model runs at a time. Press **Stop** before starting another model. Closing the application window stops the panel and the engine.

If an engine crashes, the supervisor restarts it at most three times in ten minutes. The event history and program log show what happened.

## Where files live

For a clone, the data folder is the project folder. For the application it is:

```text
~/Library/Application Support/Local LLM Hub
```

Important files:

- `config/registry.json` — engines, models and presets.
- `config/settings.json` — panel settings and optional token.
- `logs/panel.out` — panel output.
- `logs/history.jsonl` — engine events.
- `logs/jobs/` — install and uninstall jobs.
- `window/interpreter.txt` — the Python path remembered by the application.

See [troubleshooting](troubleshooting.md) when a row, job or engine does not behave as expected.
