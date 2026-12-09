"""oMLX uses a discovered model id and its own cache/readiness contract."""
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


def test_opencode_uses_the_omlx_api_model_id(tmp_path):
    reg = SimpleNamespace(models={"demo": model(tmp_path / "Demo")}, engines={"omlx": engine()}, port=8000)
    assert opencode._model_id(reg, "demo", "omlx") == "Demo"


def test_shipped_omlx_recipe_and_model_compatibility():
    shipped = load(Path(__file__).resolve().parents[1] / "config" / "registry.json")
    omlx = shipped.engines["omlx"]
    assert omlx.install == {"kind": "wheel", "repo": "jundot/omlx", "package": "omlx",
                            "venv": "./.omlx/venv", "shim": "~/.omlx/bin/omlx"}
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
