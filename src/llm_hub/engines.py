"""Engine adapters: how to start an engine and how to check it is ready.

An engine whose record in the registry carries `launch` and `health` needs no Python at all: the
GenericAdapter builds its command and finds its health address from that record. A class in
ADAPTERS is only for an engine that cannot say what it needs in a record - MLX wants environment
variables and an optional KV flag, llama.cpp wants the multimodal projector beside the weights.
"""
import json
import os
import shutil
import urllib.request
from pathlib import Path

from .config import APC_DIR, OMLX_DIR, Engine, Model
from .storage import atomic_write_json


def binary_path(engine: Engine) -> Path:
    """Find a brew engine in Homebrew, the oMLX app shim, or its recorded path."""
    raw = getattr(engine, "binary", None)
    if not raw:
        return raw
    binary = Path(raw)
    if binary.exists():
        return binary
    if (getattr(engine, "install", {}) or {}).get("kind") == "brew":
        found = shutil.which(binary.name)
        if found:
            return Path(found)
        shim = Path.home() / ".omlx" / "bin" / binary.name
        if shim.exists():
            return shim
    return binary


class Adapter:
    def __init__(self, engine: Engine, port: int):
        self.engine = engine
        self.port = port

    def prepare(self, model: Model, opts: dict) -> None:
        """Write settings the engine reads from a file before it is launched."""

    def build_command(self, model: Model, opts: dict) -> tuple[list[str], dict]:
        raise NotImplementedError

    def health_url(self) -> str:
        return f"http://127.0.0.1:{self.port}/health"

    def ready(self) -> tuple[bool, str | None]:
        """Return (is_ready, loaded_model_id or None)."""
        try:
            with urllib.request.urlopen(self.health_url(), timeout=2) as r:
                body = r.read()
        except Exception:
            return False, None
        try:
            d = json.loads(body or b"{}")
        except ValueError:
            d = {}
        if not isinstance(d, dict):
            d = {}
        if self.engine.ready == "http_ok":
            # The server answered at all: that is what "ready" means for an engine that does not
            # report its state. Used by servers that keep /health minimal.
            return True, None
        if self.engine.ready == "model_ready" or "model_ready" in d:  # mlx_vlm
            return bool(d.get("model_ready")), d.get("loaded_model")
        return d.get("status") == "ok", None

    def load_error(self) -> str | None:
        """Model loading error text from /health, if the engine reports one."""
        try:
            with urllib.request.urlopen(self.health_url(), timeout=2) as r:
                d = json.load(r)
        except Exception:
            return None
        failures = d.get("preload_failures") or {}
        for f in failures.values():
            if f.get("error"):
                return str(f["error"]).strip().splitlines()[0][:300]
        return None

    def chat_model_id(self, model: Model, loaded: str | None) -> str:
        return loaded or str(model.resolve())


class MLXAdapter(Adapter):
    def build_command(self, model, opts):
        apc = bool(opts.get("apc", True))
        env = dict(os.environ)
        env.update({
            "APC_ENABLED": "1" if apc else "0",
            "APC_DISK_ENABLED": "1",
            "APC_DISK_PATH": str(APC_DIR),
            "APC_DISK_MAX_GB": str(opts.get("apc_disk_gb", 10)),
            "APC_MEMORY_MAX_GB": str(opts.get("apc_mem_gb", 6)),
            "MLX_VLM_TOKEN_QUEUE_TIMEOUT": "3600",
        })
        argv = [
            # The server listens on 0.0.0.0 unless it is told otherwise, which would put an API without
            # a password on the whole local network. This Mac only, like every other engine here.
            str(binary_path(self.engine)), "--model", str(model.resolve()),
            "--host", "127.0.0.1", "--port", str(self.port),
            "--max-kv-size", str(opts["ctx"]), "--max-num-seqs", "1",
            "--prefill-step-size", str(opts.get("prefill", 512)),
        ]
        if opts.get("kv_bits"):
            # Quantize the KV cache: 8 or 4 bits. Short conversations stay in full precision (server default).
            argv += ["--kv-bits", str(int(opts["kv_bits"]))]
        return argv, env


class LlamaCppAdapter(Adapter):
    def build_command(self, model, opts):
        env = dict(os.environ)
        argv = [
            str(binary_path(self.engine)), "-m", str(model.resolve()),
            "-c", str(opts["ctx"]), "-ngl", str(opts.get("ngl", 999)),
            "-fa", "on", "--parallel", "1",
            "--host", "127.0.0.1", "--port", str(self.port),
        ]
        if model.mmproj and model.mmproj.exists():
            argv += ["--mmproj", str(model.mmproj)]
        return argv, env

    def chat_model_id(self, model, loaded):
        return model.key


