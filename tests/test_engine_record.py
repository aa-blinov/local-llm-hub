"""An engine is a record in the registry: its launch command, its health address and its install."""
import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from llm_hub import components as components_mod
from llm_hub import engines as engines_mod
from llm_hub.config import Engine, Model, load
from llm_hub.engines import make_adapter


def engine(**kw) -> Engine:
    base = dict(key="g13", label="g13", binary=Path("/opt/g13"), ctx_choices=[32768], prefill_choices=[],
                launch=["{binary}", "serve", "--port", "{port}", "--ctx", "{ctx}", "--model", "{model}"],
                health="http://127.0.0.1:{port}/health", ready="http_ok")
    base.update(kw)
    return Engine(**base)


def model(tmp_path, key="inkling") -> Model:
    folder = tmp_path / key
    folder.mkdir(exist_ok=True)
    return Model(key=key, label=key, engine="g13", repo=None, path=folder, mmproj=None, notes="")


def test_a_recorded_engine_needs_no_python_class(tmp_path):
    adapter = make_adapter(engine(), 8100)
    # The class is read from the module, not imported once: another test reloads that module.
    assert isinstance(adapter, engines_mod.GenericAdapter)
    argv, _env = adapter.build_command(model(tmp_path), {"ctx": 32768})
    assert argv == ["/opt/g13", "serve", "--port", "8100", "--ctx", "32768",
                    "--model", str(tmp_path / "inkling")]


def test_the_engines_own_class_still_wins(tmp_path):
    mlx = engine(key="mlx", launch=[])
    assert isinstance(make_adapter(mlx, 8100), engines_mod.MLXAdapter)


def test_a_health_address_comes_from_the_record():
    assert make_adapter(engine(), 8123).health_url() == "http://127.0.0.1:8123/health"


def test_the_default_health_address_is_kept_when_the_record_has_none():
    adapter = make_adapter(engine(health=""), 8123)
    assert adapter.health_url() == "http://127.0.0.1:8123/health"


def test_an_optional_part_of_the_command_is_left_out_when_it_has_no_value(tmp_path):
    adapter = make_adapter(engine(launch=[
        "{binary}", "serve", "--port", "{port}",
        {"if": "kv_bits", "args": ["--kv-bits", "{kv_bits}"]},
    ]), 8100)
    without, _ = adapter.build_command(model(tmp_path), {"ctx": 32768})
    with_kv, _ = adapter.build_command(model(tmp_path), {"ctx": 32768, "kv_bits": 8})
    assert without == ["/opt/g13", "serve", "--port", "8100"]
    assert with_kv == ["/opt/g13", "serve", "--port", "8100", "--kv-bits", "8"]


def test_a_placeholder_without_a_model_leaves_no_empty_argument():
    adapter = make_adapter(engine(), 8100)
    missing = Model(key="missing", label="missing", engine="g13", repo=None, path=None, mmproj=None, notes="")
    argv, _ = adapter.build_command(missing, {"ctx": 8192})
    assert "" not in argv
    assert argv[-1] == "--model"


def test_ready_reads_a_minimal_health_answer(monkeypatch):
    class Answer:
        def __init__(self, body):
            self.body = body

        def read(self):
            return self.body

        def __enter__(self):
            return self

        def __exit__(self, *exc):
            return False

    monkeypatch.setattr("llm_hub.engines.urllib.request.urlopen", lambda url, timeout: Answer(b'{"ok": true}'))
    assert make_adapter(engine(), 8100).ready() == (True, None)


def test_ready_still_reads_a_status_answer(monkeypatch):
    class Answer:
        def read(self):
            return b'{"status": "ok"}'

        def __enter__(self):
            return self

        def __exit__(self, *exc):
            return False

    monkeypatch.setattr("llm_hub.engines.urllib.request.urlopen", lambda url, timeout: Answer())
    assert make_adapter(engine(ready="status_ok"), 8100).ready() == (True, None)
    assert make_adapter(engine(ready="http_ok"), 8100).ready() == (True, None)


def test_rapid_mlx_uses_its_strict_readiness_endpoint():
    shipped = load(Path(__file__).resolve().parents[1] / "config" / "registry.json")
    rapid = shipped.engines["rapid-mlx"]
    assert rapid.health.endswith("/health/ready")
    assert rapid.ready == "http_ok"


def test_an_engine_without_a_recipe_says_so_in_plain_words(tmp_path):
    """A record that names a binary but no recipe answers with a sentence, not a crash."""
    reg = load(registry_path(tmp_path))
    reg.engines["local-tool"] = Engine(key="local-tool", label="Local tool", binary=tmp_path / "tool",
                                       ctx_choices=[], prefill_choices=[])
    comps = components_mod.Components(reg, sup=None, dl=None)
    assert comps.install("engine:local-tool") == {
        "ok": False, "error": "Local tool has no install recipe in the registry"}


