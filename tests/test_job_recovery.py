"""A panel restart must not leave install or download processes running invisibly."""
import hashlib
import json

from llm_hub import components, downloads


def test_install_job_recovery_stops_the_recorded_process(tmp_path, monkeypatch):
    monkeypatch.setattr(components, "JOBS_DIR", tmp_path)
    state = tmp_path / "abc.json"
    state.write_text(json.dumps({
        "id": "abc", "comp": "engine:mlx", "action": "install", "state": "running",
        "log": str(tmp_path / "abc.log"), "started": "12:00:00", "started_at": 1,
        "error": None, "pid": 4242, "marker": "recorded",
    }), encoding="utf-8")
    calls = []
    monkeypatch.setattr(components, "kill_recorded_group",
                        lambda pid, marker: calls.append((pid, marker)) or True)

    jobs = components.Jobs()

    assert calls == [(4242, "recorded")]
    assert jobs.get("abc")["state"] == "cancelled"
    assert "restarted" in jobs.get("abc")["error"]


def test_download_recovery_stops_the_recorded_process(tmp_path, monkeypatch):
    monkeypatch.setattr(downloads, "CACHE_DIR", tmp_path)
    folder = tmp_path / "downloads"
    folder.mkdir()
    key = "demo"
    name = hashlib.sha1(key.encode()).hexdigest()
    (folder / f"{name}.json").write_text(json.dumps({
        "key": key, "state": "running", "repo": "org/demo", "error": None,
        "total_bytes": None, "started": 1, "pid": 4243, "marker": "recorded",
    }), encoding="utf-8")
    calls = []
    monkeypatch.setattr(downloads, "kill_recorded_group",
                        lambda pid, marker: calls.append((pid, marker)) or True)

    manager = downloads.DownloadManager()

    assert calls == [(4243, "recorded")]
    assert manager._jobs[key]["state"] == "cancelled"
    assert "restarted" in manager._jobs[key]["error"]
