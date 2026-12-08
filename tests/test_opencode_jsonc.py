"""opencode sync accepts JSONC and changes only its own provider block."""
from llm_hub import opencode
from llm_hub.config import load


class FakeSupervisor:
    opts = {}

    def status(self):
        return {"running": False}


def _sync(monkeypatch, tmp_path):
    target = tmp_path / "opencode.jsonc"
    monkeypatch.setattr(opencode, "OPENCODE_CONFIG", target)
    monkeypatch.setattr(opencode, "_model_id", lambda reg, key, engine=None: f"test/{key}")
    return target, opencode.sync_config(load(), FakeSupervisor(), requested_ctx=131072)


def test_jsonc_comments_and_other_providers_survive(monkeypatch, tmp_path):
    target = tmp_path / "opencode.jsonc"
    target.write_text('''{
  // user comment
  "provider": {
    "other": {"npm": "keep-me"},
    "local-hub": {"name": "old"},
  },
  "mcp": {},
}
''', encoding="utf-8")
    monkeypatch.setattr(opencode, "OPENCODE_CONFIG", target)
    monkeypatch.setattr(opencode, "_model_id", lambda reg, key, engine=None: f"test/{key}")

    result = opencode.sync_config(load(), FakeSupervisor(), requested_ctx=131072)

    assert result["ok"]
    text = target.read_text(encoding="utf-8")
    assert "// user comment" in text
    assert '"other": {"npm": "keep-me"}' in text
    assert '"mcp": {}' in text
    assert '"name": "Local LLM Hub"' in text
    assert opencode._load()["provider"]["local-hub"]["options"]["baseURL"].endswith(":8000/v1")


def test_missing_provider_is_inserted_into_jsonc(monkeypatch, tmp_path):
    target = tmp_path / "opencode.jsonc"
    target.write_text('{\n  // only a schema\n  "$schema": "https://opencode.ai/config.json",\n}\n', encoding="utf-8")
    monkeypatch.setattr(opencode, "OPENCODE_CONFIG", target)
    monkeypatch.setattr(opencode, "_model_id", lambda reg, key, engine=None: f"test/{key}")

    result = opencode.sync_config(load(), FakeSupervisor(), requested_ctx=131072)

    assert result["ok"]
    text = target.read_text(encoding="utf-8")
    assert "// only a schema" in text
    assert '"provider"' in text and '"local-hub"' in text
    assert opencode._load()["provider"]["local-hub"]["name"] == "Local LLM Hub"


def test_each_sync_gets_its_own_backup(monkeypatch, tmp_path):
    (tmp_path / "opencode.jsonc").write_text("{}\n", encoding="utf-8")
    target, first = _sync(monkeypatch, tmp_path)
    assert first["ok"]
    second = opencode.sync_config(load(), FakeSupervisor(), requested_ctx=131072)
    assert second["ok"]
    assert len(list(tmp_path.glob("opencode.jsonc.bak-*"))) == 2
    assert not list(tmp_path.glob("*.tmp"))


def test_invalid_jsonc_is_reported_without_writing(monkeypatch, tmp_path):
    target = tmp_path / "opencode.jsonc"
    target.write_text('{"provider": ', encoding="utf-8")
    monkeypatch.setattr(opencode, "OPENCODE_CONFIG", target)

    result = opencode.sync_config(load(), FakeSupervisor(), requested_ctx=131072)

    assert result["ok"] is False
    assert "JSONC" in result["error"]
    assert target.read_text(encoding="utf-8") == '{"provider": '