def registry_path(tmp_path) -> Path:
    path = tmp_path / "registry.json"
    path.write_text(json.dumps({
        "port": 8000, "ui_port": 8765, "autostart": False, "default": {},
        "engines": {"mlx": {"label": "MLX", "binary": str(tmp_path / "mlx"), "ctx_choices": [8192]}},
        "models": {}, "model_dirs": [],
    }), encoding="utf-8")
    return path


def test_malformed_component_ids_are_refused_without_raising():
    from llm_hub.components import Components

    comps = Components(None, None, None)
    assert comps.install("malformed") == {"ok": False, "error": "unknown component"}
    assert comps.uninstall("malformed") == {"ok": False, "error": "unknown component"}


def test_install_kinds_in_the_shipped_registry_are_known():
    """Every engine that ships has a recipe this panel can run, and a binary to look for."""
    shipped = load(Path(__file__).resolve().parents[1] / "config" / "registry.json")
    known_install = {"pip", "source", "brew", "wheel", "installer"}
    known_uninstall = {"pip", "folder", "brew", "wheel", "paths"}
    assert shipped.engines, "the registry ships no engines"
    for key, eng in shipped.engines.items():
        assert eng.binary, f"{key}: no binary"
        assert eng.install.get("kind") in known_install, f"{key}: install kind {eng.install.get('kind')}"
        assert eng.uninstall.get("kind") in known_uninstall, f"{key}: uninstall kind {eng.uninstall.get('kind')}"
        assert eng.note, f"{key}: no note for the list"
        if eng.install["kind"] == "pip":
            assert eng.install.get("spec"), f"{key}: pip without a spec"
        if eng.install["kind"] == "source":
            assert eng.install.get("repo") and eng.install.get("target"), f"{key}: source without a repo or target"
            assert eng.install.get("copy_to"), f"{key}: source without a place to copy the build"
        if eng.install["kind"] == "installer":
            assert eng.install.get("url", "").startswith("https://"), f"{key}: installer without an HTTPS URL"


def as_the_panels_own_registry(monkeypatch, path):
    """Make `path` the registry the panel itself reads, which is the only one a version teaches."""
    from llm_hub import config as config_mod

    monkeypatch.setattr(config_mod, "REGISTRY_PATH", path)
    return path


def test_a_data_folder_learns_the_recipes_of_a_new_version(tmp_path, monkeypatch):
    """A registry copied into a data folder keeps its settings and gains the shipped recipes."""
    from llm_hub import config as config_mod

    data = tmp_path / "registry.json"
    data.write_text(json.dumps({
        "port": 8000, "ui_port": 8765, "autostart": False, "default": {}, "models": {},
        "engines": {"mlx": {"label": "MLX", "binary": str(tmp_path / "mlx"), "ctx_choices": [8192]}},
    }), encoding="utf-8")
    reg = config_mod.load(as_the_panels_own_registry(monkeypatch, data))
    mlx = reg.engines["mlx"]
    assert mlx.install.get("kind") == "pip"
    assert mlx.uninstall.get("kind") == "pip"
    assert mlx.note
    # What the data folder said stays as it was said.
    assert mlx.ctx_choices == [8192]
    assert mlx.binary == tmp_path / "mlx"


# ---- the hub: one model, several engines ----------------------------------------------------

def test_a_model_says_which_engines_can_run_it(tmp_path):
    plain = Model(key="m", label="M", engine="mlx", repo=None, path=tmp_path, mmproj=None, notes="")
    assert plain.engine_list == ["mlx"] and plain.runs_on("mlx") and not plain.runs_on("rapid-mlx")
    hub = Model(key="m", label="M", engine="mlx", repo=None, path=tmp_path, mmproj=None, notes="",
                engines=["mlx", "mlx-lm", "rapid-mlx"])
    assert hub.engine_list == ["mlx", "mlx-lm", "rapid-mlx"]
    assert hub.runs_on("rapid-mlx") and hub.runs_on("mlx-lm")


def test_the_catalog_tells_the_page_every_engine_of_a_model():
    from llm_hub.supervisor import Supervisor

    reg = load(Path(__file__).resolve().parents[1] / "config" / "registry.json")
    cat = Supervisor.catalog(SimpleNamespace(reg=reg, _preset_view=lambda k, v: v))
    engines = cat["models"]["ornith-4bit"]["engines"]
    assert "mlx" in engines and "mlx-lm" in engines
    # A model that brings its own context list (Qwen 4 on oMLX) exposes it to the page.
    assert cat["models"]["qwen4-35b-a3b-oq4e-mtp"]["ctx_choices"][-1] == 1048576


def _supervisor(tmp_path):
    from llm_hub.supervisor import Supervisor

    reg = load(registry_path(tmp_path))
    folder = tmp_path / "model"
    folder.mkdir(exist_ok=True)
    reg.models["demo"] = Model(key="demo", label="Demo", engine="mlx", repo=None, path=folder,
                               mmproj=None, notes="", engines=["mlx", "hub"])
    for key, label in (("hub", "Hub server"), ("other", "Other server")):
        reg.engines[key] = Engine(key=key, label=label, binary=tmp_path / key,
                                  ctx_choices=[], prefill_choices=[])
    for name in ("hub", "mlx", "other"):  # the binary check looks at the file
        (tmp_path / name).write_text("#!/bin/sh\n")
    sup = Supervisor(reg)
    started = {}
    sup._alive = lambda: False
    sup._spawn = lambda model, opts, engine_key=None: started.update(model=model.key, engine=engine_key) or {"ok": True}
    return sup, reg, started


