"""The things a review found in the process layer: what an engine listens on, what a killed panel
leaves behind, and where an installed engine is looked for."""
import json
import os
import subprocess
from pathlib import Path

import pytest

from llm_hub import components as components_mod
from llm_hub import engines as engines_mod
from llm_hub import supervisor as sup_mod
from llm_hub.config import Engine, Model, Registry, load


def engine(**kw) -> Engine:
    base = dict(key="mlx", label="MLX", binary=Path("/opt/mlx"), ctx_choices=[8192], prefill_choices=[])
    base.update(kw)
    return Engine(**base)


def model(tmp_path) -> Model:
    folder = tmp_path / "m"
    folder.mkdir(exist_ok=True)
    return Model(key="m", label="M", engine="mlx", repo=None, path=folder, mmproj=None, notes="")


def registry(tmp_path) -> Registry:
    return Registry(port=8000, ui_port=8765, autostart=False, default={},
                    engines={"mlx": engine(binary=tmp_path / "mlx")}, models={})


# --- what the engine listens on ---------------------------------------------------------------

def test_the_mlx_server_is_told_to_listen_on_this_mac_only(tmp_path):
    """mlx_vlm.server binds 0.0.0.0 by default: an API without a password for the whole network."""
    argv, _env = engines_mod.make_adapter(engine(binary=tmp_path / "mlx"), 8000).build_command(
        model(tmp_path), {"ctx": 8192})
    assert argv[argv.index("--host") + 1] == "127.0.0.1"


def test_every_adapter_with_a_record_listens_locally(tmp_path):
    """A record's command is written by hand: a missing --host would reopen the network to it."""
    shipped = load(Path(__file__).resolve().parents[1] / "config" / "registry.json")
    for key, eng in shipped.engines.items():
        if not eng.launch:
            continue  # the MLX adapter is the code path tested above
        argv, _env = engines_mod.make_adapter(eng, 8000).build_command(model(tmp_path), {"ctx": 8192})
        assert "--host" in argv and argv[argv.index("--host") + 1] == "127.0.0.1", key


# --- what a killed panel leaves behind --------------------------------------------------------

def test_the_engine_of_a_killed_panel_is_found_by_its_pid_file(monkeypatch, tmp_path):
    binary = tmp_path / "engine-binary"
    binary.write_text("#!/bin/sh\n", encoding="utf-8")
    pid_file = tmp_path / "engine.pid"
    pid_file.write_text(str(os.getpid() + 1), encoding="utf-8")
    monkeypatch.setattr(sup_mod, "ENGINE_PID", pid_file)
    monkeypatch.setattr(sup_mod, "_command_of", lambda pid: f"{binary} --port 8000")
    assert sup_mod.orphan_engine(binary) == os.getpid() + 1


def test_a_pid_that_belongs_to_something_else_is_not_touched(monkeypatch, tmp_path):
    binary = tmp_path / "engine-binary"
    binary.write_text("#!/bin/sh\n", encoding="utf-8")
    pid_file = tmp_path / "engine.pid"
    pid_file.write_text("4242", encoding="utf-8")
    monkeypatch.setattr(sup_mod, "ENGINE_PID", pid_file)
    monkeypatch.setattr(sup_mod, "_command_of", lambda pid: "/usr/bin/something-else --flag")
    assert sup_mod.orphan_engine(binary) is None


def test_a_stale_pid_file_is_not_a_process(monkeypatch, tmp_path):
    pid_file = tmp_path / "engine.pid"
    pid_file.write_text("4242", encoding="utf-8")
    monkeypatch.setattr(sup_mod, "ENGINE_PID", pid_file)
    monkeypatch.setattr(sup_mod, "_command_of", lambda pid: "")
    assert sup_mod.orphan_engine(tmp_path / "engine-binary") is None


def test_a_new_panel_stops_the_orphan_and_says_so(monkeypatch, tmp_path):
    binary = tmp_path / "engine-binary"
    binary.write_text("#!/bin/sh\n", encoding="utf-8")
    pid_file = tmp_path / "engine.pid"
    monkeypatch.setattr(sup_mod, "ENGINE_PID", pid_file)
    monkeypatch.setattr(sup_mod, "_history", lambda event: None)
    alive = {"yes": True}
    monkeypatch.setattr(sup_mod, "_command_of", lambda pid: str(binary) if pid == 4242 and alive["yes"] else "")
    killed = []
    monkeypatch.setattr(sup_mod.os, "killpg", lambda pid, sig: (killed.append((pid, sig)), alive.update(yes=False)))
    reg = Registry(port=8000, ui_port=8765, autostart=False, default={},
                   engines={"mlx": engine(binary=binary)}, models={})
    sup = sup_mod.Supervisor(reg)  # its own start-up run finds nothing: there is no pid file yet
    pid_file.write_text("4242", encoding="utf-8")
    answer = sup.clear_orphan()
    assert answer["pid"] == 4242 and killed and killed[0][0] == 4242
    assert not pid_file.exists()  # the file goes with the process it named


# --- where an installed engine is looked for ---------------------------------------------------

def test_an_engine_installed_beside_the_interpreter_is_installed(tmp_path, monkeypatch):
    """A pip recipe installs into the interpreter that runs the panel, not into .venv of a clone."""
    reg = registry(tmp_path)
    reg.engines["pip-engine"] = Engine(key="pip-engine", label="Pip engine", binary=tmp_path / "mlx-lm",
                                       ctx_choices=[], prefill_choices=[],
                                       install={"kind": "pip", "spec": "mlx-lm"})
    fake_python = tmp_path / "bin" / "python3"
    fake_python.parent.mkdir()
    fake_python.write_text("")
    (fake_python.parent / "mlx-lm").write_text("#!/bin/sh\n")
    monkeypatch.setattr(components_mod.sys, "executable", str(fake_python))
    comps = components_mod.Components(reg, sup=None, dl=None)
    assert comps._installed(reg.engines["pip-engine"]) is True
    assert comps._installed(registry(tmp_path).engines["mlx"]) is False  # a record engine is not
