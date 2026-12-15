"""Components: engines and models. Install and remove from the interface.

Install and remove run as background jobs; each writes a log to logs/jobs/<id>.log.
Removing a model only deletes its Hugging Face cache entry; files placed by hand are never touched.

An engine installs from its record in the registry, not from a branch here: a pip package (MLX), a
source build (llama.cpp) or a folder that is simply deleted. Adding an engine is adding a record,
so a person gets Install, Remove, the log and the state without a line of Python.
"""
import json
import os
import platform
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import uuid
import urllib.request
from pathlib import Path

from .config import HOME, LOG_DIR, Registry, _expand
from .engines import binary_path
from .maintenance import homebrew
from .procs import kill_group, kill_recorded_group, process_marker
from .storage import atomic_write_json

# The interpreter that runs the panel installs the engine into itself: .venv/bin/python from a
# clone, the bundled interpreter inside an application bundle. Never a hard-coded folder.
PYTHON = Path(sys.executable)
JOBS_DIR = LOG_DIR / "jobs"


def _release_wheel(repo: str, package: str) -> str:
    """URL of the official macOS wheel matching the Python that runs the panel."""
    tag = f"cp{sys.version_info.major}{sys.version_info.minor}"
    request = urllib.request.Request(
        f"https://api.github.com/repos/{repo}/releases/latest",
        headers={"Accept": "application/vnd.github+json", "User-Agent": "local-llm-hub"},
    )
    with urllib.request.urlopen(request, timeout=30) as response:
        release = json.load(response)
    for asset in release.get("assets", []):
        name = asset.get("name", "")
        if (name.startswith(f"{package}-") and name.endswith(".whl")
                and f"-{tag}-{tag}-" in name and "macosx" in name):
            return asset["browser_download_url"]
    raise RuntimeError(
        f"No official {package} wheel was found for Python {sys.version_info.major}.{sys.version_info.minor}. "
        "Install oMLX from its GitHub release page, then try again."
    )


def _dir_size_gib(p: Path) -> float | None:
    if not p.exists():
        return None
    out = subprocess.run(["du", "-sk", str(p)], capture_output=True, text=True).stdout.split()
    return round(int(out[0]) / 2**20, 2) if out else None


