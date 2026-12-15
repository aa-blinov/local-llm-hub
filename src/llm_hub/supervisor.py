"""Engine process management: start, stop, auto-restart, status, logs, event history, cache."""
import json
import os
import re
import shutil
import signal
import socket
import subprocess
import threading
import time
from pathlib import Path

from .config import APC_DIR, HISTORY_PATH, LOG_DIR, Model, Registry, sampling_params
from .engines import binary_path, make_adapter
from .procs import kill_group

PAGE = 16384
ENGINE_LOG = LOG_DIR / "engine.log"
# The engine outlives a panel that is killed: it runs in a session of its own, and only this file says
# which process it was. A panel that starts and finds the file alive stops that process before it
# takes the port, so a crash cannot leave a loaded model behind for good.
ENGINE_PID = LOG_DIR / "engine.pid"
RESTART_LIMIT = 3          # auto-restart attempts
RESTART_WINDOW = 600       # window in seconds
DU_TTL = 10.0              # seconds a measured cache size stays valid

_du_cache: dict[str, tuple[float, float]] = {}


def _sh(cmd: list[str]) -> str:
    return subprocess.run(cmd, capture_output=True, text=True).stdout


def _history(event: dict):
    HISTORY_PATH.parent.mkdir(parents=True, exist_ok=True)
    event = {"ts": time.strftime("%Y-%m-%dT%H:%M:%S"), **event}
    with open(HISTORY_PATH, "a", encoding="utf-8") as f:
        f.write(json.dumps(event, ensure_ascii=False) + "\n")


def history_tail(n: int = 50) -> list[dict]:
    if not HISTORY_PATH.exists():
        return []
    lines = HISTORY_PATH.read_text(encoding="utf-8").splitlines()[-n:]
    out = []
    for line in lines:
        try:
            out.append(json.loads(line))
        except json.JSONDecodeError:
            pass
    return list(reversed(out))


def _command_of(pid: int) -> str:
    """The command line of a process, or an empty string when it is gone."""
    try:
        return _sh(["ps", "-o", "command=", "-p", str(pid)]).strip()
    except Exception:
        return ""


def orphan_engine(binary: Path) -> int | None:
    """The engine process a killed panel left behind: a live pid whose command names the engine."""
    try:
        pid = int(ENGINE_PID.read_text(encoding="utf-8").strip())
    except (OSError, ValueError):
        return None
    if pid <= 1 or pid == os.getpid():
        return None
    command = _command_of(pid)
    if not command or str(binary) not in command:
        return None  # the pid now belongs to something else: never kill a stranger
    return pid


def port_busy(port: int) -> bool:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.settimeout(0.5)
        return s.connect_ex(("127.0.0.1", port)) == 0


# Sampling for the panel's own test chat. Ornith's model card recommends these for general tasks;
# greedy decoding (temperature 0) made one reasoning model loop on a coding task in our tests.
SAMPLING = {"temperature": 0.6, "top_p": 0.95, "top_k": 20}


