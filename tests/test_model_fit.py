"""Model-fit calculator: declared sizes, SSD offload and common Mac configurations."""
from pathlib import Path

from llm_hub import preflight
from llm_hub.config import load
from llm_hub.hardware import COMMON_CONFIGURATIONS


def qwen4():
    reg = load(Path(__file__).resolve().parents[1] / "config" / "registry.json")
    return reg.models["qwen4-35b-a3b-oq4e-mtp"]


def test_declared_size_works_before_download(monkeypatch):
    monkeypatch.setattr(preflight, "_weights_bytes", lambda model: None)
    model = qwen4()
    out = preflight.recommend_context(
        model, model.memory["context_choices"], total_gib=48, engine_key="omlx"
    )
    assert out["ok"] and out["fits"] and out["ctx"] == 196608


def test_ssd_offload_moves_kv_out_of_ram(monkeypatch):
    monkeypatch.setattr(preflight, "_weights_bytes", lambda model: None)
    model = qwen4()
    offloaded = preflight.memory_breakdown(model, 196608, engine_key="omlx")
    resident = preflight.memory_breakdown(model, 196608, engine_key="omlx", ssd_offload=False)
    assert offloaded["resident_weights_gib"] == 20.9
    assert offloaded["kv_ram_gib"] == 0
    assert offloaded["ssd_cache_gib"] > 0
    assert offloaded["peak_gib"] < resident["peak_gib"]


def test_fit_matrix_covers_current_and_common_macs(monkeypatch):
    monkeypatch.setattr(preflight, "_weights_bytes", lambda model: None)
    current = {"key": "current", "label": "This Mac", "ram_gib": 48, "current": True}
    out = preflight.fit_matrix(qwen4(), "omlx", current, COMMON_CONFIGURATIONS)
    assert out["ok"] and len(out["rows"]) == 1 + len(COMMON_CONFIGURATIONS)
    rows = {row["key"]: row for row in out["rows"]}
    assert rows["current"]["ctx"] == 196608
    assert rows["base-16"]["verdict"] == "too-small"
    assert rows["base-pro-24"]["verdict"] == "too-small"
    assert rows["max-64"]["ctx"] == 524288
    assert rows["ultra-128"]["ctx"] == 1048576
    assert "resident weights" in out["formula"]
