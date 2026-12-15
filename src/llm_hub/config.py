"""Load the registry of models, engines and presets from config/registry.json.

Models found in user folders (model_dirs) are added on top of the registry.

Two folders matter. ROOT holds the code and the files that ship with it; HOME holds
everything the panel writes. They are the same folder when the panel runs from a clone.
LLM_HUB_HOME moves the second one, which is what an application bundle needs: the code
sits inside a read-only .app, the data belongs in Application Support.
"""
import json
import os
import shutil
from dataclasses import dataclass, field
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def shipped_registry(root: Path = ROOT) -> Path:
    """The registry this version ships, found wherever the code happens to sit.

    In a clone it is `ROOT/config/registry.json`. Inside an application bundle the package lives in
    `Contents/Resources/llm_hub`, so `ROOT` there is `Contents` and the file copied beside the package
    is the one to read: the folder above the package is checked before giving up.
    """
    beside_package = Path(__file__).resolve().parent.parent / "config" / "registry.json"
    in_code_folder = Path(root) / "config" / "registry.json"
    for candidate in (in_code_folder, beside_package):
        if candidate.exists():
            return candidate
    return in_code_folder


def home() -> Path:
    """Folder for the files the panel writes: settings, logs, cache, installed programs."""
    return Path(os.environ.get("LLM_HUB_HOME", ROOT)).expanduser()


HOME = home()


def registry_path(root: Path = ROOT, data: Path | None = None) -> Path:
    """Where the registry is read from and written to.

    LLM_HUB_REGISTRY wins. Otherwise a data folder outside the code gets one copy of the
    registry that shipped with this version, and later runs keep the user's edits to it.
    """
    override = os.environ.get("LLM_HUB_REGISTRY")
    if override:
        return Path(override)
    shipped = shipped_registry(root)
    folder = home() if data is None else Path(data)
    if folder.resolve() == Path(root).resolve() or folder.resolve() == shipped.parent.parent.resolve():
        return shipped
    target = folder / "config" / "registry.json"
    if not target.exists() and shipped.exists():
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(shipped, target)
    return target


REGISTRY_PATH = registry_path()
LOG_DIR = HOME / "logs"
CACHE_DIR = HOME / "cache"
HISTORY_PATH = LOG_DIR / "history.jsonl"
OPENCODE_CONFIG = Path.home() / ".config" / "opencode" / "opencode.jsonc"
USER_MODELS_PATH = HOME / "config" / "user_models.json"  # models added from Hugging Face (not in git)


def apc_dir() -> Path:
    """Folder for the engine's prefix cache: inside the data folder unless LLM_HUB_APC_DIR moves it.

    The engine, the disk-usage reading and Clear cache all use this one answer, so the
    panel can never report a folder that the engine is not writing to.
    """
    return Path(os.environ.get("LLM_HUB_APC_DIR", CACHE_DIR / "apc")).expanduser()


APC_DIR = apc_dir()
OMLX_DIR = CACHE_DIR / "omlx"


def _expand(p: str | None, data: Path | None = None, code: Path | None = None) -> Path | None:
    """Expand ~ and resolve a relative path in the registry.

    `./...` is relative to the data folder, which is where an installed program belongs.
    When only the folder that holds the code has that path, the code folder wins: that is how
    the application window finds the engines of the clone it was built from while keeping its
    settings, logs and cache in Application Support.
    """
    if not p:
        return None
    if not p.startswith("./"):
        return Path(os.path.expanduser(p))
    data = home() if data is None else Path(data)
    code = ROOT if code is None else Path(code)
    wanted = data / p[2:]
    if wanted.exists() or data.resolve() == code.resolve():
        return wanted
    shipped = code / p[2:]
    return shipped if shipped.exists() else wanted


@dataclass
class Model:
    key: str
    label: str
    engine: str
    repo: str | None           # Hugging Face repository id, used for downloads
    path: Path | None          # explicit path to the files
    mmproj: Path | None
    notes: str
    found: Path | None = None  # path found by scanning model folders
    origin: str = "registry"   # registry | folder
    simple: dict | None = None  # optional block for the Simple view: size, about, recommended
    sampling: dict | None = None  # {'default': mode, 'modes': {mode: {temperature, top_p, top_k, presence_penalty}}}
    memory: dict | None = None  # measured overhead per context length: {'overhead_gib': {ctx: GiB}}
    engine_settings: dict | None = None  # per-engine file settings, e.g. {'omlx': {'trust_remote_code': True}}
    # Every engine that can run these files. An MLX 4-bit folder runs on the MLX server, on mlx-lm
    # and on any other engine that reads the same format; a GGUF runs on llama.cpp only. Empty means
    # "just `engine`", so a record from an older version keeps working.
    engines: list[str] = field(default_factory=list)

    @property
    def engine_list(self) -> list[str]:
        return self.engines or [self.engine]

    def runs_on(self, engine_key: str) -> bool:
        return engine_key in self.engine_list

    def resolve(self) -> Path | None:
        """Path to the model files: explicit path, folder scan result, or Hugging Face cache snapshot."""
        if self.path and self.path.exists():
            return self.path
        if self.found and self.found.exists():
            return self.found
        if self.repo:
            from huggingface_hub import snapshot_download
            from .settings import all_hf_roots
            for root in all_hf_roots():
                try:
                    return Path(snapshot_download(self.repo, local_files_only=True, cache_dir=str(root)))
                except Exception:
                    continue
        return None

    @property
    def exists(self) -> bool:
        return self.resolve() is not None

    @property
    def in_hf_cache(self) -> bool:
        from .settings import all_hf_roots
        p = self.resolve()
        return bool(p) and any(str(p).startswith(str(r)) for r in all_hf_roots())


