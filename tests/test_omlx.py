"""oMLX uses a discovered model id and its own cache/readiness contract."""
import json
from pathlib import Path
from types import SimpleNamespace

from llm_hub import components, engines, opencode
from llm_hub.config import Engine, Model, load


def engine() -> Engine:
    return Engine(
        key="omlx", label="oMLX", binary=Path.home() / ".omlx" / "bin" / "omlx",
        ctx_choices=[], prefill_choices=[],
        install={"kind": "wheel", "repo": "jundot/omlx", "package": "omlx",
                 "venv": "./.omlx/venv", "shim": "~/.omlx/bin/omlx"},
        min_macos="15.0",
    )


def model(path: Path, repo: str | None = None) -> Model:
    path.mkdir(parents=True)
    return Model(key="demo", label="Demo", engine="omlx", repo=repo, path=path, mmproj=None, notes="")


def test_omlx_command_points_at_one_model_and_isolated_cache(tmp_path):
    adapter = engines.OMLXAdapter(engine(), 8123)
    argv, _env = adapter.build_command(model(tmp_path / "Demo"), {"apc": True, "apc_mem_gb": 6, "apc_disk_gb": 10})

    assert argv[0].endswith("/omlx")
    assert argv[argv.index("--model-dir") + 1] == str(tmp_path / "Demo")
    assert argv[argv.index("--host") + 1] == "127.0.0.1"
    assert argv[argv.index("--port") + 1] == "8123"
    assert argv[argv.index("--base-path") + 1] == str(engines.OMLX_DIR)
    assert argv[argv.index("--paged-ssd-cache-dir") + 1] == str(engines.APC_DIR)
    assert "--max-concurrent-requests" in argv
    assert "--headless" in argv


def test_omlx_can_disable_its_cache(tmp_path):
    argv, _env = engines.OMLXAdapter(engine(), 8123).build_command(model(tmp_path / "Demo"), {"apc": False})
    assert "--no-cache" in argv
    assert "--paged-ssd-cache-dir" not in argv


def test_omlx_model_id_is_the_discovered_directory_name(tmp_path):
    assert engines.OMLXAdapter.api_model_id(model(tmp_path / "Demo-MLX")) == "Demo-MLX"


def test_omlx_model_id_keeps_the_route_safe_name_for_hf_snapshots(tmp_path):
    snapshot = tmp_path / "models--org--demo" / "snapshots" / "abc123"
    item = model(snapshot, "org/Demo")
    assert engines.OMLXAdapter.model_dir(item) == tmp_path / "models--org--demo"
    assert engines.OMLXAdapter.api_model_id(item) == "org--demo"


def test_omlx_prepare_writes_the_models_settings_and_context_into_its_own_profile(monkeypatch, tmp_path):
    base = tmp_path / "data" / "cache" / "omlx"
    monkeypatch.setattr(engines, "OMLX_DIR", base)
    base.mkdir(parents=True)
    (base / "model_settings.json").write_text(json.dumps({
        "version": 3,
        "models": {
            "Qwen4-35B-A3B-oQ4e-mtp": {"trust_remote_code": False, "temperature": 1.0},
            "Other": {"temperature": 0.2},
        },
    }), encoding="utf-8")
    folder = tmp_path / "Qwen4-35B-A3B-oQ4e-mtp"
    folder.mkdir()
    item = Model(
        key="qwen4", label="Qwen 4", engine="omlx", repo=None, path=folder, mmproj=None, notes="",
        engine_settings={"omlx": {
            "qwen4_ple_ssd_offload": True, "mtp_enabled": True, "trust_remote_code": True,
            "turboquant_kv_enabled": False, "enable_thinking": False,
            "temperature": 0.7, "top_p": 0.95,
        }},
    )

    engines.OMLXAdapter(engine(), 8123).prepare(item, {"ctx": 196608})

    data = json.loads((base / "model_settings.json").read_text(encoding="utf-8"))
    assert data["version"] == 4
    entry = data["models"]["Qwen4-35B-A3B-oQ4e-mtp"]
    assert entry["trust_remote_code"] is True
    assert entry["qwen4_ple_ssd_offload"] is True
    assert entry["mtp_enabled"] is True
    assert entry["turboquant_kv_enabled"] is False
    assert entry["enable_thinking"] is False
    assert entry["temperature"] == 0.7 and entry["top_p"] == 0.95
    assert entry["max_context_window"] == 196608
    assert data["models"]["Other"] == {"temperature": 0.2}