class Supervisor:
    def __init__(self, reg: Registry):
        self.reg = reg
        self.proc: subprocess.Popen | None = None
        self.current: Model | None = None
        self.engine_key: str | None = None  # the engine running `current`, chosen per start
        self.started_at: float | None = None  # when the running engine was started
        self.last_answer: dict | None = None  # tokens and speed of the last test answer
        self.opts: dict = {}
        self.user_stop = False
        self.restarts: list[float] = []
        self._log = None  # the engine's own log, closed when a new engine replaces it
        self._lock = threading.Lock()
        LOG_DIR.mkdir(parents=True, exist_ok=True)
        try:
            self.clear_orphan()
        except Exception:
            pass  # a leftover file is not a reason to refuse to start the panel
        threading.Thread(target=self._watchdog, daemon=True).start()

    # --- process ---
    def _alive(self) -> bool:
        return self.proc is not None and self.proc.poll() is None

    def running_pid(self) -> int | None:
        return self.proc.pid if self._alive() else None

    def _close_log(self):
        if self._log is not None:
            try:
                self._log.close()
            except OSError:
                pass
            self._log = None

    def _spawn(self, model: Model, opts: dict, engine_key: str | None = None) -> dict:
        engine = self.reg.engines[engine_key or model.engine]
        adapter = make_adapter(engine, self.reg.port)
        adapter.prepare(model, opts)
        argv, env = adapter.build_command(model, opts)
        self._close_log()  # a restart writes a new log: the old handle must not stay open
        log = open(ENGINE_LOG, "w")
        self._log = log
        log.write(f"# {model.label} ({engine.label})\n# {' '.join(argv)}\n")
        log.flush()
        self.proc = subprocess.Popen(argv, stdout=log, stderr=subprocess.STDOUT, env=env,
                                     start_new_session=True)
        try:
            ENGINE_PID.write_text(str(self.proc.pid), encoding="utf-8")
        except OSError:
            pass
        self.current = model
        self.engine_key = engine.key
        self.started_at = time.time()
        self.last_answer = None
        self.opts = opts
        self.user_stop = False
        return {"ok": True, "pid": self.proc.pid}

    def start(self, model_key: str, opts: dict) -> dict:
        with self._lock:
            if model_key not in self.reg.models:
                return {"ok": False, "error": "unknown model"}
            model = self.reg.models[model_key]
            if not model.exists:
                return {"ok": False, "error": "model files not found: download the model first"}
            # The engine is the person's choice, not the model's: the same MLX folder runs on the MLX
            # server, on mlx-lm, on Rapid-MLX or on oMLX. A model that cannot run there is refused here.
            wanted = opts.pop("engine", None) or model.engine
            if wanted not in self.reg.engines:
                return {"ok": False, "error": "unknown engine"}
            if not model.runs_on(wanted):
                return {"ok": False, "error": f"{model.label} cannot run on {self.reg.engines[wanted].label}"}
            engine = self.reg.engines[wanted]
            if self._alive():
                return {"ok": False, "error": "the engine is already running, stop it first"}
            if not binary_path(engine).exists():
                return {"ok": False, "error": f"engine binary not found: {engine.binary}"}
            if port_busy(self.reg.port):
                return {"ok": False, "error": f"port {self.reg.port} is already in use by another process"}
            opts = {**self.reg.default, **opts}
            if engine.ctx_choices and int(opts["ctx"]) not in engine.ctx_choices:
                return {"ok": False, "error": "context length is not allowed for this engine"}
            res = self._spawn(model, opts, engine.key)
            _history({"event": "start", "model": model.key, "engine": engine.key,
                      "ctx": opts.get("ctx"), "prefill": opts.get("prefill"), "apc": opts.get("apc")})
            return res

    def stop(self) -> dict:
        with self._lock:
            if not self._alive():
                return {"ok": True, "note": "already stopped"}
            self.user_stop = True
            model = self.current.key if self.current else None
            kill_group(self.proc)
        deadline = time.time() + 20
        while time.time() < deadline and self._alive():
            time.sleep(0.3)
        if self._alive():
            try:
                os.killpg(self.proc.pid, signal.SIGKILL)
            except (ProcessLookupError, PermissionError):
                pass  # the group is already gone: the loop above waited for it
        _history({"event": "stop", "model": model})
        ENGINE_PID.unlink(missing_ok=True)
        return {"ok": not self._alive()}

    def clear_orphan(self) -> dict:
        """Stop an engine a killed panel left behind, before it is replaced or the port is taken."""
        binaries = [e.binary for e in self.reg.engines.values() if e.binary]
        for pid in {p for p in (orphan_engine(b) for b in binaries) if p}:
            try:
                os.killpg(pid, signal.SIGTERM)
            except (ProcessLookupError, PermissionError):
                ENGINE_PID.unlink(missing_ok=True)
                continue
            deadline = time.time() + 10
            while time.time() < deadline and _command_of(pid):
                time.sleep(0.3)
            if _command_of(pid):
                try:
                    os.killpg(pid, signal.SIGKILL)
                except (ProcessLookupError, PermissionError):
                    pass
            _history({"event": "orphan_stopped", "pid": pid})
            ENGINE_PID.unlink(missing_ok=True)
            return {"ok": True, "pid": pid}
        ENGINE_PID.unlink(missing_ok=True)
        return {"ok": True, "pid": None}

    def _watchdog(self):
        """Auto-restart if the engine crashed on its own (not by a user stop)."""
        while True:
            time.sleep(2)
            try:
                if self.proc is None or self._alive() or self.user_stop or self.current is None:
                    continue
                code = self.proc.returncode
                model = self.current
                _history({"event": "crash", "model": model.key, "exit_code": code})
                now = time.time()
                self.restarts = [t for t in self.restarts if now - t < RESTART_WINDOW]
                if len(self.restarts) >= RESTART_LIMIT:
                    _history({"event": "gave_up", "model": model.key,
                              "note": f"{RESTART_LIMIT} crashes within {RESTART_WINDOW} s"})
                    self.user_stop = True  # stop trying
                    continue
                self.restarts.append(now)
                with self._lock:
                    # Asked again inside the lock: a Start or a Stop may have won the race while the
                    # watchdog was deciding, and a second engine would be one too many.
                    if self._alive() or self.user_stop:
                        continue
                    # A restart runs the same engine as the start that came before it.
                    self._spawn(model, self.opts, self.engine_key)
                _history({"event": "restart", "model": model.key})
            except Exception as e:  # the watchdog must not die
                _history({"event": "watchdog_error", "error": str(e)[:200]})

    # --- status ---
    def status(self) -> dict:
        alive = self._alive()
        ready, loaded = (False, None)
        load_error = None
        model = self.current if alive else None
        if alive and model:
            adapter = make_adapter(self.reg.engines[self.engine_key or model.engine], self.reg.port)
            ready, loaded = adapter.ready()
            if not ready:
                load_error = adapter.load_error()
        return {
            "load_error": load_error,
            "running": alive,
            "pid": self.running_pid(),
            "ready": ready,
            "model": model.key if model else None,
            "model_label": model.label if model else None,
            "engine": (self.engine_key or model.engine) if model else None,
            "opts": self.opts if alive else None,
            "rss_gib": self._rss(self.proc.pid) if alive else None,
            "uptime_s": round(time.time() - self.started_at) if alive and self.started_at else None,
            "last_answer": self.last_answer if alive else None,
            "memory": memory(),
            "apc_disk_gib": _du_gib(APC_DIR),
            "restarts_recent": len(self.restarts),
        }

    def catalog(self) -> dict:
        models = {k: {"label": m.label, "engine": m.engine, "engines": m.engine_list,
                      "exists": m.exists, "notes": m.notes,
                      "repo": m.repo, "can_download": bool(m.repo), "simple": m.simple,
                      "ctx_choices": (m.memory or {}).get("context_choices") or [],
                      "modes": [{"key": k, "label": v.get("label", k)} for k, v in ((m.sampling or {}).get("modes") or {}).items()],
                      "default_mode": (m.sampling or {}).get("default")}
                  for k, m in self.reg.models.items()}
        engines = {k: {"label": e.label, "ctx_choices": e.ctx_choices, "prefill_choices": e.prefill_choices,
                       "binary_ok": e.binary.exists()} for k, e in self.reg.engines.items()}
        return {"models": models, "engines": engines, "default": self.reg.default,
                "presets": {k: self._preset_view(k, v) for k, v in self.reg.presets.items()},
                "port": self.reg.port}

    def _preset_view(self, key: str, p: dict) -> dict:
        model = self.reg.models.get(p.get("model"))
        return {"label": p.get("label", key), "model": p.get("model"),
                # The preset belongs to its model, not to whatever ran last: a preset that carried the
                # engine of the previous start would send the model to a server it was not written for.
                "engine": model.engine if model else None,
                "ctx": p.get("ctx"), "prefill": p.get("prefill"),
                "apc": p.get("apc"), "apc_mem_gb": p.get("apc_mem_gb")}

    def preset_opts(self, name: str) -> tuple[str | None, dict]:
        p = self.reg.presets.get(name)
        if not p:
            return None, {}
        opts = {k: v for k, v in p.items() if k not in ("label", "model")}
        return p.get("model"), opts

    def chat(self, prompt: str, max_tokens: int, mode: str | None = None) -> dict:
        import urllib.request
        if not self._alive() or self.current is None:
            return {"ok": False, "error": "the engine is not running"}
        adapter = make_adapter(self.reg.engines[self.engine_key or self.current.engine], self.reg.port)
        ready, loaded = adapter.ready()
        if not ready:
            return {"ok": False, "error": "the model is still loading"}
        body = {
            "model": adapter.chat_model_id(self.current, loaded),
            "messages": [{"role": "user", "content": prompt}],
            "max_tokens": min(int(max_tokens), 2048),
            **(sampling_params(self.current, mode) or SAMPLING),
            # Deliberate: the panel's test chat is a quick check, so the model's reasoning is switched off.
            # Benchmarks ran with the default (reasoning on), so this check is faster but not identical.
            "reasoning_effort": "none",
            "chat_template_kwargs": {"enable_thinking": False},
        }
        req = urllib.request.Request(f"http://127.0.0.1:{self.reg.port}/v1/chat/completions",
                                     data=json.dumps(body).encode(),
                                     headers={"Content-Type": "application/json"})
        t = time.time()
        try:
            with urllib.request.urlopen(req, timeout=1800) as r:
                d = json.load(r)
        except Exception as e:
            return {"ok": False, "error": str(e)}
        dt = time.time() - t
        # A server may answer without usage counters: the answer is still the answer, and the speed
        # is simply not known rather than the request failing with a key error.
        usage = d.get("usage") or {}
        n = usage.get("completion_tokens")
        res = {"ok": True, "answer": (d.get("choices") or [{}])[0].get("message", {}).get("content") or "",
               "prompt_tokens": usage.get("prompt_tokens"), "completion_tokens": n,
               "seconds": round(dt, 2), "tok_s": round(n / dt, 1) if n and dt else None}
        self.last_answer = {"tok_s": res["tok_s"], "completion_tokens": n, "seconds": res["seconds"],
                            "at": time.strftime("%H:%M")}
        _history({"event": "chat", "model": self.current.key, "prompt_tokens": res["prompt_tokens"],
                  "completion_tokens": n, "seconds": res["seconds"], "tok_s": res["tok_s"]})
        return res

    def clear_cache(self) -> dict:
        if self._alive():
            return {"ok": False, "error": "stop the engine first: the cache is in use"}
        if APC_DIR.exists():
            shutil.rmtree(APC_DIR)
        APC_DIR.mkdir(parents=True, exist_ok=True)
        _du_cache.pop(str(APC_DIR), None)  # the number measured before the removal is now wrong
        _history({"event": "cache_cleared"})
        return {"ok": True, "apc_disk_gib": _du_gib(APC_DIR)}

    @staticmethod
    def log_tail(n: int = 150) -> str:
        if not ENGINE_LOG.exists():
            return ""
        return "\n".join(ENGINE_LOG.read_text(errors="replace").splitlines()[-n:])

    @staticmethod
    def _rss(pid: int) -> float | None:
        out = _sh(["ps", "-o", "rss=", "-p", str(pid)]).strip()
        return round(int(out) / 2**20, 2) if out.isdigit() else None