class Jobs:
    def __init__(self):
        self._jobs: dict[str, dict] = {}
        self._lock = threading.Lock()
        JOBS_DIR.mkdir(parents=True, exist_ok=True)
        self._recover()

    @staticmethod
    def _state_path(job_id: str) -> Path:
        return JOBS_DIR / f"{job_id}.json"

    def _save(self, job: dict) -> None:
        data = {k: v for k, v in job.items() if k != "proc"}
        proc = job.get("proc")
        if proc is not None and proc.poll() is None:
            data["pid"] = proc.pid
            data["marker"] = process_marker(proc.pid)
        atomic_write_json(self._state_path(job["id"]), data)

    def _recover(self) -> None:
        for path in JOBS_DIR.glob("*.json"):
            try:
                job = json.loads(path.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                continue
            if job.get("state") == "running":
                killed = kill_recorded_group(job.get("pid"), job.get("marker", ""))
                job["state"] = "cancelled" if killed else "error"
                job["error"] = ("The panel restarted, so the operation was stopped."
                                if killed else "The panel restarted before the operation finished.")
                atomic_write_json(path, job)
            if job.get("id"):
                self._jobs[job["id"]] = job
        self._jobs = dict(sorted(self._jobs.items(), key=lambda item: item[1].get("started_at", 0)))

    def submit(self, comp_id: str, action: str, fn) -> dict:
        with self._lock:
            cur = self.latest(comp_id)
            if cur and cur["state"] == "running":
                return {"ok": False, "error": "another operation on this component is already running"}
            job_id = uuid.uuid4().hex[:10]
            log_path = JOBS_DIR / f"{job_id}.log"
            job = {"id": job_id, "comp": comp_id, "action": action, "state": "running",
                   "log": str(log_path), "started": time.strftime("%H:%M:%S"),
                   "started_at": time.time(), "error": None}
            self._jobs[job_id] = job
            self._save(job)
        threading.Thread(target=self._run, args=(job, fn), daemon=True).start()
        return {"ok": True, "job": job_id}

    def _run(self, job: dict, fn):
        _CURRENT.job = job
        _CURRENT.owner = self
        with open(job["log"], "w", encoding="utf-8") as f:
            def log(line: str):
                f.write(line.rstrip() + "\n")
                f.flush()

            try:
                fn(log)
                if job["state"] != "cancelled":
                    job["state"] = "done"
                    log("== done")
            except Exception as e:
                if job["state"] == "cancelled":
                    log("== cancelled")
                else:
                    job["state"] = "error"
                    job["error"] = str(e)[:300]
                    log(f"== error: {e}")
            finally:
                _CURRENT.job = None
                _CURRENT.owner = None
                job.pop("proc", None)
                self._save(job)

    def cancel(self, job_id: str) -> dict:
        """Stop a running install or uninstall. Its log says it was cancelled."""
        job = self._jobs.get(job_id)
        if not job or job["state"] != "running":
            return {"ok": False, "error": "no such running job"}
        job["state"] = "cancelled"
        proc = job.get("proc")
        if proc is not None and proc.poll() is None:
            kill_group(proc)
        self._save(job)
        return {"ok": True}

    def close(self) -> None:
        """Stop work before the panel exits; a hard restart is handled by _recover."""
        for job in self._jobs.values():
            if job["state"] != "running":
                continue
            job["state"] = "cancelled"
            proc = job.get("proc")
            if proc is not None and proc.poll() is None:
                kill_group(proc)
            self._save(job)

    def latest(self, comp_id: str) -> dict | None:
        jobs = [j for j in self._jobs.values() if j["comp"] == comp_id]
        return max(jobs, key=lambda j: j.get("started_at", 0)) if jobs else None

    def get(self, job_id: str) -> dict | None:
        return self._jobs.get(job_id)

    @staticmethod
    def tail(job: dict, n: int = 80) -> str:
        p = Path(job["log"])
        if not p.exists():
            return ""
        return "\n".join(p.read_text(encoding="utf-8", errors="replace").splitlines()[-n:])


_CURRENT = threading.local()  # the job whose thread is running right now, so a cancel can reach its process


def _run(cmd: list[str], log, cwd: Path | None = None):
    job = getattr(_CURRENT, "job", None)
    if job is not None and job.get("state") == "cancelled":
        raise RuntimeError("cancelled")  # the button was pressed while the previous step ran
    log("$ " + " ".join(cmd))
    proc = subprocess.Popen(cmd, cwd=cwd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
                            start_new_session=True)  # own process group, so cancel stops the whole build
    if job is not None:
        job["proc"] = proc
        getattr(_CURRENT, "owner")._save(job)
        if job.get("state") == "cancelled":
            kill_group(proc)  # cancelled in the moment between the check above and this line
    for line in proc.stdout:
        log(line)
    code = proc.wait()
    if job is not None:
        job.pop("proc", None)
    if code != 0:
        if job is not None and job.get("state") == "cancelled":
            raise RuntimeError("cancelled")
        raise RuntimeError(f"command exited with code {code}: {cmd[0]}")


_CACHE_SIZES: dict = {"at": 0.0, "sizes": {}}


def _cache_sizes() -> dict[str, float]:
    now = time.time()
    if now - _CACHE_SIZES["at"] < 30 and _CACHE_SIZES["sizes"]:
        return _CACHE_SIZES["sizes"]
    sizes: dict[str, float] = {}
    try:
        from huggingface_hub import scan_cache_dir
        from .settings import all_hf_roots
        for root in all_hf_roots():
            if not root.exists():
                continue  # do not scan empty or not yet created folders
            for r in scan_cache_dir(str(root)).repos:
                if r.size_on_disk:
                    sizes[r.repo_id] = round(sizes.get(r.repo_id, 0) + r.size_on_disk / 2**30, 2)
    except Exception:
        return _CACHE_SIZES["sizes"]  # keep the last good reading
    _CACHE_SIZES.update(at=now, sizes=sizes)
    return sizes


class Components:
    def __init__(self, reg: Registry, sup, dl):
        self.reg = reg
        self.sup = sup
        self.dl = dl
        self.jobs = Jobs()

    # ---- state ----
    def _installed(self, eng) -> bool:
        """A binary that exists is an engine that is installed; that is what the launcher runs."""
        return self._installed_static(eng)

    def _engine_size(self, eng) -> float | None:
        """Disk used by an engine that keeps its files in a folder of its own."""
        spec = eng.uninstall or {}
        if spec.get("kind") == "folder" and spec.get("path"):
            return _dir_size_gib(_expand(spec["path"]))
        if spec.get("kind") == "wheel" and spec.get("venv"):
            return _dir_size_gib(_expand(spec["venv"]))
        return None

    def list(self) -> dict:
        items = []
        for key, eng in self.reg.engines.items():
            installed = self._installed(eng)
            job = self.jobs.latest(f"engine:{key}")
            items.append({
                "id": f"engine:{key}", "kind": "engine", "label": eng.label,
                "installed": installed, "size_gib": self._engine_size(eng),
                "can_install": not installed, "can_uninstall": installed,
                "job": self._job_view(job),
                "experimental": eng.experimental,
                "note": eng.note + self._missing_requirement(eng),
            })
        for key, m in self.reg.models.items():
            installed = m.exists
            size = self._repo_disk_gib(m.repo) if m.repo else None
            job = self.jobs.latest(f"model:{key}")
            dl_state = self.dl.status(m) if m.repo else None
            items.append({
                "id": f"model:{key}", "kind": "model", "label": m.label,
                "installed": installed, "size_gib": size,
                "can_install": bool(m.repo) and not installed,
                "can_uninstall": installed and m.in_hf_cache and not self._model_running(key),
                "job": self._job_view(job),
                "download": dl_state if dl_state and dl_state["state"] == "running" else None,
                "note": self._model_note(m),
            })
        # One verdict, decided here: Homebrew is offered only when a recipe needs it AND the Mac has
        # none. The view draws the offer from this single answer, so a Mac that has Homebrew can
        # never be told to install it.
        needs_brew = any((e.install or {}).get("kind") == "brew" for e in self.reg.engines.values())
        return {"items": items, "brew": {"missing": needs_brew and homebrew() is None}}

    @staticmethod
    def _requirement_reason(eng) -> str:
        if eng.min_macos and sys.platform == "darwin":
            try:
                current = tuple(int(part) for part in platform.mac_ver()[0].split(".")[:2])
                required = tuple(int(part) for part in eng.min_macos.split(".")[:2])
            except ValueError:
                return ""
            if current and current < required:
                return f"requires macOS {eng.min_macos}+"
        if not Components._installed_static(eng) and (eng.install or {}).get("kind") == "brew" and homebrew() is None:
            return "needs Homebrew"
        return ""

    @staticmethod
    def _installed_static(eng) -> bool:
        if not eng.binary:
            return False
        if binary_path(eng).exists():
            return True
        if (eng.install or {}).get("kind") == "pip":
            return (Path(sys.executable).parent / eng.binary.name).exists()
        return False

    def _missing_requirement(self, eng) -> str:
        """What this Mac lacks for the recipe, named before a person presses Install."""
        reason = self._requirement_reason(eng)
        return f" · {reason}" if reason else ""

    def _model_note(self, m) -> str:
        if m.origin == "folder":
            return f"found in folder: {m.notes.replace('Found in folder ', '')}"
        # The first line already ends with the engine, so the note does not repeat it: it says where
        # the model came from, and the engine choice belongs to the start dialog.
        if not m.repo:
            return "files placed by hand"
        return "in a model folder" if not m.in_hf_cache and m.exists else "repository " + m.repo

    def _job_view(self, job):
        if not job:
            return None
        return {"id": job["id"], "action": job["action"], "state": job["state"],
                "error": job["error"], "started": job["started"]}

    def _repo_disk_gib(self, repo: str) -> float | None:
        """Disk used by a repository, from a scan that is kept for half a minute.

        The list is read every six seconds; walking the whole Hugging Face cache for every model on
        every poll costs more than the number is worth.
        """
        sizes = _cache_sizes()
        return sizes.get(repo)

    def _model_running(self, key: str) -> bool:
        st = self.sup.status()
        return bool(st["running"] and st["model"] == key)

    # ---- install ----
    def install(self, comp_id: str) -> dict:
        if not isinstance(comp_id, str) or ":" not in comp_id:
            return {"ok": False, "error": "unknown component"}
        kind, key = comp_id.split(":", 1)
        if kind == "engine":
            eng = self.reg.engines.get(key)
            if not eng:
                return {"ok": False, "error": "unknown engine"}
            if not eng.install:
                return {"ok": False, "error": f"{eng.label} has no install recipe in the registry"}
            reason = self._requirement_reason(eng)
            if reason:
                return {"ok": False, "error": f"{eng.label} {reason}."}
            return self.jobs.submit(comp_id, "install", lambda log: self._install_engine(eng, log))
        if kind == "model":
            m = self.reg.models.get(key)
            if not m or not m.repo:
                return {"ok": False, "error": "the model has no repository to download from"}
            return self.dl.start(m)
        return {"ok": False, "error": "unknown component"}

    def _install_engine(self, eng, log):
        """Run the recipe in the engine's record and check the program is there afterwards."""
        spec = eng.install or {}
        kind = spec.get("kind")
        if kind == "pip":
            argv = ["uv", "pip", "install", "--python", str(PYTHON), spec["spec"], *spec.get("packages", [])]
            _run(argv, log, cwd=HOME)
        elif kind == "source":
            self._build_source(spec, log)
        elif kind == "brew":
            if homebrew() is None:
                raise RuntimeError(
                    f"Homebrew is not installed, so {eng.label} cannot be installed from here. "
                    "Press Install Homebrew at the top of the Programs list, then press Install again")
            brew = homebrew() or "brew"
            if spec.get("tap"):
                tap = [brew, "tap", spec["tap"]]
                if spec.get("tap_url"):
                    tap.append(spec["tap_url"])
                _run(tap, log, cwd=HOME)
            argv = [brew, "install"] + (["--cask"] if spec.get("cask") else []) + [spec["formula"]]
            _run(argv, log, cwd=HOME)
        elif kind == "wheel":
            self._install_wheel(spec, log)
        elif kind == "installer":
            self._install_installer(spec, log)
        else:
            raise RuntimeError(f"{eng.label}: the registry names an install kind this panel does not know "
                               f"({kind or 'empty'})")
        if not self._installed(eng):
            raise RuntimeError(f"{eng.label} did not appear at {eng.binary} after installation. "
                               "Check the log above for the step that failed")

    def _install_wheel(self, spec: dict, log) -> None:
        """Install an official release wheel into an isolated venv and expose its CLI shim."""
        venv = _expand(spec["venv"])
        python = venv / "bin" / "python"
        if not python.exists():
            _run(["uv", "venv", "--python", str(PYTHON), str(venv)], log, cwd=HOME)
        wheel = _release_wheel(spec["repo"], spec["package"])
        _run(["uv", "pip", "install", "--python", str(python), wheel], log, cwd=HOME)
        if spec.get("extra_packages"):
            # Optional engine extras (oMLX grammar) are installed without their declared
            # dependencies: oMLX carries its own torch stub and the other dependencies are
            # already present in the wheel's environment.
            _run(["uv", "pip", "install", "--python", str(python), "--no-deps",
                  *spec["extra_packages"]], log, cwd=HOME)
        shim = _expand(spec["shim"])
        shim.parent.mkdir(parents=True, exist_ok=True)
        if shim.exists() or shim.is_symlink():
            shim.unlink()
        shim.symlink_to(venv / "bin" / spec.get("binary", spec["package"]))
        log(f"installed: {shim}")

    def _install_installer(self, spec: dict, log) -> None:
        """Download and run an official shell installer without leaving it in the data folder."""
        url = spec["url"]
        log(f"$ download {url}")
        request = urllib.request.Request(url, headers={"User-Agent": "local-llm-hub"})
        with urllib.request.urlopen(request, timeout=120) as response:
            script = response.read()
        fd, name = tempfile.mkstemp(prefix="llm-hub-install-", suffix=".sh")
        path = Path(name)
        try:
            with os.fdopen(fd, "wb") as f:
                f.write(script)
            _run(["sh", str(path)], log, cwd=HOME)
        finally:
            path.unlink(missing_ok=True)

    def _source_folder(self, spec) -> Path:
        return _expand(spec.get("workdir") or f"./cache/{spec['name']}-src")

    def _build_source(self, spec, log):
        """Fetch one pinned commit, then build and copy it."""
        commit = spec.get("commit") or ""
        if not re.fullmatch(r"[0-9a-f]{40}", commit):
            raise RuntimeError(f"{spec.get('name', 'source engine')}: the recipe needs a full commit hash")
        src = self._source_folder(spec)
        src.parent.mkdir(parents=True, exist_ok=True)
        if not (src / ".git").exists():
            _run(["git", "init", str(src)], log)
            _run(["git", "-C", str(src), "remote", "add", "origin", spec["repo"]], log)
        _run(["git", "-C", str(src), "fetch", "--depth", "1", "origin", commit], log)
        _run(["git", "-C", str(src), "checkout", "--detach", "FETCH_HEAD"], log)
        ncpu = subprocess.run(["sysctl", "-n", "hw.ncpu"], capture_output=True, text=True).stdout.strip() or "4"
        build = src / "build"
        _run(["cmake", "-S", str(src), "-B", str(build), *spec.get("cmake", [])], log)
        _run(["cmake", "--build", str(build), "--config", "Release", "-j", ncpu,
              "--target", spec["target"]], log)
        copy_from = build / spec.get("copy_from", "bin")
        copy_to = _expand(spec["copy_to"])
        copy_to.mkdir(parents=True, exist_ok=True)
        for item in copy_from.iterdir():
            dst = copy_to / item.name
            if item.is_dir():
                shutil.copytree(item, dst, dirs_exist_ok=True)
            else:
                shutil.copy2(item, dst)
        log(f"copied to {copy_to}")

    # ---- remove ----
    def uninstall(self, comp_id: str) -> dict:
        if not isinstance(comp_id, str) or ":" not in comp_id:
            return {"ok": False, "error": "unknown component"}
        kind, key = comp_id.split(":", 1)
        if kind == "engine":
            st = self.sup.status()
            if st["running"] and st["engine"] == key:
                return {"ok": False, "error": "the engine is running: stop it first"}
            eng = self.reg.engines.get(key)
            if not eng:
                return {"ok": False, "error": "unknown engine"}
            if not eng.uninstall:
                return {"ok": False, "error": f"{eng.label} has no removal recipe in the registry"}
            return self.jobs.submit(comp_id, "uninstall", lambda log: self._uninstall_engine(eng, log))
        if kind == "model":
            m = self.reg.models.get(key)
            if not m:
                return {"ok": False, "error": "no such model"}
            if not m.in_hf_cache:
                return {"ok": False, "error": "the model is in your own folder. Delete it in Finder or remove the folder from the list"}
            if self._model_running(key):
                return {"ok": False, "error": "the model is running: stop the engine first"}
            return self.jobs.submit(comp_id, "uninstall", lambda log: self._delete_model(m.repo, log))
        return {"ok": False, "error": "unknown component"}

    def _uninstall_engine(self, eng, log):
        """Undo what the engine's record installed: packages, or a folder of its own."""
        spec = eng.uninstall or {}
        kind = spec.get("kind")
        if kind == "pip":
            _run(["uv", "pip", "uninstall", "--python", str(PYTHON), *spec.get("packages", [])], log, cwd=HOME)
        elif kind == "brew":
            _run([homebrew() or "brew", "uninstall"] + (["--cask"] if spec.get("cask") else []) + [spec["formula"]], log, cwd=HOME)
        elif kind == "folder":
            folder = _expand(spec["path"])
            if folder.exists():
                shutil.rmtree(folder)
                log(f"removed: {folder}")
        elif kind == "wheel":
            shim = _expand(spec["shim"])
            if shim.exists() or shim.is_symlink():
                shim.unlink()
                log(f"removed: {shim}")
            venv = _expand(spec["venv"])
            if venv.exists():
                shutil.rmtree(venv)
                log(f"removed: {venv}")
        elif kind == "paths":
            for raw in spec.get("paths", []):
                path = _expand(raw)
                if path.is_symlink() or path.is_file():
                    path.unlink(missing_ok=True)
                    log(f"removed: {path}")
                elif path.exists():
                    shutil.rmtree(path)
                    log(f"removed: {path}")
        else:
            raise RuntimeError(f"{eng.label}: the registry names a removal kind this panel does not know "
                               f"({kind or 'empty'})")

    def _delete_model(self, repo: str, log):
        from huggingface_hub import scan_cache_dir
        from .settings import all_hf_roots
        revs_all = []
        for root in all_hf_roots():
            if not root.exists():
                continue
            info = scan_cache_dir(str(root))
            for r in info.repos:
                if r.repo_id == repo:
                    revs = [rev.commit_hash for rev in r.revisions]
                    if revs:
                        strategy = info.delete_revisions(*revs)
                        log(f"freeing {strategy.expected_freed_size_str} in {root}")
                        strategy.execute()
                        revs_all += revs
        if not revs_all:
            log("this model is not in the cache")
            return
        log(f"removed revisions: {len(revs_all)}")
