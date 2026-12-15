"""Registry: the Simple-view block is read per model, and ./ paths resolve against the project folder."""
import json

from llm_hub.config import ROOT, load


def test_simple_block_and_relative_engine_path(tmp_path):
    reg_file = tmp_path / "registry.json"
    reg_file.write_text(json.dumps({
        "port": 8000,
        "ui_port": 8765,
        "engines": {"mlx": {"label": "MLX", "binary": "./.venv/bin/mlx_vlm.server",
                            "ctx_choices": [], "prefill_choices": []}},
        "models": {"demo": {"label": "Demo", "engine": "mlx", "repo": "org/demo",
                            "simple": {"size": "1 GiB", "about": "A demo model."}}},
        "default": {},
        "presets": {},
    }), encoding="utf-8")
    reg = load(reg_file)
    assert reg.models["demo"].simple == {"size": "1 GiB", "about": "A demo model."}
    assert reg.engines["mlx"].binary == ROOT / ".venv" / "bin" / "mlx_vlm.server"


def test_data_copy_learns_new_models_from_a_new_version():
    from llm_hub.config import _merge_models

    data = {"models": {"old": {"label": "Old"}}}
    shipped = {"models": {
        "new": {"label": "New", "engine": "omlx", "engine_settings": {"omlx": {"trust_remote_code": True}}},
        "old": {"label": "Old", "engine": "omlx", "engine_settings": {"omlx": {"trust_remote_code": True}}},
    }}
    _merge_models(data, shipped)
    assert data["models"]["new"]["engine_settings"] == {"omlx": {"trust_remote_code": True}}
    assert data["models"]["old"]["engine_settings"] == {"omlx": {"trust_remote_code": True}}
    assert data["models"]["old"]["label"] == "Old"


def test_qwen4_record_is_an_omlx_model_with_ssd_offload():
    from pathlib import Path

    reg = load(Path(__file__).resolve().parents[1] / "config" / "registry.json")
    model = reg.models["qwen4-35b-a3b-oq4e-mtp"]
    assert model.engine == "omlx" and model.engine_list == ["omlx"]
    assert model.repo == "mlx-community/Qwen4-35B-A3B-oQ4e-mtp"
    assert model.path == Path.home() / ".omlx" / "models" / "Qwen4-35B-A3B-oQ4e-mtp"
    assert model.simple["size_gib"] == 32.8
    assert model.simple["resident_size_gib"] == 20.9
    assert model.memory["ssd_offload_engine"] == "omlx"
    assert model.memory["kv_on_ssd"] is True
    assert 196608 in model.memory["context_choices"]
    omlx = model.engine_settings["omlx"]
    assert omlx["trust_remote_code"] is True
    assert omlx["qwen4_ple_ssd_offload"] is True
    assert omlx["mtp_enabled"] is True and omlx["turboquant_kv_enabled"] is False


def test_model_without_simple_block_is_not_shown_in_simple(tmp_path):
    reg_file = tmp_path / "registry.json"
    reg_file.write_text(json.dumps({
        "port": 8000, "ui_port": 8765,
        "engines": {"mlx": {"label": "MLX", "binary": "/bin/true", "ctx_choices": [], "prefill_choices": []}},
        "models": {"plain": {"label": "Plain", "engine": "mlx", "repo": "org/plain"}},
        "default": {}, "presets": {},
    }), encoding="utf-8")
    assert load(reg_file).models["plain"].simple is None