@dataclass
class Engine:
    """One way to run a model, described by its record in the registry.

    `install` and `uninstall` say how the program gets onto this Mac and how it leaves again:
    {"kind": "pip", "spec": "...", "packages": [...]}, {"kind": "source", "repo": "...", ...} or
    {"kind": "folder", "path": "..."}. Nothing about a new engine is written in Python while the
    record covers it: the panel installs it, starts it and checks it from the registry alone.

    `launch` is the command that starts the server, with {binary}, {port}, {ctx}, {model} and
    {prefill} filled in. `health` is the address that answers when the server is ready, and `ready`
    says how to read that answer: "status_ok" for {"status": "ok"}, "model_ready" for the MLX
    server's {"model_ready": true}, "http_ok" for any answer at all.
    """

    key: str
    label: str
    binary: Path
    ctx_choices: list[int]
    prefill_choices: list[int]
    note: str = ""
    install: dict = field(default_factory=dict)
    uninstall: dict = field(default_factory=dict)
    launch: list[str] = field(default_factory=list)
    health: str = ""
    ready: str = "status_ok"
    experimental: bool = False
    min_macos: str | None = None


@dataclass
class Registry:
    port: int
    ui_port: int
    autostart: bool
    default: dict
    presets: dict[str, dict] = field(default_factory=dict)
    engines: dict[str, Engine] = field(default_factory=dict)
    models: dict[str, Model] = field(default_factory=dict)
    base_models: dict[str, Model] = field(default_factory=dict)
    model_dirs: list[str] = field(default_factory=list)

    def refresh_discovered(self) -> int:
        """Recompute models: registry plus models found in folders. Returns the number found."""
        from .localscan import scan, matches_repo
        found = scan(self.model_dirs)
        merged = {k: m for k, m in self.base_models.items()}
        # registry models located in found folders get their path
        for m in merged.values():
            if m.repo and not (m.path and m.path.exists()):
                m.found = None
                for f in found:
                    if m.engine == f["engine"] and matches_repo(f["path"], m.repo):
                        m.found = Path(f["path"])
                        break
        known_paths = {str(m.found) for m in merged.values() if m.found} | \
                      {str(m.path) for m in merged.values() if m.path}
        for f in found:
            if f["path"] in known_paths or f["engine"] not in self.engines:
                continue
            merged[f["key"]] = Model(
                key=f["key"], label=f["label"], engine=f["engine"], repo=None,
                path=Path(f["path"]), mmproj=Path(f["mmproj"]) if f["mmproj"] else None,
                notes=f"Found in folder {f['from']}", origin="folder",
            )
        self.models = merged
        return len(found)


def load_user_models(path: Path = USER_MODELS_PATH) -> list[dict]:
    """Models the user added by repository name. A missing or broken file means an empty list."""
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    return data if isinstance(data, list) else []