def memory() -> dict:
    vm = _sh(["vm_stat"])

    def pages(name):
        m = re.search(rf"{name}:\s+(\d+)", vm)
        return int(m.group(1)) if m else 0

    gib = lambda p: round(p * PAGE / 2**30, 2)
    swap = _sh(["sysctl", "-n", "vm.swapusage"])
    used = re.search(r"used = ([\d.]+)M", swap)
    total = re.search(r"total = ([\d.]+)M", swap)
    return {
        "free_gib": gib(pages("Pages free")),
        "active_gib": gib(pages("Pages active")),
        "inactive_gib": gib(pages("Pages inactive")),
        "wired_gib": gib(pages("Pages wired down")),
        "compressor_gib": gib(pages("Pages occupied by compressor")),
        "swap_used_gib": round(float(used.group(1)) / 1024, 2) if used else None,
        "swap_total_gib": round(float(total.group(1)) / 1024, 2) if total else None,
    }


def _du_gib(p: Path, ttl: float = DU_TTL) -> float:
    """Disk usage of a folder in GiB, remembered for `ttl` seconds.

    The panel asks for this on every status poll (every 4 s), and `du` walks the whole
    cache, which holds thousands of prefix-cache files after a long session.
    """
    key = str(p)
    now = time.time()
    known = _du_cache.get(key)
    if known is not None and now - known[0] < ttl:
        return known[1]
    size = _measure_dir_gib(p)
    _du_cache[key] = (now, size)
    return size


def _measure_dir_gib(p: Path) -> float:
    if not p.exists():
        return 0.0
    out = _sh(["du", "-sk", str(p)]).split()
    return round(int(out[0]) / 2**20, 2) if out else 0.0
