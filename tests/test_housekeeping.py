"""Housekeeping: handing memory back, many model folders at once, and a quieter model line.

No network, no models, no root: the system calls are replaced and the folders are made in tmp_path.
"""
import json
from pathlib import Path

import pytest

from llm_hub import components as components_mod
from llm_hub import maintenance
from llm_hub.app import add_folders
from llm_hub.config import Model, load


def registry(tmp_path) -> Path:
    path = tmp_path / "registry.json"
    path.write_text(json.dumps({
        "port": 8000, "ui_port": 8765, "autostart": False, "default": {},
        "engines": {"mlx": {"label": "MLX", "binary": str(tmp_path / "mlx"), "ctx_choices": [8192]}},
        "models": {}, "model_dirs": [],
    }), encoding="utf-8")
    return path


def model_folder(parent: Path, name: str) -> Path:
    """A folder that looks like an MLX model: config.json plus one safetensors file."""
    folder = parent / name
    folder.mkdir(parents=True)
    (folder / "config.json").write_text("{}", encoding="utf-8")
    (folder / "model.safetensors").write_bytes(b"")
    return folder


# --- memory ---------------------------------------------------------------


def test_freeing_memory_runs_purge_through_the_system_dialog(monkeypatch):
    calls = []

    def fake_run(argv, **kw):
        calls.append(argv)
        return maintenance.subprocess.CompletedProcess(argv, 0, "", "")

    monkeypatch.setattr(maintenance, "sys_purge", lambda: "/usr/sbin/purge")
    monkeypatch.setattr(maintenance.shutil, "which", lambda name: "/usr/bin/osascript")
    monkeypatch.setattr(maintenance.subprocess, "run", fake_run)

    assert maintenance.free_memory() == {"ok": True}
    assert calls[0][:2] == ["osascript", "-e"]
    assert "administrator privileges" in calls[0][2]


def test_freeing_memory_says_so_when_a_password_is_refused(monkeypatch):
    monkeypatch.setattr(maintenance, "sys_purge", lambda: "/usr/sbin/purge")
    monkeypatch.setattr(maintenance.shutil, "which", lambda name: "/usr/bin/osascript")
    monkeypatch.setattr(maintenance.subprocess, "run", lambda argv, **kw: maintenance.subprocess
                        .CompletedProcess(argv, 1, "", "execution error: User canceled. (-128)"))
    answer = maintenance.free_memory()
    assert answer["ok"] is False and "Cancelled" in answer["error"]


def test_freeing_memory_says_what_to_do_when_the_dialog_is_missing(monkeypatch):
    monkeypatch.setattr(maintenance, "sys_purge", lambda: None)
    monkeypatch.setattr(maintenance.shutil, "which", lambda name: "/usr/bin/osascript")
    answer = maintenance.free_memory()
    assert answer["ok"] is False and "no purge command" in answer["error"]


def test_freeing_memory_without_a_dialog_names_the_reason(monkeypatch):
    monkeypatch.setattr(maintenance, "sys_purge", lambda: "/usr/sbin/purge")
    monkeypatch.setattr(maintenance.shutil, "which", lambda name: None)
    answer = maintenance.free_memory()
    assert answer["ok"] is False and "system dialog" in answer["error"]


# --- folders --------------------------------------------------------------


def test_several_folders_are_added_in_one_go(tmp_path):
    reg = load(registry(tmp_path))
    one, two = model_folder(tmp_path, "one"), model_folder(tmp_path, "two")
    answer = add_folders(reg, [str(one), str(two)], path=reg_path(tmp_path))
    assert answer["ok"] is True and answer["added"] == [str(one), str(two)]
    assert answer["found"] == 2
    assert json.loads(reg_path(tmp_path).read_text(encoding="utf-8"))["model_dirs"] == [str(one), str(two)]