def test_a_start_runs_the_model_on_the_engine_the_person_chose(tmp_path, monkeypatch):
    sup, reg, started = _supervisor(tmp_path)
    monkeypatch.setattr("llm_hub.supervisor.port_busy", lambda port: False)
    monkeypatch.setattr("llm_hub.supervisor._history", lambda event: None)
    assert sup.start("demo", {"ctx": 8192, "engine": "hub"})["ok"]
    assert started == {"model": "demo", "engine": "hub"}


def test_a_start_refuses_an_engine_that_cannot_run_the_model(tmp_path, monkeypatch):
    sup, reg, started = _supervisor(tmp_path)
    monkeypatch.setattr("llm_hub.supervisor.port_busy", lambda port: False)
    answer = sup.start("demo", {"ctx": 8192, "engine": "other"})
    assert answer["ok"] is False
    assert "cannot run on" in answer["error"]
    assert started == {}


def test_an_engine_of_its_own_starts_where_it_says(tmp_path, monkeypatch):
    """Without `engine` the start keeps the model's own engine, as an older page expects."""
    sup, reg, started = _supervisor(tmp_path)
    monkeypatch.setattr("llm_hub.supervisor.port_busy", lambda port: False)
    monkeypatch.setattr("llm_hub.supervisor._history", lambda event: None)
    sup.start("demo", {"ctx": 8192})
    assert started == {"model": "demo", "engine": "mlx"}


def test_a_data_folder_learns_which_engines_a_model_runs_on(tmp_path, monkeypatch):
    from llm_hub import config as config_mod

    data = tmp_path / "registry.json"
    data.write_text(json.dumps({
        "port": 8000, "ui_port": 8765, "autostart": False, "default": {},
        "engines": {"mlx": {"label": "MLX", "binary": str(tmp_path / "mlx"), "ctx_choices": []}},
        "models": {"ornith-4bit": {"label": "Ornith", "engine": "mlx", "repo": "org/ornith",
                                   "notes": "mine", "path": str(tmp_path / "model")}},
    }), encoding="utf-8")
    reg = config_mod.load(as_the_panels_own_registry(monkeypatch, data))
    model = reg.models["ornith-4bit"]
    assert "mlx-lm" in model.engine_list
    # What the data folder said stays as it was said, and new shipped models are added to its catalog.
    assert model.notes == "mine"
    assert model.path == tmp_path / "model"
    assert "groot-19b-a3b-optiq4" in reg.models


def test_a_file_handed_in_is_read_as_it_is(tmp_path, monkeypatch):
    """A caller's file is not mixed with what this version ships: only the panel's own registry is."""
    from llm_hub import config as config_mod

    data = tmp_path / "registry.json"
    data.write_text(json.dumps({
        "port": 8000, "ui_port": 8765, "autostart": False, "default": {}, "models": {},
        "engines": {"mlx": {"label": "Mine", "binary": str(tmp_path / "mlx"), "ctx_choices": []}},
    }), encoding="utf-8")
    elsewhere = tmp_path / "elsewhere.json"
    monkeypatch.setattr(config_mod, "REGISTRY_PATH", elsewhere)
    reg = config_mod.load(data)
    assert list(reg.engines) == ["mlx"] and reg.engines["mlx"].label == "Mine"
    assert reg.engines["mlx"].install == {}


def test_a_newer_recipe_reaches_an_older_data_folder_and_the_machine_keeps_its_part(tmp_path, monkeypatch):
    """The command is the version's knowledge; the path and the offered context lengths are the Mac's."""
    from llm_hub import config as config_mod

    data = tmp_path / "registry.json"
    data.write_text(json.dumps({
        "port": 8000, "ui_port": 8765, "autostart": False, "default": {}, "models": {},
        "engines": {"mlx": {"label": "Old label", "binary": str(tmp_path / "mlx"), "ctx_choices": [8192],
                            "note": "old note", "install": {"kind": "pip", "spec": "mlx-vlm==0.0.1"},
                            "uninstall": {"kind": "pip", "packages": ["old-package"]}}},
    }), encoding="utf-8")
    reg = config_mod.load(as_the_panels_own_registry(monkeypatch, data))
    mlx = reg.engines["mlx"]
    shipped = config_mod.load(config_mod.shipped_registry()).engines["mlx"]
    assert mlx.install == shipped.install and mlx.uninstall == shipped.uninstall
    assert mlx.label == shipped.label and mlx.note == shipped.note
    assert mlx.ctx_choices == [8192] and mlx.binary == tmp_path / "mlx"