class OMLXAdapter(Adapter):
    """oMLX discovers models from a directory and loads them on demand."""

    @staticmethod
    def model_dir(model: Model) -> Path | None:
        resolved = model.resolve()
        if resolved is None:
            return None
        # Scan the HF cache repository root so oMLX keeps its route-safe repository id.
        return resolved.parent.parent if resolved.parent.name == "snapshots" else resolved

    @staticmethod
    def api_model_id(model: Model) -> str:
        resolved = model.resolve()
        if resolved is None:
            return model.key
        if resolved.parent.name == "snapshots":
            cache_name = resolved.parent.parent.name
            if cache_name.startswith("models--"):
                encoded = cache_name[len("models--"):]
                parts = encoded.split("--")
                if len(parts) > 1:
                    return f"{parts[0]}--{'--'.join(parts[1:])}"
        return resolved.name

    def prepare(self, model, opts):
        """Put the model's oMLX settings in the panel's own oMLX profile.

        oMLX reads per-model options from model_settings.json under --base-path. The panel runs
        oMLX with an isolated base-path, so the settings a person made in oMLX's own window
        (~/.omlx) never reach it: trust_remote_code, SSD offload and the chosen context have to
        be written here before the server starts.
        """
        wanted = dict((model.engine_settings or {}).get("omlx") or {})
        if opts.get("ctx"):
            wanted["max_context_window"] = int(opts["ctx"])
        if not wanted:
            return
        path = OMLX_DIR / "model_settings.json"
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            data = {}
        if not isinstance(data, dict):
            data = {}
        if not isinstance(data.get("models"), dict):
            data["models"] = {}
        try:
            version = int(data.get("version", 4))
        except (TypeError, ValueError):
            version = 4
        data["version"] = max(version, 4)
        model_id = self.api_model_id(model)
        entry = data["models"].get(model_id)
        if not isinstance(entry, dict):
            entry = {}
        entry.update(wanted)
        data["models"][model_id] = entry
        atomic_write_json(path, data)

    def build_command(self, model, opts):
        resolved = self.model_dir(model)
        argv = [
            str(binary_path(self.engine)), "serve",
            "--model-dir", str(resolved),
            "--host", "127.0.0.1", "--port", str(self.port),
            "--base-path", str(OMLX_DIR),
            "--max-concurrent-requests", "1",
            "--headless",
        ]
        if opts.get("apc", True):
            argv += [
                "--paged-ssd-cache-dir", str(APC_DIR),
                "--paged-ssd-cache-max-size", f"{opts.get('apc_disk_gb', 10)}GB",
                "--hot-cache-max-size", f"{opts.get('apc_mem_gb', 6)}GB",
            ]
        else:
            argv.append("--no-cache")
        return argv, dict(os.environ)

    def chat_model_id(self, model, loaded):
        return loaded or self.api_model_id(model)


class StrataAdapter(Adapter):
    """Strata Terminal: serve a prepared launch profile in the foreground on the hub's port."""

    def build_command(self, model, opts):
        settings = (model.engine_settings or {}).get("strata") or {}
        profile = Path(os.path.expanduser(str(settings.get("profile") or "")))
        argv = [
            str(binary_path(self.engine)), "serve",
            "--profile", str(profile),
            "--host", "127.0.0.1", "--port", str(self.port),
            "--quiet",
        ]
        return argv, dict(os.environ)

    def chat_model_id(self, model, loaded):
        settings = (model.engine_settings or {}).get("strata") or {}
        return loaded or settings.get("model_id") or model.key


class GenericAdapter(Adapter):
    """An engine described by its record: `launch` is the command, `health` its ready address.

    Placeholders in `launch`: {binary}, {port}, {ctx}, {model}, {prefill}, {model_key}. A part of
    the command that may not apply is written as a group, {"if": "kv_bits", "args": [...]}, and is
    left out when that value is empty. A token that resolves to nothing is dropped, so an engine
    can point the same record at an optional flag.
    """

    def values(self, model: Model, opts: dict) -> dict:
        resolved = model.resolve()
        return {
            "binary": str(binary_path(self.engine)), "port": str(self.port), "ctx": str(opts.get("ctx")),
            "model": str(resolved) if resolved else "", "model_key": model.key,
            "prefill": str(opts.get("prefill", 512)), "kv_bits": str(opts.get("kv_bits") or ""),
            "ngl": str(opts.get("ngl", 999)),
        }

    def build_command(self, model, opts):
        values = self.values(model, opts)
        argv: list[str] = []
        for item in self.engine.launch:
            if isinstance(item, dict):
                if values.get(str(item.get("if", "")), ""):
                    argv += [str(a).format(**values) for a in item.get("args", [])]
                continue
            argv.append(str(item).format(**values))
        # A placeholder with no value leaves an empty token behind; the flag it belonged to would
        # then take the next flag as its argument, so the empty token goes.
        return [a for a in argv if a != ""], dict(os.environ)

    def health_url(self) -> str:
        if not self.engine.health:
            return super().health_url()
        return self.engine.health.format(port=self.port)


ADAPTERS = {"mlx": MLXAdapter, "llamacpp": LlamaCppAdapter, "omlx": OMLXAdapter, "strata": StrataAdapter}


def make_adapter(engine: Engine, port: int) -> Adapter:
    """The adapter for this engine: its own class when it has one, its record otherwise."""
    return ADAPTERS.get(engine.key, GenericAdapter)(engine, port)
