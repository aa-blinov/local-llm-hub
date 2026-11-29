"""Opening the window must not load a model by itself."""
from types import SimpleNamespace

import pytest

from llm_hub.app import autostart_enabled

REGISTRY_SAYS_YES = SimpleNamespace(autostart=True)
REGISTRY_SAYS_NO = SimpleNamespace(autostart=False)


def test_the_registry_decides_by_default(monkeypatch):
    monkeypatch.delenv("LLM_HUB_AUTOSTART", raising=False)
    assert autostart_enabled(REGISTRY_SAYS_YES) is True
    assert autostart_enabled(REGISTRY_SAYS_NO) is False


@pytest.mark.parametrize("value", ["0", "false", "no", "off"])
def test_the_window_turns_it_off(monkeypatch, value):
    monkeypatch.setenv("LLM_HUB_AUTOSTART", value)
    assert autostart_enabled(REGISTRY_SAYS_YES) is False


def test_an_empty_value_is_the_same_as_no_value(monkeypatch):
    monkeypatch.setenv("LLM_HUB_AUTOSTART", "")
    assert autostart_enabled(REGISTRY_SAYS_YES) is True
    assert autostart_enabled(REGISTRY_SAYS_NO) is False


@pytest.mark.parametrize("value", ["1", "true", "yes", "on", " TRUE "])
def test_it_can_be_turned_on_explicitly(monkeypatch, value):
    monkeypatch.setenv("LLM_HUB_AUTOSTART", value)
    assert autostart_enabled(REGISTRY_SAYS_NO) is True
