"""Background model downloads from Hugging Face, with progress and resume.

snapshot_download resumes unfinished files (*.incomplete) on a repeated run.
Progress is the size of the finished blobs in the cache relative to the repository size from the API.
"""
import hashlib
import json
import os
import subprocess
import sys
import threading
import time
import urllib.request
from pathlib import Path

from .config import CACHE_DIR, Model
from .procs import kill_group, kill_recorded_group, process_marker
from .storage import atomic_write_json


def _hf_cache_root() -> Path:
    from .settings import hf_cache_root
    return hf_cache_root()


def _blobs_dir(repo: str) -> Path:
    return _hf_cache_root() / ("models--" + repo.replace("/", "--")) / "blobs"


def repo_size_bytes(repo: str) -> int | None:
    """Total repository size from the Hugging Face API."""
    try:
        with urllib.request.urlopen(f"https://huggingface.co/api/models/{repo}?blobs=true", timeout=20) as r:
            d = json.load(r)
    except Exception:
        return None
    return sum((f.get("size") or 0) for f in d.get("siblings", []))


def _dir_bytes(p: Path) -> int:
    """Bytes on disk in this folder, leaving out unfinished files.

    snapshot_download writes into *.incomplete until a file is complete, so counting those
    made the progress bar claim more than was actually downloaded.
    """
    total = 0
    if not p.exists():
        return 0
    for root, _, files in os.walk(p):
        for name in files:
            if name.endswith(".incomplete"):
                continue
            try:
                total += os.path.getsize(os.path.join(root, name))
            except OSError:
                pass
    return total


def friendly_download_error(e: Exception, repo: str) -> str:
    """A plain-language message instead of a raw Hugging Face error."""
    from .settings import hf_token
    text = str(e)
    name = type(e).__name__
    if name == "GatedRepoError" or "GatedRepoError" in text or "401 Client Error" in text or "403 Client Error" in text:
        if hf_token():
            return ("The token was rejected or this account has no access to the model. Check the token "
                    "and accept the terms on the model page on huggingface.co.")
        return ("This model is gated. Open its page on huggingface.co and accept the terms, "
                "then add your Hugging Face token under Settings.")
    if name == "RepositoryNotFoundError" or "RepositoryNotFoundError" in text:
        return f"Model {repo} was not found on Hugging Face. Check the repository name."
    return "The download was interrupted. Start it again: it resumes from where it stopped. " + text[:120]


class DownloadManager:
    def __init__(self):
        self._jobs: dict[str, dict] = {}
        self._lock = threading.Lock()
        self._dir = CACHE_DIR / "downloads"
        self._dir.mkdir(parents=True, exist_ok=True)
        self._recover()

    def _state_path(self, key: str) -> Path:
        name = hashlib.sha1(key.encode()).hexdigest()
        return self._dir / f"{name}.json"

    def _save(self, key: str, job: dict) -> None:
        data = {k: v for k, v in job.items() if k != "proc"}
        proc = job.get("proc")
        if proc is not None and proc.poll() is None:
            data["pid"] = proc.pid
            data["marker"] = process_marker(proc.pid)
        atomic_write_json(self._state_path(key), data)

    def _recover(self) -> None:
        for path in self._dir.glob("*.json"):
            try:
                job = json.loads(path.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                continue
            key = job.get("key")
            if not key:
                continue
            if job.get("state") == "running":
                killed = kill_recorded_group(job.get("pid"), job.get("marker", ""))
                job["state"] = "cancelled" if killed else "error"
                job["error"] = ("The panel restarted, so the download was stopped."
                                if killed else "The panel restarted before the download finished.")
                atomic_write_json(path, job)
            self._jobs[key] = job

    def start(self, model: Model) -> dict:
        if not model.repo:
            return {"ok": False, "error": "the model has no Hugging Face repository"}
        with self._lock:
            job = self._jobs.get(model.key)
            if job and job["state"] == "running":
                return {"ok": False, "error": "the download is already running"}
            job = {"key": model.key, "state": "running", "repo": model.repo, "error": None,
                   "total_bytes": None, "started": time.time()}
            self._jobs[model.key] = job
            self._save(model.key, job)
        threading.Thread(target=self._run, args=(model.key, model.repo, job), daemon=True).start()
        return {"ok": True}

    def _run(self, key: str, repo: str, job: dict):
        from .settings import hf_cache_root, hf_token
        try:
            job["total_bytes"] = repo_size_bytes(repo)
            self._save(key, job)
            if job["state"] == "cancelled":
                return  # cancelled while the size was being read: no worker is started at all
            env = dict(os.environ)
            token = hf_token()
            if token:
                env["HF_TOKEN"] = token
            proc = subprocess.Popen(
                [sys.executable, "-m", "llm_hub.download_worker", repo, str(hf_cache_root()), str(os.getpid())],
                env=env, stderr=subprocess.PIPE, stdout=subprocess.DEVNULL, text=True,
                start_new_session=True)  # own process group, so cancel can stop it and its children
            job["proc"] = proc
            self._save(key, job)
            if job["state"] == "cancelled":
                kill_group(proc)  # cancelled a moment before the process existed
            _, err = proc.communicate()
            if job["state"] == "cancelled":
                return
            if proc.returncode == 0:
                job["state"] = "done"
            else:
                job["state"] = "error"
                job["error"] = friendly_download_error(RuntimeError((err or "").strip()[-400:]), repo)
        except Exception as e:
            if job["state"] != "cancelled":
                job["state"] = "error"
                job["error"] = friendly_download_error(e, repo)
        finally:
            job.pop("proc", None)
            self._save(key, job)

    def cancel(self, key: str) -> dict:
        """Stop a running download. Files already downloaded stay, so a later download resumes."""
        with self._lock:
            job = self._jobs.get(key)
            if not job or job["state"] != "running":
                return {"ok": False, "error": "no download is running for this model"}
            job["state"] = "cancelled"
            proc = job.get("proc")
        kill_group(proc)
        self._save(key, job)
        return {"ok": True}

    def close(self) -> None:
        for key, job in self._jobs.items():
            if job["state"] != "running":
                continue
            job["state"] = "cancelled"
            proc = job.get("proc")
            if proc is not None and proc.poll() is None:
                kill_group(proc)
            self._save(key, job)

    def status(self, model: Model) -> dict:
        job = self._jobs.get(model.key)
        done = _dir_bytes(_blobs_dir(model.repo)) if model.repo else 0
        total = job["total_bytes"] if job else None
        if job is None:
            state = "idle"
        else:
            state = job["state"]
        percent = None
        if total:
            percent = min(100.0, round(100.0 * done / total, 1))
        return {"state": state, "repo": model.repo, "error": job["error"] if job else None,
                "done_bytes": done, "total_bytes": total, "percent": percent}