def save_user_models(items: list[dict], path: Path = USER_MODELS_PATH) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(items, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    tmp.replace(path)


SAMPLING_KEYS = ("temperature", "top_p", "top_k", "presence_penalty", "min_p")


def sampling_params(model, mode: str | None = None) -> dict:
    """Sampling parameters for a model's mode (default mode if none is given). Empty if the model has no modes."""
    cfg = getattr(model, "sampling", None) or {}
    modes = cfg.get("modes") or {}
    if not modes:
        return {}
    key = mode if mode in modes else cfg.get("default")
    if key not in modes:
        return {}
    return {k: v for k, v in modes[key].items() if k in SAMPLING_KEYS}


def registry_stamp(path: Path = REGISTRY_PATH, user_path: Path = USER_MODELS_PATH) -> tuple:
    """Modification times of the registry files; a change means the registry should be reloaded."""
    return tuple(Path(p).stat().st_mtime_ns if Path(p).exists() else 0 for p in (path, user_path))


def reload_into(reg: "Registry", path: Path = REGISTRY_PATH, user_path: Path = USER_MODELS_PATH,
                preserve: tuple[str, ...] = ()) -> None:
    """Re-read the registry while keeping runtime choices that do not live in the file."""
    kept = {name: getattr(reg, name) for name in preserve}
    fresh = load(path, user_path)
    vars(reg).update(vars(fresh))
    for name, value in kept.items():
        setattr(reg, name, value)


# The fields of an engine that are knowledge, not a person's choice: how it installs, how it starts,
# how it says it is ready. A data folder keeps the registry it was given, so a new version of the
# panel has to be able to teach that copy about an engine field it has never seen.
ENGINE_FIELDS = ("label", "binary", "ctx_choices", "prefill_choices", "note", "install", "uninstall",
                 "launch", "health", "ready", "experimental", "min_macos")


# The same for a model: which engines can run its files, and the notes and defaults that come with
# the record. A path, a found folder and a person's own model are never touched.
MODEL_FIELDS = ("label", "engines", "simple", "sampling", "memory", "engine_settings", "notes")


def _merge_models(data: dict, shipped: dict) -> None:
    models = data.setdefault("models", {})
    for key, record in (shipped.get("models") or {}).items():
        here = models.get(key)
        if not isinstance(here, dict):
            models[key] = record  # a new version may add a model to the installed catalog
            continue
        for field in MODEL_FIELDS:
            if field in record and field not in here:
                here[field] = record[field]


# Fields that describe the engine itself: what a person cannot usefully edit, and what a new
# version has to deliver into a data folder that was created by an older one.
ENGINE_KNOWLEDGE = ("label", "note", "install", "uninstall", "launch", "health", "ready", "experimental",
                   "min_macos")


def _merge_engines(data: dict, shipped_path: Path) -> None:
    """Teach an older data copy what this version knows: missing fields, and newer recipes.

    Missing fields are added - that is how an installed application gains an engine the new version
    ships. A recipe that already exists is replaced, because a command, an address or an install step
    is the version's knowledge and not the person's choice: without that, an updated formula or flag
    would never reach a data folder. The paths and the offered context lengths stay as they are, since
    those describe the machine the panel runs on.
    """
    shipped_path = Path(shipped_path)
    if not shipped_path.exists():
        return
    try:
        shipped = json.loads(shipped_path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return
    engines = data.setdefault("engines", {})
    for key, record in (shipped.get("engines") or {}).items():
        here = engines.setdefault(key, {})
        for field in ENGINE_FIELDS:
            if field not in record:
                continue
            if field in ENGINE_KNOWLEDGE or field not in here:
                here[field] = record[field]
    _merge_models(data, shipped)


def load(path: Path = REGISTRY_PATH, user_path: Path = USER_MODELS_PATH) -> Registry:
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    shipped = shipped_registry()
    # Only the panel's own registry is taught what this version knows: a file handed in by a caller
    # (a test, a script) is read as it is, and the shipped file never merges into itself.
    if Path(path).resolve() == Path(REGISTRY_PATH).resolve() and Path(path).resolve() != shipped.resolve():
        _merge_engines(data, shipped)
    engines = {
        k: Engine(
            k, v["label"], _expand(v["binary"]), v.get("ctx_choices", []), v.get("prefill_choices", []),
            note=v.get("note", ""), install=v.get("install") or {}, uninstall=v.get("uninstall") or {},
            launch=list(v.get("launch") or []), health=v.get("health", ""),
            ready=v.get("ready", "status_ok"), experimental=bool(v.get("experimental")),
            min_macos=v.get("min_macos"),
        )
        for k, v in data["engines"].items()
    }
    base = {}
    for k, v in data["models"].items():
        if v["engine"] not in engines:
            # A registry from a newer version, or a hand-edited file: skipping the model keeps the
            # panel usable instead of refusing to start over one line.
            continue
        base[k] = Model(k, v["label"], v["engine"], v.get("repo"), _expand(v.get("path")),
                        _expand(v.get("mmproj")), v.get("notes", ""),
                        simple=v.get("simple"), sampling=v.get("sampling"),
                        memory=v.get("memory"), engine_settings=v.get("engine_settings"),
                        engines=list(v.get("engines") or []))
    for item in load_user_models(user_path):
        if item.get("engine") in engines and item.get("key") and item.get("repo"):
            base[item["key"]] = Model(item["key"], item.get("label", item["key"]), item["engine"],
                                      item["repo"], None, None, item.get("notes", ""))
    reg = Registry(
        port=int(data.get("port", 8000)),
        ui_port=int(data.get("ui_port", 8765)),
        autostart=bool(data.get("autostart", False)),
        default=data.get("default", {}),
        presets=data.get("presets", {}),
        engines=engines,
        base_models=base,
        model_dirs=list(data.get("model_dirs", [])),
    )
    reg.refresh_discovered()
    return reg


def save_model_dirs(dirs: list[str], path: Path = REGISTRY_PATH) -> None:
    """Write the folder list to registry.json, leaving other fields untouched."""
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    data["model_dirs"] = dirs
    tmp = Path(str(path) + ".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    tmp.replace(path)
