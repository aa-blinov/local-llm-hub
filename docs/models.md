# Models and memory

The shipped catalog is intentionally small: each model has a measured or documented role, a compatible engine list and a memory profile. A repository added from the interface is read from its own `config.json`; the measurements below apply to the shipped entries.

## Catalog

| Key | Model | Download | Resident with SSD offload | Engines | Recommended use |
| --- | --- | ---: | ---: | --- | --- |
| `ornith-4bit` | Ornith 1.5 35B-A3B, 4-bit | 18.2 GiB | — | MLX, MLX LM, Rapid-MLX, oMLX | Everyday chat and general work |
| `qwen36-35b-a3b-4bit` | Qwen 3.6 35B-A3B, OptiQ 4-bit | 21.9 GiB | — | MLX, MLX LM, Rapid-MLX, oMLX | Hard coding and answer quality |
| `qwen4-35b-a3b-oq4e-mtp` | Qwen 4 35B-A3B, oQ4e + MTP | 32.8 GiB | 20.9 GiB | oMLX | Flagship coding and long context |
| `qwen4-35b-a3b-strata-compact` | Qwen 4 35B-A3B, Strata Compact v3 | ≈15.3 GiB weights + PLE | SSD expert streaming | Strata | 256k context with lower memory pressure |
| `groot-19b-a3b-optiq4` | Groot 19B-A3B, OptiQ 4-bit | 12.6 GiB | — | MLX, MLX LM, Rapid-MLX, oMLX | Compact and fast coding |
| `kat-coder-v2-optiq4` | KAT-Coder V2.5 Dev, OptiQ 4-bit | 20.4 GiB | — | MLX, MLX LM, Rapid-MLX, oMLX | Coding with instruction tuning |

The speed notes in the interface were measured on the development Mac and are guidance, not a promise for another machine.

## Qwen 4 configuration

Repository: `mlx-community/Qwen4-35B-A3B-oQ4e-mtp`

The model has seven shards and a native context of 1,048,576 tokens. The panel ships a 192k everyday recommendation because it was verified end to end on a 48 GB Apple Silicon Mac.

Required oMLX settings:

```json
{
  "max_context_window": 196608,
  "qwen4_ple_ssd_offload": true,
  "mtp_enabled": true,
  "trust_remote_code": true,
  "turboquant_kv_enabled": false,
  "enable_thinking": false
}
```

`trust_remote_code` is required by the model architecture. SSD N-gram offload keeps the resident weight set near 20.9 GiB instead of the full 32.8 GiB. MTP is part of this build and improves generation throughput.

The panel runs oMLX with its own `--base-path` inside the data folder, so the model settings made in the separate oMLX window (`~/.omlx/model_settings.json`) are not read by that process. Before each start the panel writes the model's `engine_settings.omlx` block from `config/registry.json` into `<data folder>/cache/omlx/model_settings.json`, with `max_context_window` set to the context selected in the panel.

Qwen 4's custom tokenizer also needs oMLX's grammar extra (`xgrammar` and `apache-tvm-ffi`); the panel's wheel recipe installs both into the isolated oMLX environment with `--no-deps`.

## Qwen 4 on Strata

The second Qwen 4 entry is the **Strata Compact v3** build prepared by Strata Terminal:

1. Install Strata in Programs and models (the panel runs the official installer).
2. Prepare the model with Strata Terminal, for example
   `strata launch --family qwen4-35b-a3b --model compact --context 256k --vision off --no-tui`.
   This downloads the Strata engine, the Compact v3 file, the PLE table and the MTP sidecar, and
   writes the launch profile `~/.local/state/strata/launch/compact-256k.json`.
3. The model appears in the panel. The panel serves the prepared profile with
   `strata serve --profile … --host 127.0.0.1 --port <panel port>`, and the macOS menu bar status
   item shows the running model and state on click.

Strata's server settings (engine route, context, KV format) belong to its launch profile; the panel
lists the 256k profile prepared for this model. Changing those settings is done with Strata Terminal
and then by refreshing or restarting the panel.

### Measured results

Measured with oMLX 0.8.6rc1, Python 3.12, Apple Silicon and 48 GB RAM:

| Context | Result |
| --- | --- |
| 196,608 tokens (192k) | HTTP 200; 23.5 GiB peak model memory; about 4.3 GiB SSD cache; about 750 prefill tokens/s |
| 219,136 tokens | HTTP 200 control probe; 23.5 GiB peak model memory; about 725 prefill tokens/s |
| 512,000 tokens requested | Benchmark stopped around 244,832 tokens; 219,136 tokens verified and applied; capped by memory |

The 512k run is not a supported recommendation. The panel therefore offers 192k as the verified everyday choice and marks larger values as estimates.

### TurboQuant KV 4-bit

A control comparison at 192k produced effectively identical results:

| Setting | Prefill | Peak model memory | SSD cache |
| --- | ---: | ---: | ---: |
| TurboQuant KV 4-bit | 749.77 tok/s | 23.536 GB | 8,627,986,960 bytes |
| Control | 749.44 tok/s | 23.536 GB | 8,627,986,944 bytes |

Qwen 4 uses `QSAKVCache`, which preserves auxiliary KV state and was not converted by TurboQuant in this build. The setting remains off.

## How the estimate works

For a normal MLX model:

```text
needed = weights + KV cache + runtime overhead + prefix cache
```

- **Weights** are the model files on disk, or the declared size before download.
- **KV cache** is calculated from full-attention layers, KV heads, head dimensions, context and bytes per element.
- **Runtime overhead** comes from measured points in the registry, interpolated between context sizes. Above the measured range the panel uses a conservative generic curve.
- **Prefix cache** uses the configured cap. The engine is not expected to exceed it, so the full cap is counted.

For an SSD-offload model:

```text
RAM = resident weights + runtime overhead
SSD = KV pages and offloaded tables
```

The estimate uses the higher of steady-state RAM and the measured prefill peak. The prefill peak must stay below 75% of total RAM.

`GET /api/model-fit` applies the same calculation to the current Mac and to common configurations from `hardware.py`. The calculator in Programs and models is a view of that endpoint.

## Context guidance

- Start with the recommended context. A larger value is not automatically better.
- For long documents, prefer 128k or 192k when the model and Mac support them.
- Four-bit KV is a trade-off: it saves memory but can reduce answer quality at long contexts.
- SSD offload reduces resident weights but adds disk traffic. Keep free space for the KV cache.
- If the model reaches the memory limit, lower the context first, then the prefill step.

## Adding a model

Add a record to `config/registry.json` or paste a Hugging Face repository in the interface. A shipped record should include:

- `label`, `engine` or `engines`, and `repo` or `path`.
- A plain-language `notes` line with size and intended use.
- `simple.size_gib` for the download size.
- `simple.resident_size_gib` when an engine offloads weights.
- `memory.overhead_gib` and, when available, `memory.prefill_peak_gib`.
- `memory.context_choices` when the engine does not provide its own list.

Do not copy a personal absolute path into the registry. Use `~` for user folders and `./` for paths inside the panel data folder.
