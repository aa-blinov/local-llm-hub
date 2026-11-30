"""The port the program listens on, and the two ways it can be wrong.

8000 is the first port something else grabs on a Mac with a developer setup, and until now a taken
8000 was a dead end: the panel showed the number and offered nothing. The port is a setting, so it
travels with the other settings, it is refused in words a person can act on, and the panel's own
registry follows it without a restart.
"""
from llm_hub import settings as st


def test_the_default_port_is_the_one_the_registry_ships(tmp_path, monkeypatch):
    monkeypatch.setattr(st, "SETTINGS_PATH", tmp_path / "config" / "settings.json")
    assert st.load()["engine_port"] == 8000
    saved = st.save({"engine_port": 8123})
    assert saved["engine_port"] == 8123
    assert st.load()["engine_port"] == 8123


def test_a_port_outside_the_range_goes_back_to_the_default(tmp_path, monkeypatch):
    monkeypatch.setattr(st, "SETTINGS_PATH", tmp_path / "config" / "settings.json")
    for bad in (80, 70000, 0, -1):
        assert st.save({"engine_port": bad})["engine_port"] == 8000


def test_a_broken_value_in_the_file_does_not_crash_the_panel(tmp_path, monkeypatch):
    path = tmp_path / "config" / "settings.json"
    monkeypatch.setattr(st, "SETTINGS_PATH", path)
    path.parent.mkdir(parents=True)
    path.write_text('{"engine_port": "not a number"}', encoding="utf-8")
    assert st.load()["engine_port"] == "not a number"
    assert st.save({})["engine_port"] == 8000
