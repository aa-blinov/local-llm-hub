"""Download progress counts finished files only.

snapshot_download writes into *.incomplete until a file is complete. Counting those bytes
made the bar claim more than was on disk, and the number never matched what a cancel left
behind for the next resume.
"""
import subprocess
import time
from types import SimpleNamespace

from llm_hub import downloads


def test_unfinished_files_are_not_counted(tmp_path):
    blobs = tmp_path / "blobs"
    blobs.mkdir()
    (blobs / "finished").write_bytes(b"x" * 100)
    (blobs / "halfway.incomplete").write_bytes(b"x" * 900)
    assert downloads._dir_bytes(blobs) == 100


def test_missing_folder_is_zero(tmp_path):
    assert downloads._dir_bytes(tmp_path / "nothing") == 0


def test_progress_uses_finished_bytes(monkeypatch, tmp_path):
    blobs = tmp_path / "blobs"
    blobs.mkdir()
    (blobs / "finished").write_bytes(b"x" * 50)
    (blobs / "halfway.incomplete").write_bytes(b"x" * 50)
    monkeypatch.setattr(downloads, "_blobs_dir", lambda repo: blobs)
    manager = downloads.DownloadManager()
    manager._jobs["demo"] = {"state": "downloading", "repo": "owner/name", "error": None,
                             "total_bytes": 100, "started": 0}
    status = manager.status(SimpleNamespace(key="demo", repo="owner/name"))
    assert status["done_bytes"] == 50
    assert status["percent"] == 50.0


def test_cancel_stops_the_download_process(monkeypatch, tmp_path):
    """Cancel reaches the downloader process, not only the state of the job."""
    monkeypatch.setattr(downloads, "_blobs_dir", lambda repo: tmp_path)
    manager = downloads.DownloadManager()
    proc = subprocess.Popen(["sleep", "30"], start_new_session=True)
    manager._jobs["demo"] = {"state": "running", "repo": "owner/name", "error": None,
                             "total_bytes": None, "started": 0, "proc": proc}
    try:
        assert manager.cancel("demo")["ok"]
        assert manager._jobs["demo"]["state"] == "cancelled"
        for _ in range(200):
            if proc.poll() is not None:
                break
            time.sleep(0.02)
        assert proc.poll() is not None, "the downloader kept running after a cancel"
    finally:
        if proc.poll() is None:
            proc.kill()
