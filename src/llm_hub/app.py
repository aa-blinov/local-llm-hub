"""FastAPI application: the HTTP API and the web interface."""
import os
import signal
import subprocess
import sys
import threading
import time
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import settings as st
from .components import Components, Jobs
from .config import ROOT, REGISTRY_PATH, load, load_user_models, registry_stamp, reload_into, save_model_dirs
from .usermodels import ModelAddError, add_user_model, remove_user_model
from .recommend import memory_gib, recommend
from .hardware import COMMON_CONFIGURATIONS, current_profile
from .downloads import DownloadManager
from .opencode import sync_config, status_config
from .preflight import BUDGET_SHARE, context_need_gib, estimate, fit_matrix, recommend_context
from .supervisor import Supervisor, history_tail, memory, port_busy

STATIC = Path(__file__).parent / "static"           # fonts and the monos-ui kit css
APP_DIR = STATIC / "app"                            # the built panel


def watch_parent(parent: int, on_gone, interval: float = 2.0) -> threading.Thread:
    """Call `on_gone` once this process no longer belongs to the window that started it.

    A window that is force-quit cannot run its own shutdown, and a panel left behind keeps
    the port and, worse, a loaded model. The check is cheap and runs in a daemon thread.
    """
    def watch():
        while True:
            time.sleep(interval)
            if os.getppid() != parent:
                on_gone()
                return

    thread = threading.Thread(target=watch, daemon=True)
    thread.start()
    return thread


def autostart_enabled(reg) -> bool:
    """Whether the panel loads a model as it starts.

    The registry answers, unless LLM_HUB_AUTOSTART says otherwise. The application window
    turns it off: opening a window is not a reason to load eighteen gigabytes.
    """
    override = os.environ.get("LLM_HUB_AUTOSTART")
    if override is not None and override.strip():
        return override.strip().lower() in ("1", "true", "yes", "on")
    return bool(reg.autostart)


def _home_short(p) -> str:
    """Show paths under the home folder as ~/..., so the interface does not expose the user name."""
    s, home = str(p), str(Path.home())
    return "~" + s[len(home):] if s.startswith(home) else s


class StartBody(BaseModel):
    model: str | None = None
    # The engine to run the model on. None keeps the model's own engine, which is what an older
    # page and the presets send.
    engine: str | None = None
    preset: str | None = None
    ctx: int | None = None
    prefill: int | None = None
    apc: bool | None = None
    apc_mem_gb: float | None = None
    ngl: int | None = None
    kv_bits: int | None = None  # 8 or 4: compress the KV cache (MLX only); None keeps full precision


class ChatBody(BaseModel):
    prompt: str
    max_tokens: int = Field(300, ge=1, le=2048)
    mode: str | None = None


class ModelBody(BaseModel):
    model: str


class ComponentBody(BaseModel):
    id: str


class FolderBody(BaseModel):
    path: str = ""
    # The page may send several folders at once, one per line in the field.
    paths: list[str] = []


class RepoBody(BaseModel):
    repo: str


class KeyBody(BaseModel):
    key: str


class SettingsBody(BaseModel):
    autostart: bool | None = None
    start_view: str | None = None
    download_dir: str | None = None
    hf_token: str | None = None
    swap_warn_gb: float | None = None
    engine_port: int | None = None
    theme: str | None = None


def add_folders(reg, wanted: list[str], path: Path = REGISTRY_PATH) -> dict:
    """Add one folder, or several at once, and say what happened to each.

    A folder of models, a whole drive and a model folder itself are the same thing here: the search
    starts at every path and stops at the first model it meets, so a single model folder adds
    exactly that model. Paths that do not exist and paths already in the list are named in `note`
    instead of stopping the others.
    """
    if not wanted:
        return {"ok": False, "error": "write the path of a folder first"}
    known = [os.path.expanduser(d) for d in reg.model_dirs]
    added, problems = [], []
    for raw in wanted:
        here = os.path.expanduser(raw.strip())
        if not os.path.isdir(here):
            problems.append(f"{raw.strip()}: this folder does not exist")
        elif here in known:
            problems.append(f"{raw.strip()}: already in the list")
        else:
            known.append(here)
            added.append(raw.strip())
    if not added:
        return {"ok": False, "error": "; ".join(problems)}
    dirs = reg.model_dirs + added
    save_model_dirs(dirs, path)
    reg.model_dirs = dirs
    answer = {"ok": True, "found": reg.refresh_discovered(), "added": added}
    if problems:
        answer["note"] = "; ".join(problems)
    return answer


