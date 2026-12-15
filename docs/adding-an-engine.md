# Adding an engine

The panel installs, starts and stops a program that serves a model. An engine is that program, and
everything the panel knows about it lives in one record in `config/registry.json`. For a program
that runs an OpenAI-compatible server on a port, a record is the whole job: no Python, no new
button, no new branch in the interface.

## The record

```json
"g13": {
  "label": "g13 (Metal, Inkling 2 Mini)",
  "binary": "./.venv/bin/g13",
  "install": {
    "kind": "pip",
    "spec": "g13-engine==1.2.3"
  },
  "uninstall": { "kind": "pip", "packages": ["g13-engine"] },
  "launch": ["{binary}", "serve", "--port", "{port}", "--ctx", "{ctx}", "--model", "{model}"],
  "health": "http://127.0.0.1:{port}/health",
  "ready": "http_ok",
  "note": "g13 serves Inkling 2 Mini; the panel starts it like any other engine",
  "experimental": true,
  "ctx_choices": [32768, 65536, 131072, 262144],
  "prefill_choices": []
}
```

That is enough for Install, Remove, Start, Stop, the log, the state, the context list and the
`opencode` provider block. What each field means:

| Field | What it does |
| --- | --- |
| `label` | the name a person reads in the list |
| `binary` | the program the launcher runs. A path starting with `./` is inside the data folder, so an installed application keeps it in Application Support |
| `install` | how the program gets here. `{"kind": "pip", "spec": "name==version", "packages": [...]}` runs `uv pip install` into the panel's own Python; `{"kind": "source", "repo": "...", "commit": "<full commit>", "target": "...", "cmake": [...], "copy_to": "..."}` fetches and builds one commit; `{"kind": "brew", "tap": "owner/tap", "tap_url": "https://...", "formula": "owner/tap/name"}` (and `"cask": true`) taps and installs a Homebrew program; `{"kind": "wheel", "repo": "owner/repo", "package": "name", "venv": "./.engine/venv", "shim": "~/.engine/bin/name"}` installs an official release wheel into an isolated venv; `{"kind": "installer", "url": "https://.../install.sh"}` downloads and runs the project's official shell installer |
| `uninstall` | how it leaves. `{"kind": "pip", "packages": [...]}`, `{"kind": "brew", "formula": "..."}`, `{"kind": "folder", "path": "..."}`, `{"kind": "paths", "paths": ["~/.local/share/name", "~/.local/bin/name"]}` or `{"kind": "wheel", "venv": "./.engine/venv", "shim": "~/.engine/bin/name"}` |
| `launch` | the command. Placeholders `{binary}`, `{port}`, `{ctx}`, `{model}`, `{prefill}`, `{model_key}`, `{kv_bits}`, `{ngl}` |
| `health` | the address that answers once the server is up. `{port}` is filled in |
| `ready` | how to read that answer: `status_ok` (a `status` word), `model_ready` (the MLX server's `model_ready`), `http_ok` (any answer at all) |
| `note` | the second line of the engine's row: what was installed where |
| `experimental` | draws a badge, so a person knows the engine is new |
| `min_macos` | optional minimum system version, for example `15.0`; Install refuses an older Mac before running the recipe |
| `ctx_choices`, `prefill_choices` | the context lengths and prefill sizes offered in Settings |

A `pip` spec is an exact version from PyPI, `name==version`. When the program exists only as a repository,
the spec is `git+https://host/owner/repo@<full commit>`: a tag or a branch can be moved under a build that
already happened, a commit cannot. A `source` recipe likewise names a full `commit`, never a branch or tag.
`packages` names what to remove again, and it is the same name the spec installs under, so removing an
engine never takes an unrelated package with it.

An optional part of a command is written as a group and left out when its value is empty:

```json
"launch": ["{binary}", "serve", "--port", "{port}",
           { "if": "kv_bits", "args": ["--kv-bits", "{kv_bits}"] }]
```

## A recipe that installs with Homebrew

`{"kind": "brew", "formula": "owner/tap/name"}` is the way to bring in an engine that does not ship on
PyPI. A command that names a tap taps it on the way, so nothing is run by hand.

Homebrew itself is not something the panel installs quietly: while a record asks for it and the Mac
has none, the row reads `needs Homebrew` and the Programs card offers `Install Homebrew`, which
opens Terminal on Homebrew's own installer. Once it is there, the row says nothing more and Install
works as with any other recipe. If a tap repository cannot be inferred from `owner/tap`, set
`tap_url` explicitly.

## A recipe that installs an official wheel

Some projects publish macOS wheels on GitHub Releases but not on PyPI. A `wheel` recipe installs the
latest official wheel matching the Python that runs the panel:

```json
"install": {
  "kind": "wheel",
  "repo": "jundot/omlx",
  "package": "omlx",
  "venv": "./.omlx/venv",
  "shim": "~/.omlx/bin/omlx",
  "extra_packages": ["xgrammar==0.2.9", "apache-tvm-ffi==0.1.11"]
},
"uninstall": {
  "kind": "wheel",
  "venv": "./.omlx/venv",
  "shim": "~/.omlx/bin/omlx"
}
```

The venv and shim use the same path rules as `binary`: `./` is inside the data folder and `~` is the
user's home folder. The installer creates the venv with the panel's interpreter, installs the wheel
with `uv pip`, installs any `extra_packages` with `--no-deps` (oMLX's grammar extra needs xgrammar and
apache-tvm-ffi while carrying its own torch stub), then links the shim to the venv's CLI. Removal
deletes the shim and venv. If the latest release has no wheel for the panel's Python ABI, the job
fails with an instruction instead of falling back to an unverified package.

## The models of an engine

A model points at its engine with `"engine": "g13"` in `config/registry.json`, or is added from the
interface by repository name, where the panel reads the architecture from the files. A model that
downloads from Hugging Face needs `repo`; a model already on disk needs `path`.

A folder of MLX 4-bit weights runs on every engine that reads that format, so a model names them:
`"engines": ["mlx", "mlx-lm", "rapid-mlx"]`. Without that field a model runs on its own `engine`
only, as before. The page offers a model under every engine in the list, and the start request
carries the engine the person picked, so one download is not repeated for each server.

The download is the panel's own: it fetches the repository into the Hugging Face cache and the
engine is pointed at that folder with `{model}`. An engine that insists on pulling its own weights
in its own layout (g13's `g13 pull`, for instance) needs that step in `install`, and its models then
point at the folder that command writes with `path`.

## When a record is not enough

Write an adapter in `src/llm_hub/engines.py` and register it in `ADAPTERS`. The two that exist do
something a record cannot:

- `MLXAdapter` sets the prefix-cache environment (`APC_*`) and passes `--kv-bits` only when the
  person chose a compressed KV cache;
- `LlamaCppAdapter` adds `--mmproj` when the model ships a projector beside its weights.

`make_adapter` prefers a class and falls back to the record, so a new engine starts life as a
record and earns an adapter only if it needs one.

## Checklist

1. Add the record to `config/registry.json` and run `.venv/bin/python -m pytest tests`: the suite
   checks that every engine has a binary, a known install kind and a note.
2. Press Install in Programs and models and watch the log: it is the same log a person sees.
3. Check `/health` answers before the panel calls the engine ready, and check one answer in the
   test chat.
4. Add the entry to `CHANGELOG.md`, and to `DESIGN.md` if the engine changes a decision.
