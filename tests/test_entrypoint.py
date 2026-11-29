"""The address the panel listens on comes from the environment when it is set."""
from llm_hub import __main__ as entry


def test_port_falls_back_to_the_registry(monkeypatch):
    monkeypatch.delenv("LLM_HUB_UI_PORT", raising=False)
    monkeypatch.delenv("LLM_HUB_HOST", raising=False)
    started = {}

    class FakeUvicorn:
        @staticmethod
        def run(app, factory, host, port, log_level):
            started.update(app=app, factory=factory, host=host, port=port)

    monkeypatch.setattr(entry, "uvicorn", FakeUvicorn)
    entry.main()
    assert started["host"] == "127.0.0.1"
    assert started["port"] == entry.load().ui_port
    assert started["factory"] is True


def test_environment_moves_the_panel_to_another_address(monkeypatch):
    started = {}

    class FakeUvicorn:
        @staticmethod
        def run(app, factory, host, port, log_level):
            started.update(host=host, port=port)

    monkeypatch.setattr(entry, "uvicorn", FakeUvicorn)
    monkeypatch.setenv("LLM_HUB_HOST", "127.0.0.1")
    monkeypatch.setenv("LLM_HUB_UI_PORT", "8797")
    entry.main()
    assert started == {"host": "127.0.0.1", "port": 8797}
