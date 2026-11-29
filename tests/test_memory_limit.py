"""Who trims the context: the engine that will really run, and no other.

`app.memory_limit` is the server's own decision before a start, and `Supervisor._preset_view` decides
which engine a preset carries. Both are about one thing: the request must name the engine it means.
"""
from pathlib import Path
from types import SimpleNamespace

import pytest

from llm_hub import preflight
from llm_hub.app import memory_limit
from llm_hub.config import Engine, Model, Registry
from llm_hub.supervisor import Supervisor

GIB = 2 ** 30


@pytest.fixture
def registry(monkeypatch, tmp_path):
    # 18 GiB of weights and 20 KiB of KV cache per token: 262k does not fit a 32 GB Mac.
    monkeypatch.setattr(preflight, "_weights_bytes", lambda m: 18 * GIB)
    monkeypatch.setattr(preflight, "_kv_bytes_per_token", lambda m: 20 * 1024)
    folder = tmp_path / "model"
    folder.mkdir()
    mlx = Engine(key="mlx", label="MLX", binary=tmp_path / "mlx",
                 ctx_choices=[32768, 65536, 131072, 262144], prefill_choices=[512])
    other = Engine(key="mlx-lm", label="MLX LM server", binary=tmp_path / "mlx-lm",
                   ctx_choices=[], prefill_choices=[])
    model = Model(key="demo", label="Demo", engine="mlx", repo=None, path=folder, mmproj=None,
                  notes="", engines=["mlx", "mlx-lm"])
    reg = Registry(port=8000, ui_port=8765, autostart=False, default={},
                   engines={"mlx": mlx, "mlx-lm": other}, models={"demo": model})
    return reg


def test_a_context_that_does_not_fit_is_trimmed(registry):
    opts, note = memory_limit(registry, "demo", {"ctx": 262144}, total=32)
    assert opts["ctx"] < 262144 and "does not fit" in note


def test_a_server_that_ignores_the_context_is_left_alone(registry):
    """mlx-lm has no context choices: trimming for it would report a limit that is not in play."""
    opts, note = memory_limit(registry, "demo", {"ctx": 262144, "engine": "mlx-lm"}, total=32)
    assert opts == {"ctx": 262144, "engine": "mlx-lm"} and note is None


def test_without_a_chosen_engine_the_models_own_engine_decides(registry):
    opts, note = memory_limit(registry, "demo", {"ctx": 262144}, total=32)
    assert "ctx" in opts and note


def test_an_unknown_engine_is_not_trimmed_for(registry):
    opts, note = memory_limit(registry, "demo", {"ctx": 262144, "engine": "gone"}, total=32)
    assert note is None


def test_a_missing_model_or_memory_reading_is_not_a_failure(registry):
    assert memory_limit(registry, "nope", {"ctx": 262144}, total=32) == ({"ctx": 262144}, None)
    assert memory_limit(registry, "demo", {"ctx": 262144}, total=None) == ({"ctx": 262144}, None)


def test_a_preset_carries_the_engine_of_its_own_model(registry, tmp_path):
    """The engine of the last start does not leak into a preset: the preset belongs to its model."""
    registry.presets = {"coding": {"label": "Coding", "model": "demo", "ctx": 131072}}
    sup = Supervisor(registry)
    sup.engine_key = "mlx-lm"  # a model ran on another server a minute ago
    view = sup.catalog()["presets"]["coding"]
    assert view["engine"] == "mlx"