def test_omlx_prepare_writes_the_selected_context_for_a_model_without_extra_settings(monkeypatch, tmp_path):
    base = tmp_path / "data" / "cache" / "omlx"
    monkeypatch.setattr(engines, "OMLX_DIR", base)
    engines.OMLXAdapter(engine(), 8123).prepare(model(tmp_path / "Demo"), {"ctx": 131072})
    data = json.loads((base / "model_settings.json").read_text(encoding="utf-8"))
    assert data["models"]["Demo"] == {"max_context_window": 131072}


def test_strata_command_serves_the_profile_on_the_hub_port(tmp_path):
    folder = tmp_path / "Qwen4"
    folder.mkdir()
    item = Model(
        key="qwen4-strata", label="Qwen 4 Strata", engine="strata", repo=None, path=folder,
        mmproj=None, notes="", engines=["strata"],
        engine_settings={"strata": {"profile": str(tmp_path / "compact-256k.json"),
                                    "model_id": "qwen4-35b-a3b-compact"}},
    )
    strata = Engine(key="strata", label="Strata", binary=tmp_path / "strata", ctx_choices=[], prefill_choices=[])
    adapter = engines.StrataAdapter(strata, 8123)
    argv, _env = adapter.build_command(item, {"ctx": 262144})
    assert argv[:2] == [str(tmp_path / "strata"), "serve"]
    assert argv[argv.index("--profile") + 1] == str(tmp_path / "compact-256k.json")
    assert argv[argv.index("--host") + 1] == "127.0.0.1"
    assert argv[argv.index("--port") + 1] == "8123"
    assert adapter.chat_model_id(item, None) == "qwen4-35b-a3b-compact"


def test_opencode_uses_the_omlx_api_model_id(tmp_path):
    reg = SimpleNamespace(models={"demo": model(tmp_path / "Demo")}, engines={"omlx": engine()}, port=8000)
    assert opencode._model_id(reg, "demo", "omlx") == "Demo"


def test_shipped_omlx_recipe_and_model_compatibility():
    shipped = load(Path(__file__).resolve().parents[1] / "config" / "registry.json")
    omlx = shipped.engines["omlx"]
    assert omlx.install == {"kind": "wheel", "repo": "jundot/omlx", "package": "omlx",
                            "venv": "./.omlx/venv", "shim": "~/.omlx/bin/omlx",
                            "extra_packages": ["xgrammar==0.2.9", "apache-tvm-ffi==0.1.11"]}
    assert omlx.uninstall == {"kind": "wheel", "venv": "./.omlx/venv",
                              "shim": "~/.omlx/bin/omlx"}
    assert omlx.health.endswith("/health") and omlx.ready == "http_ok"
    assert omlx.min_macos == "15.0"
    assert all("omlx" in m.engine_list for m in shipped.models.values() if m.engine == "mlx")


def test_wheel_recipe_installs_into_an_isolated_venv_and_creates_a_shim(monkeypatch, tmp_path):
    calls = []
    venv = tmp_path / "venv"
    shim = tmp_path / "bin" / "omlx"
    monkeypatch.setattr(components, "_release_wheel", lambda repo, package: "https://example.test/omlx.whl")
    monkeypatch.setattr(components, "_run", lambda cmd, log, cwd=None: calls.append(cmd))
    comps = object.__new__(components.Components)
    comps._installed = lambda eng: True
    eng = engine()
    eng.install = {"kind": "wheel", "repo": "jundot/omlx", "package": "omlx",
                   "venv": str(venv), "shim": str(shim)}

    comps._install_engine(eng, lambda line: None)

    assert calls == [
        ["uv", "venv", "--python", str(components.PYTHON), str(venv)],
        ["uv", "pip", "install", "--python", str(venv / "bin" / "python"), "https://example.test/omlx.whl"],
    ]
    assert shim.is_symlink() and shim.readlink() == venv / "bin" / "omlx"


