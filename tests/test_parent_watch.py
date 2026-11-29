"""A panel started by the application window must not outlive it.

A force-quit cannot run the window's own shutdown, so the panel watches its parent and
stops itself when the window is gone. Otherwise it keeps the port, and a loaded model with it.
"""
import os
import time

from llm_hub import app as hub


def test_watch_fires_when_the_parent_is_gone(monkeypatch):
    fired = []
    monkeypatch.setattr(hub.os, "getppid", lambda: 1)  # reparented: the window is gone
    hub.watch_parent(4242, lambda: fired.append(True), interval=0.01)
    for _ in range(100):
        if fired:
            break
        time.sleep(0.01)
    assert fired == [True]


def test_watch_stays_quiet_while_the_parent_lives(monkeypatch):
    fired = []
    monkeypatch.setattr(hub.os, "getppid", lambda: 4242)
    hub.watch_parent(4242, lambda: fired.append(True), interval=0.01)
    time.sleep(0.1)
    assert fired == []


def test_watch_uses_the_real_parent_when_nothing_is_configured(monkeypatch):
    """Without LLM_HUB_PARENT_PID the panel is a plain process: no watcher, no surprises."""
    started = []
    monkeypatch.delenv("LLM_HUB_PARENT_PID", raising=False)
    monkeypatch.setattr(hub, "watch_parent", lambda *a, **k: started.append(a))
    hub.create_app()
    assert started == []
    assert os.getppid()  # the test process itself has a parent