def test_one_model_folder_adds_exactly_that_model(tmp_path):
    reg = load(registry(tmp_path))
    outer = tmp_path / "models"
    inner = model_folder(outer, "a-model")
    model_folder(inner, "nested")  # the search must stop at the first model it meets
    answer = add_folders(reg, [str(inner)], path=reg_path(tmp_path))
    assert answer["found"] == 1
    assert [m.label for m in reg.models.values() if m.origin == "folder"] == ["a-model (MLX)"]


def test_a_missing_folder_is_reported_and_the_rest_are_added(tmp_path):
    reg = load(registry(tmp_path))
    good = model_folder(tmp_path, "good")
    answer = add_folders(reg, [str(tmp_path / "nowhere"), str(good)], path=reg_path(tmp_path))
    assert answer["ok"] is True
    assert answer["added"] == [str(good)]
    assert answer["note"] == f"{tmp_path / 'nowhere'}: this folder does not exist"


def test_a_folder_already_in_the_list_is_not_added_twice(tmp_path):
    reg = load(registry(tmp_path))
    folder = model_folder(tmp_path, "again")
    add_folders(reg, [str(folder)], path=reg_path(tmp_path))
    answer = add_folders(reg, [str(folder)], path=reg_path(tmp_path))
    assert answer == {"ok": False, "error": f"{folder}: already in the list"}


def test_an_empty_answer_asks_for_a_path(tmp_path):
    reg = load(registry(tmp_path))
    assert add_folders(reg, [], path=reg_path(tmp_path)) == {
        "ok": False, "error": "write the path of a folder first"}


def test_a_tilde_is_expanded_before_the_folder_is_checked(monkeypatch, tmp_path):
    reg = load(registry(tmp_path))
    real = model_folder(tmp_path, "homely")
    monkeypatch.setenv("HOME", str(tmp_path))
    answer = add_folders(reg, ["~/homely"], path=reg_path(tmp_path))
    assert answer["ok"] is True and answer["found"] == 1
    assert reg.model_dirs == ["~/homely"]  # written the way a person typed it
    assert real.exists()


# --- the model line -------------------------------------------------------


def note_for(tmp_path, **kw) -> str:
    reg = load(registry(tmp_path))
    comps = components_mod.Components(reg, sup=None, dl=None)
    folder = tmp_path / "m"
    folder.mkdir(exist_ok=True)
    base = dict(key="k", label="Demo", engine="mlx", repo="org/Demo-4bit", path=folder,
                mmproj=None, notes="", engines=["mlx", "mlx-lm"])
    base.update(kw)
    return comps._model_note(Model(**base))


def test_the_note_does_not_repeat_the_engine(tmp_path):
    """The line above already says the engine; the note says where the model came from."""
    assert note_for(tmp_path) == "in a model folder"


def test_a_model_kept_by_hugging_face_names_its_repository(monkeypatch, tmp_path):
    from llm_hub import settings as st

    monkeypatch.setattr(st, "all_hf_roots", lambda: [tmp_path])  # the model sits in the cache
    assert note_for(tmp_path) == "repository org/Demo-4bit"


def test_a_model_put_in_place_by_hand_says_so(tmp_path):
    assert note_for(tmp_path, repo=None) == "files placed by hand"


def reg_path(tmp_path) -> Path:
    return tmp_path / "registry.json"


# --- Homebrew -------------------------------------------------------------


def a_brew_file(tmp_path) -> Path:
    path = tmp_path / "brew"
    path.write_text("#!/bin/bash\n", encoding="utf-8")
    path.chmod(0o755)
    return path


def test_an_installed_homebrew_is_seen_even_without_a_terminal_path(monkeypatch, tmp_path):
    brew = a_brew_file(tmp_path)
    monkeypatch.setattr(maintenance, "BREW_FOLDERS", (str(brew),))
    monkeypatch.setattr(maintenance.shutil, "which", lambda name: None)  # a bare PATH, as from Finder
    assert maintenance.homebrew() == str(brew)


