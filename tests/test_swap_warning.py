"""The disk-as-memory sentence follows the threshold from Settings, not a number of its own."""
from types import SimpleNamespace

import pytest

from llm_hub import preflight

GIB = 2 ** 30
SENTENCE = "The disk is already being used as memory"


@pytest.fixture
def model(monkeypatch):
    monkeypatch.setattr(preflight, "_weights_bytes", lambda m: 8 * GIB)
    monkeypatch.setattr(preflight, "_kv_bytes_per_token", lambda m: 20 * 1024)
    monkeypatch.setattr(preflight, "_vm",
                        lambda: {"free_gib": 40.0, "inactive_gib": 0.0, "swap_used_gib": 9.5})
    return SimpleNamespace(key="test-model", memory=None)


def test_quiet_below_the_threshold(model):
    result = preflight.estimate(model, 65536, swap_warn_gib=12)
    assert result["verdict"] == "ok"
    assert SENTENCE not in result["message"]
    assert result["swap_used_gib"] == pytest.approx(9.5)


def test_named_above_the_threshold(model):
    result = preflight.estimate(model, 65536, swap_warn_gib=8)
    assert SENTENCE in result["message"]
    assert "9.5 GiB" in result["message"]


def test_threshold_of_zero_says_nothing(model):
    result = preflight.estimate(model, 65536, swap_warn_gib=0)
    assert SENTENCE not in result["message"]
