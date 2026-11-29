"""The prefix cache folder and the disk-usage reading that reports it.

The engine writes its prefix cache into the project folder, and the panel reads the same
folder for the status line and for Clear cache. A hard-coded path once made the two
disagree, which meant an empty cache was reported as full and the disk was not freed.
"""
import importlib
import threading
from pathlib import Path
from types import SimpleNamespace

from llm_hub import config, engines, supervisor
from llm_hub.engines import MLXAdapter


def test_prefix_cache_folder_follows_the_variable(monkeypatch, tmp_path):
    monkeypatch.setenv("LLM_HUB_APC_DIR", str(tmp_path / "elsewhere" / "apc"))
    assert config.apc_dir() == tmp_path / "elsewhere" / "apc"


def test_prefix_cache_defaults_to_the_project_folder(monkeypatch):
    monkeypatch.delenv("LLM_HUB_APC_DIR", raising=False)
    assert config.apc_dir() == config.CACHE_DIR / "apc"
    assert Path(config.apc_dir()).is_absolute()


def test_engine_and_panel_agree_on_the_folder():
    adapter = MLXAdapter(SimpleNamespace(binary="mlx_vlm.server"), 8000)
    model = SimpleNamespace(resolve=lambda: "/models/ornith")
    _, env = adapter.build_command(model, {"ctx": 32768})
    assert env["APC_DISK_PATH"] == str(config.APC_DIR)
    assert Path(env["APC_DISK_PATH"]).is_absolute()


def test_engine_takes_the_folder_from_the_config(monkeypatch, tmp_path):
    """No path of its own: a hard-coded "~/local-llm-hub/cache/apc" broke clones under another name."""
    moved = tmp_path / "moved-cache"
    monkeypatch.setattr(config, "APC_DIR", moved)
    try:
        reloaded = importlib.reload(engines)
        adapter = reloaded.MLXAdapter(SimpleNamespace(binary="mlx_vlm.server"), 8000)
        model = SimpleNamespace(resolve=lambda: "/models/ornith")
        _, env = adapter.build_command(model, {"ctx": 32768})
        assert env["APC_DISK_PATH"] == str(moved)
    finally:
        reloaded = importlib.reload(engines)  # back to the folder the rest of the suite sees


def test_cache_size_is_measured_once_per_window(monkeypatch, tmp_path):
    supervisor._du_cache.clear()
    calls = []

    def fake_sh(cmd):
        calls.append(cmd)
        return "2097152\t" + str(tmp_path)  # 2 GiB in KiB

    monkeypatch.setattr(supervisor, "_sh", fake_sh)
    try:
        assert supervisor._du_gib(tmp_path) == 2.0
        assert supervisor._du_gib(tmp_path) == 2.0
        assert len(calls) == 1, "the second poll must not walk the folder again"
        assert supervisor._du_gib(tmp_path, ttl=0.0) == 2.0
        assert len(calls) == 2
    finally:
        supervisor._du_cache.clear()


def test_clear_cache_reports_the_folder_as_empty(monkeypatch, tmp_path):
    cache = tmp_path / "apc"
    cache.mkdir()
    (cache / "blob").write_bytes(b"x")
    monkeypatch.setattr(supervisor, "APC_DIR", cache)
    monkeypatch.setattr(supervisor, "HISTORY_PATH", tmp_path / "history.jsonl")
    monkeypatch.setattr(supervisor, "_sh",
                        lambda cmd: ("5242880" if (cache / "blob").exists() else "0") + "\t" + str(cache))
    supervisor._du_cache.clear()
    try:
        assert supervisor._du_gib(cache) == 5.0  # measured while the cache still held files
        sup = object.__new__(supervisor.Supervisor)  # no watchdog thread in a test
        sup.proc = None
        sup._lock = threading.Lock()
        result = sup.clear_cache()
        assert result["ok"] is True
        assert result["apc_disk_gib"] == 0.0
        assert not (cache / "blob").exists()
    finally:
        supervisor._du_cache.clear()