def test_homebrew_on_the_path_is_found_too(monkeypatch):
    monkeypatch.setattr(maintenance, "BREW_FOLDERS", ("/nope/brew",))
    monkeypatch.setattr(maintenance.shutil, "which", lambda name: "/usr/local/bin/brew" if name == "brew" else None)
    assert maintenance.homebrew() == "/usr/local/bin/brew"


def test_a_mac_without_homebrew_says_none(monkeypatch):
    monkeypatch.setattr(maintenance, "BREW_FOLDERS", ("/nope/brew",))
    monkeypatch.setattr(maintenance.shutil, "which", lambda name: None)
    assert maintenance.homebrew() is None


def test_the_installer_is_homebrews_own_command_in_a_terminal_window(monkeypatch, tmp_path):
    opened = []

    def fake_run(argv, **kw):
        opened.append(argv)
        return maintenance.subprocess.CompletedProcess(argv, 0, "", "")

    monkeypatch.setattr(maintenance, "homebrew", lambda: None)
    monkeypatch.setattr(maintenance.subprocess, "run", fake_run)
    answer = maintenance.open_homebrew_installer(tmp_path / "cache")
    assert answer == {"ok": True}
    script = tmp_path / "cache" / "install-homebrew.command"
    assert opened == [["open", "-a", "Terminal", str(script)]]
    body = script.read_text(encoding="utf-8")
    assert maintenance.BREW_INSTALLER in body and "curl -fsSL" in body
    assert script.stat().st_mode & 0o111  # Terminal can run it


def test_nothing_is_opened_when_homebrew_is_already_there(monkeypatch, tmp_path):
    monkeypatch.setattr(maintenance, "homebrew", lambda: "/opt/homebrew/bin/brew")
    called = []
    monkeypatch.setattr(maintenance.subprocess, "run", lambda argv, **kw: called.append(argv))
    answer = maintenance.open_homebrew_installer(tmp_path)
    assert answer["ok"] is False and "already installed" in answer["error"]
    assert called == []


def test_a_terminal_that_does_not_open_names_the_way_out(monkeypatch, tmp_path):
    monkeypatch.setattr(maintenance, "homebrew", lambda: None)
    monkeypatch.setattr(maintenance.subprocess, "run", lambda argv, **kw: maintenance.subprocess
                        .CompletedProcess(argv, 1, "", "Unable to find application named 'Terminal'"))
    answer = maintenance.open_homebrew_installer(tmp_path)
    assert answer["ok"] is False
    assert "brew.sh" in answer["error"] and "Terminal did not open" in answer["error"]


def with_a_brew_recipe(reg):
    """A registry where one program arrives from Homebrew."""
    reg.engines["omlx"] = type(reg.engines["mlx"])(
        **{**reg.engines["mlx"].__dict__, "key": "omlx", "label": "omlx",
           "install": {"kind": "brew", "formula": "jundot/omlx/omlx"}})
    return reg


def test_homebrew_is_offered_only_when_it_is_missing_and_a_program_needs_it(tmp_path, monkeypatch):
    """The rule: a Mac that has Homebrew is never told to install it."""
    plain = load(registry(tmp_path))                     # no recipe asks for Homebrew
    brew_recipe = with_a_brew_recipe(load(registry(tmp_path)))

    monkeypatch.setattr(components_mod, "homebrew", lambda: "/opt/homebrew/bin/brew")
    assert components_mod.Components(plain, sup=None, dl=None).list()["brew"] == {"missing": False}
    assert components_mod.Components(brew_recipe, sup=None, dl=None).list()["brew"] == {"missing": False}

    monkeypatch.setattr(components_mod, "homebrew", lambda: None)
    assert components_mod.Components(plain, sup=None, dl=None).list()["brew"] == {"missing": False}
    assert components_mod.Components(brew_recipe, sup=None, dl=None).list()["brew"] == {"missing": True}
