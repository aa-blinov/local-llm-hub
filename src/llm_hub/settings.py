"""Application settings, stored in config/settings.json (never committed to git).

Fields:
  autostart      — start the panel at login (reflects the installed launchd agent)
  start_view     — section to open first: simple | status | panel | components
  download_dir   — folder for new model downloads; empty = default Hugging Face cache
  hf_token       — Hugging Face token for gated models; empty = not used
  swap_warn_gb   — swap size above which a warning is shown
  engine_port    — the port the program listens on; opencode is pointed at it, and another program
                   on 8000 is a reason to change it rather than a dead end
  theme          — system | dark | light. Kept here so it survives a new port, which is how the window
                   starts the panel: `localStorage` belongs to the address, and the address changes.
"""
import json
import os
from pathlib import Path

from .config import HOME
from .storage import atomic_write_json

SETTINGS_PATH = HOME / "config" / "settings.json"
DEFAULT_HF_HUB = Path(os.environ.get("HF_HOME", Path.home() / ".cache" / "huggingface")) / "hub"
DEFAULTS = {
    "autostart": False,
    "start_view": "simple",
    "download_dir": "",
    "hf_token": "",
    "swap_warn_gb": 12,
    "engine_port": 8000,
    "theme": "system",  # system | dark | light, kept here because the window changes its port
}


def load() -> dict:
    data = dict(DEFAULTS)
    if SETTINGS_PATH.exists():
        try:
            data.update(json.loads(SETTINGS_PATH.read_text(encoding="utf-8")))
        except (ValueError, OSError):
            pass
    return data


def save(changes: dict) -> dict:
    data = load()
    for k, v in changes.items():
        if k in DEFAULTS and k != "autostart":  # autostart lives in the launchd agent file, not here
            data[k] = v
    data["swap_warn_gb"] = float(data["swap_warn_gb"])
    if data["start_view"] not in ("simple", "status", "panel", "components"):
        data["start_view"] = "simple"
    if data.get("theme") not in ("system", "dark", "light"):
        data["theme"] = "system"
    try:
        data["engine_port"] = int(data.get("engine_port") or 8000)
    except (TypeError, ValueError):
        # A hand-edited file is a reason to use the usual port, not a reason to refuse to save.
        data["engine_port"] = 8000
    if not 1024 <= data["engine_port"] <= 65535:
        data["engine_port"] = 8000
    atomic_write_json(SETTINGS_PATH, data, 0o600)  # the file may contain the token
    return data


def public(data: dict) -> dict:
    """The settings shape safe to send to the page."""
    out = dict(data)
    out["hf_token"] = "••••" if out.get("hf_token") else ""
    return out


def hf_cache_root() -> Path:
    """Folder that holds Hugging Face models: the custom one if set, otherwise the default cache."""
    d = load().get("download_dir", "")
    return Path(os.path.expanduser(d)) if d else DEFAULT_HF_HUB


def all_hf_roots() -> list[Path]:
    """All folders searched for models: the user-selected one and the default cache, without duplicates."""
    roots = [hf_cache_root()]
    if DEFAULT_HF_HUB not in roots:
        roots.append(DEFAULT_HF_HUB)
    return roots


def hf_token() -> str | None:
    t = load().get("hf_token", "")
    return t or None
