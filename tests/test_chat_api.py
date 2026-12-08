"""The panel's chat request uses fields understood by every supported engine."""
import json
import urllib.request
from types import SimpleNamespace

from llm_hub import supervisor as supervisor_mod


class FakeAdapter:
    def ready(self):
        return True, None

    def chat_model_id(self, model, loaded):
        return model.key


class Answer:
    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def read(self):
        return json.dumps({
            "choices": [{"message": {"content": "ok"}}],
            "usage": {"prompt_tokens": 3, "completion_tokens": 2},
        }).encode()


def test_chat_disables_reasoning_for_openai_and_mlx_lm(monkeypatch):
    sup = object.__new__(supervisor_mod.Supervisor)
    sup.current = SimpleNamespace(key="demo", engine="mlx-lm", sampling=None)
    sup.engine_key = "mlx-lm"
    sup.reg = SimpleNamespace(port=8000, engines={"mlx-lm": object()})
    sup.last_answer = None
    sup._alive = lambda: True
    monkeypatch.setattr(supervisor_mod, "make_adapter", lambda engine, port: FakeAdapter())
    monkeypatch.setattr(supervisor_mod, "_history", lambda event: None)
    captured = {}

    def fake_urlopen(request, timeout):
        captured.update(json.loads(request.data))
        return Answer()

    monkeypatch.setattr(urllib.request, "urlopen", fake_urlopen)

    result = sup.chat("hello", 10)

    assert result["ok"] is True
    assert captured["reasoning_effort"] == "none"
    assert captured["chat_template_kwargs"] == {"enable_thinking": False}
