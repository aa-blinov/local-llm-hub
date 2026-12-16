"""Registry, model discovery and error messages. No network, no models, no macOS commands."""
import json

from llm_hub import config
from llm_hub.localscan import matches_repo, scan


def _registry(tmp_path, models=None, dirs=None):
    data = {
        "port": 8000,
        "ui_port": 8765,
        "autostart": False,
        "default": {"model": "demo", "ctx": 32768},
        "engines": {
            "mlx": {"label": "MLX", "binary": str(tmp_path / "mlx_vlm.server"),
                    "ctx_choices": [32768], "prefill_choices": [512]},
        },
        "models": models or {},
        "model_dirs": dirs or [],
    }
    path = tmp_path / "registry.json"
    path.write_text(json.dumps(data), encoding="utf-8")
    return path


def test_registry_loads_and_missing_model_is_not_existing(tmp_path):
    path = _registry(tmp_path, models={
        "demo": {"label": "Demo", "engine": "mlx", "path": str(tmp_path / "nowhere")},
    })
    reg = config.load(path)
    assert reg.port == 8000
    assert reg.models["demo"].exists is False


def test_a_model_of_an_unknown_engine_is_skipped_not_fatal(tmp_path):
    """A registry from a newer version keeps the panel usable: one unreadable line does not stop it."""
    path = _registry(tmp_path, models={
        "bad": {"label": "Bad", "engine": "nope", "path": "/x"},
        "good": {"label": "Good", "engine": "mlx", "path": "/y"},
    })
    reg = config.load(path)
    assert list(reg.models) == ["good"]


def test_scan_finds_mlx_and_gguf_models(tmp_path):
    mlx = tmp_path / "models" / "Demo-MLX"
    mlx.mkdir(parents=True)
    (mlx / "config.json").write_text("{}", encoding="utf-8")
    (mlx / "model.safetensors").write_bytes(b"")
    gguf = tmp_path / "models" / "gguf"
    gguf.mkdir()
    (gguf / "Demo-Q4.gguf").write_bytes(b"")
    (gguf / "mmproj-Demo.gguf").write_bytes(b"")

    found = scan([str(tmp_path / "models")])
    engines = sorted(f["engine"] for f in found)
    assert engines == ["llamacpp", "mlx"]
    gguf_item = next(f for f in found if f["engine"] == "llamacpp")
    assert gguf_item["mmproj"] is not None  # the vision projector next to the model is found


def test_scan_groups_gguf_shards_into_one_model(tmp_path):
    folder = tmp_path / "gguf"
    folder.mkdir()
    for name in ("Demo-Q4-00001-of-00003.gguf", "Demo-Q4-00002-of-00003.gguf",
                 "Demo-Q4-00003-of-00003.gguf", "mmproj-Demo.gguf"):
        (folder / name).write_bytes(b"")

    found = scan([str(folder)])

    assert len(found) == 1
    assert found[0]["path"].endswith("Demo-Q4-00001-of-00003.gguf")
    assert found[0]["label"] == "Demo-Q4 (GGUF)"
    assert found[0]["mmproj"].endswith("mmproj-Demo.gguf")


def test_matches_repo_both_layouts():
    assert matches_repo("/x/models--ornith-ai--Demo/snapshots/abc", "ornith-ai/Demo")
    assert matches_repo("/x/lmstudio-community/Inkling-GGUF/model.gguf", "lmstudio-community/Inkling-GGUF")
    assert not matches_repo("/x/other/model", "ornith-ai/Demo")


def test_settings_store_token_with_private_permissions(tmp_path, monkeypatch):
    from llm_hub import settings

    monkeypatch.setattr(settings, "SETTINGS_PATH", tmp_path / "settings.json")
    saved = settings.save({"hf_token": "hf_test", "start_view": "nonsense", "swap_warn_gb": 9})
    assert saved["start_view"] == "simple"  # an unknown view is replaced by a safe default
    assert settings.hf_token() == "hf_test"
    assert (tmp_path / "settings.json").stat().st_mode & 0o777 == 0o600
    saved = settings.save({"start_view": "status"})
    assert saved["start_view"] == "status"  # Status is its own section now


def test_public_settings_mask_the_token(tmp_path, monkeypatch):
    from llm_hub import settings

    monkeypatch.setattr(settings, "SETTINGS_PATH", tmp_path / "settings.json")
    settings.save({"hf_token": "hf_secret"})
    public = settings.public(settings.load())
    assert public["hf_token"] == "••••"
    assert settings.hf_token() == "hf_secret"


def test_autostart_is_not_stored_in_settings(tmp_path, monkeypatch):
    from llm_hub import settings

    monkeypatch.setattr(settings, "SETTINGS_PATH", tmp_path / "settings.json")
    saved = settings.save({"autostart": True})
    assert "autostart" in saved and saved["autostart"] is False  # the source of truth is the launchd agent file


def test_gated_model_error_is_explained(monkeypatch):
    from llm_hub import settings
    from llm_hub.downloads import friendly_download_error

    class GatedRepoError(Exception):
        pass

    monkeypatch.setattr(settings, "hf_token", lambda: None)
    text = friendly_download_error(GatedRepoError("401"), "owner/name")
    assert "gated" in text and "token" in text