def test_wheel_recipe_installs_optional_grammar_packages_without_their_torch_dependency(monkeypatch, tmp_path):
    calls = []
    venv = tmp_path / "venv"
    shim = tmp_path / "bin" / "omlx"
    monkeypatch.setattr(components, "_release_wheel", lambda repo, package: "https://example.test/omlx.whl")
    monkeypatch.setattr(components, "_run", lambda cmd, log, cwd=None: calls.append(cmd))
    comps = object.__new__(components.Components)
    comps._installed = lambda eng: True
    eng = engine()
    eng.install = {"kind": "wheel", "repo": "jundot/omlx", "package": "omlx",
                   "venv": str(venv), "shim": str(shim),
                   "extra_packages": ["xgrammar==0.2.9", "apache-tvm-ffi==0.1.11"]}

    comps._install_engine(eng, lambda line: None)

    assert calls == [
        ["uv", "venv", "--python", str(components.PYTHON), str(venv)],
        ["uv", "pip", "install", "--python", str(venv / "bin" / "python"), "https://example.test/omlx.whl"],
        ["uv", "pip", "install", "--python", str(venv / "bin" / "python"), "--no-deps",
         "xgrammar==0.2.9", "apache-tvm-ffi==0.1.11"],
    ]
    assert shim.is_symlink() and shim.readlink() == venv / "bin" / "omlx"


def test_installer_recipe_downloads_and_runs_the_official_script(monkeypatch, tmp_path):
    calls = []
    seen = {}

    class Answer:
        def read(self):
            return b"#!/bin/sh\necho strata\n"

        def __enter__(self):
            return self

        def __exit__(self, *exc):
            return False

    def fake_run(cmd, log, cwd=None):
        calls.append(cmd)
        seen["script"] = Path(cmd[1]).read_text(encoding="utf-8")

    monkeypatch.setattr(components.urllib.request, "urlopen", lambda request, timeout: Answer())
    monkeypatch.setattr(components, "_run", fake_run)
    comps = object.__new__(components.Components)
    comps._installed = lambda eng: True
    eng = engine()
    eng.install = {"kind": "installer", "url": "https://example.test/install.sh"}

    comps._install_engine(eng, lambda line: None)

    assert len(calls) == 1 and calls[0][0] == "sh"
    assert seen["script"] == "#!/bin/sh\necho strata\n"
    assert not Path(calls[0][1]).exists()


def test_paths_removal_takes_the_installed_tree_and_shim(monkeypatch, tmp_path):
    data = tmp_path / ".local" / "share" / "strata"
    data.mkdir(parents=True)
    (data / "file").write_text("x", encoding="utf-8")
    shim = tmp_path / ".local" / "bin" / "strata"
    shim.parent.mkdir(parents=True)
    shim.symlink_to(tmp_path / "missing")
    comps = object.__new__(components.Components)
    eng = engine()
    eng.uninstall = {"kind": "paths", "paths": [str(data), str(shim)]}

    comps._uninstall_engine(eng, lambda line: None)

    assert not data.exists()
    assert not shim.exists() and not shim.is_symlink()


def test_wheel_recipe_removes_the_shim_and_venv(monkeypatch, tmp_path):
    venv = tmp_path / "venv"
    venv.mkdir()
    shim = tmp_path / "bin" / "omlx"
    shim.parent.mkdir()
    shim.symlink_to(venv / "bin" / "omlx")
    comps = object.__new__(components.Components)
    eng = engine()
    eng.uninstall = {"kind": "wheel", "venv": str(venv), "shim": str(shim)}

    comps._uninstall_engine(eng, lambda line: None)

    assert not shim.exists() and not shim.is_symlink()
    assert not venv.exists()


def test_omlx_install_is_refused_before_macos_15(monkeypatch):
    monkeypatch.setattr(components.sys, "platform", "darwin")
    monkeypatch.setattr(components.platform, "mac_ver", lambda: ("14.6", ("", "", ""), "arm64"))
    assert components.Components._requirement_reason(engine()) == "requires macOS 15.0+"