def memory_limit(reg, key: str, opts: dict, total: float | None) -> tuple[dict, str | None]:
    """Trim the context when the engine that will really run does not fit this Mac.

    The engine is the one the start carries, not the model's own: a model whose weights run on MLX can
    be started on a server that ignores the context entirely, and trimming for that server would send
    a person a message about a limit that is not theirs.
    """
    m = reg.models.get(key)
    if m is None or total is None:
        return opts, None
    engine_key = opts.get("engine") or m.engine
    engine = reg.engines.get(engine_key)
    effective = {**reg.default, **opts}
    if engine is None or engine_key != "mlx" or not engine.ctx_choices or not effective.get("ctx"):
        return opts, None
    apc_cap = 6.0 if total >= 48 else 2.0  # same cap the advice uses
    apc_gib = min(float(effective.get("apc_mem_gb", apc_cap)), apc_cap) if effective.get("apc", True) else 0.0
    ctx = int(effective["ctx"])
    kv_bits = effective.get("kv_bits")
    need = context_need_gib(m, ctx, apc_gib, kv_bits)
    if need is None or need <= total * BUDGET_SHARE:
        return opts, None
    advice = recommend_context(m, engine.ctx_choices, total, apc_gib=apc_gib, kv_bits=kv_bits)
    if advice["fits"] and advice["ctx"] < ctx:
        out = {**opts, "ctx": advice["ctx"]}
        return out, (f"Context {ctx // 1024}k does not fit this Mac; "
                     f"started with {advice['ctx'] // 1024}k instead.")
    return opts, (f"Even the smallest context ({min(engine.ctx_choices) // 1024}k) "
                  f"is above the comfortable memory limit of this Mac. Expect swap or a failed start.")

LOCAL_NAMES = {"127.0.0.1", "localhost", "::1", ""}


def _host_of(header: str | None) -> str:
    """The name in a Host or Origin header, without its port and without the brackets of IPv6."""
    value = (header or "").strip().lower()
    if value.startswith("["):
        return value[1:value.find("]")] if "]" in value else value
    return value.rsplit(":", 1)[0]


def _port_of(header: str | None) -> str:
    """The effective port: the explicit one, or the scheme's default port."""
    value = (header or "").strip()
    scheme = value.split("//", 1)[0].lower() if "://" in value else "http"
    default = "443" if scheme == "https" else "80"
    tail = value.split("//")[-1].split("/", 1)[0]  # drop the path and the query
    if "]" in tail:  # [::1]:8765
        tail = tail.split("]", 1)[1]
    if ":" in tail:
        return tail.rsplit(":", 1)[1] or default
    return default


def foreign_request(host: str | None, origin: str | None) -> str | None:
    """Why a request is not from the panel's own page, or None when it may go ahead.

    The panel has no password and listens on a loopback port, so the only thing that keeps another
    page out is where the request came from: a browser on any site can post to 127.0.0.1, and any
    other program on this Mac - a dev server, a notebook, a local site - runs on its own port of
    localhost, which is not the panel. Requests are therefore refused unless the name is this Mac
    and, when the page names a port, that port is the panel's. The buttons that ask macOS for a
    password or open Terminal are exactly why this matters.
    """
    if _host_of(host) not in LOCAL_NAMES:
        return ("This request did not arrive at the panel's own address. Open the panel from this Mac "
                "and use its buttons.")
    if origin is not None:
        if _host_of(origin.split("//")[-1]) not in LOCAL_NAMES:
            return ("This request came from another page, not from the panel. Open the panel from this Mac "
                    "and use its buttons.")
        here, there = _port_of(host), _port_of(origin)
        if there != here:
            return ("This request came from another program on this Mac, not from the panel. Open the "
                    "panel's own address and use its buttons.")
    return None


