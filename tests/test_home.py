"""Where the panel keeps its files: the code folder, or a data folder of its own.

An application bundle needs the split: the code sits in a read-only .app, while settings,
logs, the cache and installed programs live in Application Support. LLM_HUB_HOME moves
the data folder; without it both folders are the clone, exactly as before.
"""
import json

from llm_hub import config, settings


def test_data_folder_defaults_to_the_code_folder(monkeypatch):
    monkeypatch.delenv("LLM_HUB_HOME", raising=False)
    assert config.home() == config.ROOT
    assert config.registry_path() == config.ROOT / "config" / "registry.json"


def test_home_moves_everything_the_panel_writes(monkeypatch, tmp_path):
    monkeypatch.setenv("LLM_HUB_HOME", str(tmp_path))
    assert config.home() == tmp_path
    assert config.registry_path().parent == tmp_path / "config"
    assert config.registry_path().exists(), "the shipped registry is copied once into the data folder"


def test_data_folder_keeps_user_edits_and_does_not_copy_twice(monkeypatch, tmp_path):
    monkeypatch.setenv("LLM_HUB_HOME", str(tmp_path))
    target = config.registry_path()
    # Never write outside the temporary folder, whatever the function decides: an earlier
    # version of this test edited the registry of the repository it was testing.
    assert target.is_relative_to(tmp_path), target
    data = json.loads(target.read_text(encoding="utf-8"))
    data["model_dirs"] = ["/Volumes/models"]
    target.write_text(json.dumps(data), encoding="utf-8")
    again = config.registry_path()
    assert again == target
    assert json.loads(again.read_text(encoding="utf-8"))["model_dirs"] == ["/Volumes/models"]


def test_registry_override_still_wins(monkeypatch, tmp_path):
    monkeypatch.setenv("LLM_HUB_HOME", str(tmp_path))
    custom = tmp_path / "elsewhere.json"
    monkeypatch.setenv("LLM_HUB_REGISTRY", str(custom))
    assert config.registry_path() == custom


def test_registry_path_without_environment_reads_the_clone(monkeypatch):
    monkeypatch.delenv("LLM_HUB_REGISTRY", raising=False)
    assert config.registry_path(config.ROOT, config.ROOT) == config.ROOT / "config" / "registry.json"


def test_relative_path_prefers_the_data_folder(tmp_path):
    code, data = tmp_path / "code", tmp_path / "data"
    (code / "engines").mkdir(parents=True)
    (data / "engines").mkdir(parents=True)
    assert config._expand("./engines", data, code) == data / "engines"


def test_relative_path_falls_back_to_the_code_folder(tmp_path):
    """The window keeps its data in Application Support and its engines in the clone."""
    code, data = tmp_path / "code", tmp_path / "data"
    (code / "engines").mkdir(parents=True)
    data.mkdir()
    assert config._expand("./engines", data, code) == code / "engines"


def test_relative_path_points_at_the_data_folder_before_it_exists(tmp_path):
    """An engine that is not installed yet belongs in the data folder, where Install puts it."""
    code, data = tmp_path / "code", tmp_path / "data"
    code.mkdir()
    data.mkdir()
    assert config._expand("./engines", data, code) == data / "engines"


def test_absolute_and_empty_paths_are_untouched(tmp_path):
    assert config._expand("~/models", tmp_path, tmp_path) is not None
    assert config._expand(None, tmp_path, tmp_path) is None


def test_settings_file_lives_in_the_data_folder(monkeypatch, tmp_path):
    monkeypatch.setattr(settings, "SETTINGS_PATH", tmp_path / "config" / "settings.json")
    settings.save({"hf_token": "hf_test"})
    assert (tmp_path / "config" / "settings.json").exists()
    assert (tmp_path / "config" / "settings.json").stat().st_mode & 0o777 == 0o600


def test_the_shipped_registry_is_found_inside_an_application_bundle(monkeypatch, tmp_path):
    """In a bundle the package sits in Contents/Resources, so ROOT is Contents and the file is beside it."""
    resources = tmp_path / "App" / "Contents" / "Resources"
    (resources / "llm_hub").mkdir(parents=True)
    (resources / "config").mkdir(parents=True)
    shipped = resources / "config" / "registry.json"
    shipped.write_text('{"engines": {}, "models": {}}', encoding="utf-8")
    monkeypatch.setattr(config, "__file__", str(resources / "llm_hub" / "config.py"))
    assert config.shipped_registry(tmp_path / "App" / "Contents") == shipped


def test_a_data_folder_is_filled_from_the_registry_beside_the_bundle(monkeypatch, tmp_path):
    """The copy that gives a fresh install its engines comes from the same place the panel reads."""
    resources = tmp_path / "App" / "Contents" / "Resources"
    (resources / "llm_hub").mkdir(parents=True)
    (resources / "config").mkdir(parents=True)
    (resources / "config" / "registry.json").write_text('{"engines": {}, "models": {}}', encoding="utf-8")
    monkeypatch.setattr(config, "__file__", str(resources / "llm_hub" / "config.py"))
    data = tmp_path / "data"
    copied = config.registry_path(tmp_path / "App" / "Contents", data)
    assert copied == data / "config" / "registry.json"
    assert copied.exists()


def test_the_code_folder_inside_the_bundle_reads_its_neighbour_not_the_data_folder(monkeypatch, tmp_path):
    """A data folder inside the code folder is the clone case: one file, not two."""
    resources = tmp_path / "App" / "Contents" / "Resources"
    (resources / "llm_hub").mkdir(parents=True)
    (resources / "config").mkdir(parents=True)
    shipped = resources / "config" / "registry.json"
    shipped.write_text('{"engines": {}, "models": {}}', encoding="utf-8")
    monkeypatch.setattr(config, "__file__", str(resources / "llm_hub" / "config.py"))
    assert config.registry_path(tmp_path / "App" / "Contents", resources) == shipped