def create_app() -> FastAPI:
    reg = load()
    # The registry's port is the default; the settings hold the one this Mac actually uses, because
    # 8000 is the first port something else grabs and the interface has to offer a way out.
    wanted = st.load().get("engine_port")
    if isinstance(wanted, int) and 1024 <= wanted <= 65535:
        reg.port = wanted
    sup = Supervisor(reg)
    stamp = {"value": registry_stamp()}

    def refresh_registry():
        """Pick up edits to registry.json or user_models.json without restarting the panel."""
        current = registry_stamp()
        if current != stamp["value"]:
            reload_into(reg, preserve=("port",))
            stamp["value"] = current
    dl = DownloadManager()
    comps = Components(reg, sup, dl)

    def check_launch(key: str, opts: dict) -> tuple[dict, str | None]:
        return memory_limit(reg, key, opts, memory_gib())

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        parent = int(os.environ.get("LLM_HUB_PARENT_PID") or 0)
        if parent:
            # Started by the application window: follow it out, even if it is killed.
            watch_parent(parent, lambda: os.kill(os.getpid(), signal.SIGTERM))
        if autostart_enabled(reg):
            d = reg.default
            if d.get("model") in reg.models:
                opts, _note = check_launch(d["model"], {})
                sup.start(d["model"], opts)
        try:
            yield
        finally:
            dl.close()
            comps.jobs.close()
            sup.stop()

    app = FastAPI(title="Local LLM Hub", lifespan=lifespan)

    @app.middleware("http")
    async def only_from_this_mac(request, call_next):
        problem = foreign_request(request.headers.get("host"), request.headers.get("origin"))
        if problem:
            return JSONResponse({"ok": False, "error": problem}, status_code=403)
        return await call_next(request)
    app.state.supervisor = sup
    # The built panel is served first; the older /static mount keeps the fonts
    # and the monos files.
    app.mount("/static/app", StaticFiles(directory=APP_DIR), name="app")
    app.mount("/static", StaticFiles(directory=STATIC), name="static")

    def model_or_404(key: str):
        if key not in reg.models:
            raise HTTPException(404, "no such model in the registry")
        return reg.models[key]

    @app.get("/")
    def index():
        return FileResponse(APP_DIR / "index.html", headers={"Cache-Control": "no-cache"})

    @app.get("/api/recommend")
    def recommend_model(purpose: str = "code"):
        refresh_registry()
        cands = []
        for key, m in reg.models.items():
            simple = m.simple or {}
            if simple.get("rank") and simple.get("size_gib") is not None:
                cands.append({"key": key, "label": m.label, "size_gib": float(simple["size_gib"]),
                              "resident_size_gib": float(simple.get("resident_size_gib", simple["size_gib"])),
                              "rank": simple["rank"], "speed": simple.get("speed", "")})
        return recommend(cands, purpose, memory_gib())

    @app.get("/api/catalog")
    def catalog():
        refresh_registry()
        return sup.catalog()

    @app.get("/api/status")
    def status():
        return sup.status()

    @app.get("/api/log")
    def log():
        return {"log": Supervisor.log_tail()}

    @app.get("/api/history")
    def history():
        return {"events": history_tail()}

    @app.post("/api/start")
    def start(body: StartBody):
        if body.kv_bits not in (None, 4, 8):
            return {"ok": False, "error": "KV cache compression must be off, 8-bit or 4-bit."}
        key, opts = body.model, {}
        if body.preset:
            pkey, popts = sup.preset_opts(body.preset)
            if pkey is None and not popts:
                return {"ok": False, "error": "no such preset"}
            key = key or pkey
            opts.update(popts)
        key = key or reg.default.get("model")
        opts.update({k: v for k, v in body.model_dump().items()
                     if k not in ("model", "preset") and v is not None})
        opts, note = check_launch(key, opts)
        result = sup.start(key, opts)
        if note and isinstance(result, dict):
            result["note"] = note
        return result

    @app.post("/api/stop")
    def stop():
        return sup.stop()

    @app.get("/api/context-advice")
    def context_advice(model: str, kv_bits: int | None = None, engine: str | None = None):
        m = model_or_404(model)
        total = memory_gib()
        if total is None:
            return {"ok": False, "message": "Memory of this Mac could not be read."}
        # The list offered is the list of the engine that will run the model, not of its own engine.
        chosen = reg.engines.get(engine or "") or reg.engines[m.engine]
        choices = chosen.ctx_choices
        apc_gib = 6.0 if total >= 48 else 2.0  # prefix-cache memory counts against the same budget
        advice = recommend_context(m, choices, total, apc_gib=apc_gib,
                                   kv_bits=kv_bits if kv_bits in (4, 8) else None,
                                   engine_key=chosen.key)
        advice["apc_mem_gb"] = apc_gib
        advice["prefill"] = 512
        return advice

    @app.get("/api/preflight")
    def preflight(model: str, ctx: int, kv_bits: int | None = None, engine: str | None = None):
        m = model_or_404(model)
        engine_key = engine or m.engine
        if engine_key not in reg.engines:
            raise HTTPException(status_code=404, detail="no such engine")
        # The threshold the Settings view offers is the one that decides whether the disk-as-memory
        # sentence appears: a field that changes nothing is worse than no field.
        try:
            swap_warn = float(st.load().get("swap_warn_gb") or 8)
        except (TypeError, ValueError):
            swap_warn = 8.0
        reclaim = 0.0
        if sup.current is not None and sup.current.key == m.key and sup.status()["running"]:
            base = estimate(m, ctx, kv_bits=kv_bits, swap_warn_gib=swap_warn, engine_key=engine_key)
            reclaim = base["resident_weights_gib"] or base["weights_gib"] or 0.0
        return estimate(m, ctx, reclaim_gib=reclaim, kv_bits=kv_bits,
                        swap_warn_gib=swap_warn, engine_key=engine_key)

    @app.get("/api/model-fit")
    def model_fit(model: str, engine: str | None = None):
        m = model_or_404(model)
        engine_key = engine or m.engine
        if engine_key not in reg.engines:
            raise HTTPException(status_code=404, detail="no such engine")
        return fit_matrix(m, engine_key, current_profile(), COMMON_CONFIGURATIONS)

    @app.post("/api/download")
    def download(body: ModelBody):
        return dl.start(model_or_404(body.model))

    @app.get("/api/download/{key}")
    def download_status(key: str):
        return dl.status(model_or_404(key))

    @app.post("/api/download/{key}/cancel")
    def download_cancel(key: str):
        return dl.cancel(model_or_404(key).key)

    @app.post("/api/cache/clear")
    def cache_clear():
        return sup.clear_cache()

    @app.get("/api/opencode")
    def opencode_status():
        return status_config(reg)

    @app.post("/api/opencode/sync")
    def opencode_sync(body: dict | None = None):
        return sync_config(reg, sup, (body or {}).get("ctx"))

    @app.get("/api/components")
    def components_list():
        refresh_registry()
        return comps.list()

    @app.post("/api/components/install")
    def components_install(body: ComponentBody):
        return comps.install(body.id)

    @app.post("/api/components/uninstall")
    def components_uninstall(body: ComponentBody):
        return comps.uninstall(body.id)

    @app.get("/api/jobs/{job_id}")
    def job(job_id: str):
        j = comps.jobs.get(job_id)
        if not j:
            raise HTTPException(404, "no such job")
        return {"state": j["state"], "error": j["error"], "log": Jobs.tail(j)}

    @app.post("/api/jobs/{job_id}/cancel")
    def job_cancel(job_id: str):
        return comps.jobs.cancel(job_id)

    @app.post("/api/homebrew/install")
    def homebrew_install():
        """Open Terminal on Homebrew's own installer: the engine recipes that need brew cannot run without it."""
        from .config import CACHE_DIR
        from .maintenance import open_homebrew_installer

        return open_homebrew_installer(CACHE_DIR)

    @app.post("/api/memory/free")
    def memory_free():
        """Hand back the memory the system is holding as cache. macOS asks for its password."""
        from .maintenance import free_memory

        answer = free_memory()
        answer["memory"] = memory()
        return answer

    @app.get("/api/model-dirs")
    def model_dirs_list():
        return {
            "dirs": reg.model_dirs,
            "found": [{"label": m.label, "engine": m.engine, "path": str(m.resolve() or "")}
                      for m in reg.models.values() if m.origin == "folder"],
        }

    @app.post("/api/model-dirs/add")
    def model_dirs_add(body: FolderBody):
        return add_folders(reg, [p for p in ([body.path] + list(body.paths)) if p and p.strip()])

    @app.post("/api/model-dirs/remove")
    def model_dirs_remove(body: FolderBody):
        dirs = [d for d in reg.model_dirs if d != body.path]
        save_model_dirs(dirs)
        reg.model_dirs = dirs
        n = reg.refresh_discovered()
        return {"ok": True, "found": n}

    @app.get("/api/models/user")
    def user_models_list():
        return {"models": load_user_models()}

    @app.post("/api/models/add")
    def user_models_add(body: RepoBody):
        try:
            return add_user_model(reg, body.repo)
        except ModelAddError as e:
            return {"ok": False, "error": str(e)}

    @app.post("/api/models/remove")
    def user_models_remove(body: KeyBody):
        try:
            return remove_user_model(reg, body.key)
        except ModelAddError as e:
            return {"ok": False, "error": str(e)}

    @app.post("/api/model-dirs/rescan")
    def model_dirs_rescan():
        return {"ok": True, "found": reg.refresh_discovered()}

    @app.get("/api/settings")
    def settings_get():
        data = st.load()
        agents = Path.home() / "Library" / "LaunchAgents"
        # Inside the application window the login item belongs to the window, which is what macOS
        # starts; the panel answers that instead of looking at a launchd agent nobody will load.
        data["in_window"] = bool(os.environ.get("LLM_HUB_PARENT_PID"))
        data["autostart"] = (not data["in_window"]) and any(agents.glob("*llm-hub*.plist"))
        data = st.public(data)  # never expose the token
        data["hf_cache_root"] = _home_short(st.hf_cache_root())
        data["default_hf_cache"] = _home_short(st.DEFAULT_HF_HUB)
        return data

    @app.post("/api/settings")
    def settings_set(body: SettingsBody):
        changes = {k: v for k, v in body.model_dump().items() if v is not None}
        if "download_dir" in changes and changes["download_dir"]:
            d = os.path.expanduser(changes["download_dir"].strip())
            if not os.path.isdir(d):
                return {"ok": False, "error": "this folder does not exist. Create it or choose another one."}
            changes["download_dir"] = d
        if changes.get("hf_token") == "••••":
            changes.pop("hf_token")  # do not overwrite the token with the mask
        if "start_view" in changes and changes["start_view"] not in ("simple", "status", "panel", "components"):
            return {"ok": False, "error": "unknown start view"}
        if "swap_warn_gb" in changes and not (1 <= float(changes["swap_warn_gb"]) <= 64):
            return {"ok": False, "error": "the swap threshold must be between 1 and 64 GB"}
        if "theme" in changes and changes["theme"] not in ("system", "dark", "light"):
            return {"ok": False, "error": "unknown theme: choose system, dark or light"}
        if "engine_port" in changes:
            port = int(changes["engine_port"])
            if not 1024 <= port <= 65535:
                return {"ok": False, "error": "the port must be between 1024 and 65535; 8000 is the usual one"}
            running = sup.status().get("running")
            if running:
                return {"ok": False, "error": "stop the program first, then change the port it listens on"}
            if port != reg.port and port_busy(port):
                return {"ok": False, "error": f"port {port} is already used by another program: choose another one"}
            changes["engine_port"] = port
        autostart = changes.pop("autostart", None)
        saved = st.save(changes)
        if "engine_port" in changes:
            reg.port = int(changes["engine_port"])
        if autostart is not None and not os.environ.get("LLM_HUB_PARENT_PID"):
            # A panel in its window leaves this alone: the application bundle is the login item, and the
            # page asks the window for it. Writing an agent here would start a second panel, with a
            # second data folder and a model of its own, at the next login.
            plist = Path.home() / "Library" / "LaunchAgents" / "com.local.llm-hub.plist"
            script = ROOT / "scripts" / "install_launchd.py"
            if autostart:
                # Only the agent file is written: the panel is already running, no restart needed.
                if script.exists():
                    subprocess.run([sys.executable, str(script), "--write-only"])
            else:
                # disable without restarting the hub: remove the file, the agent is unloaded at the next login
                if plist.exists():
                    plist.unlink()
        return {"ok": True, "settings": st.public(saved)}

    @app.post("/api/chat")
    def chat(body: ChatBody):
        return sup.chat(body.prompt, body.max_tokens, body.mode)

    return app
