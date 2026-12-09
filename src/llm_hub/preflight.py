"""Pre-flight memory estimate: weights + KV cache for the chosen context versus available memory.

The estimate is rough. For hybrid models (linear + full attention) the KV cache grows only in the
full-attention layers, as in the Ornith/Qwen3.5 config. GGUF KV cache is not estimated.
"""
import json
import re
import subprocess
from pathlib import Path

from .config import Model

GIB = 2**30
PAGE = 16384
# Activation buffers and runtime allocations, measured with MLX (prefill step 512), above weights and KV cache:
# about 0.7 GiB at 8k, 1.1 at 32k, 1.6 at 64k, 2.8 at 128k and 5.1 at 256k tokens.
# The generic rule is a line through those points with a small safety margin.
OVERHEAD_BASE_GIB = 0.6
OVERHEAD_PER_64K_GIB = 1.15
PREFILL_PEAK_PER_64K_GIB = 4.0


def overhead_gib(ctx: int) -> float:
    """Runtime overhead for a context of `ctx` tokens; grows with the length of the context."""
    return OVERHEAD_BASE_GIB + OVERHEAD_PER_64K_GIB * ctx / 65536
FP16 = 2             # bytes per KV cache element (default)


def _vm() -> dict:
    out = subprocess.run(["vm_stat"], capture_output=True, text=True).stdout

    def pages(name):
        m = re.search(rf"{name}:\s+(\d+)", out)
        return int(m.group(1)) if m else 0

    free = pages("Pages free") + pages("Pages speculative")
    inactive = pages("Pages inactive")
    swap = subprocess.run(["sysctl", "-n", "vm.swapusage"], capture_output=True, text=True).stdout
    m = re.search(r"used = ([\d.]+)M", swap)
    swap_used = float(m.group(1)) / 1024 if m else 0.0
    return {
        "free_gib": free * PAGE / GIB,
        "inactive_gib": inactive * PAGE / GIB,
        "swap_used_gib": swap_used,
    }


def _weights_bytes(model: Model) -> int | None:
    base = model.resolve()
    if base is None:
        return None
    if base.is_file():
        return base.stat().st_size
    total = 0
    for f in base.rglob("*"):
        if f.is_file() and (f.suffix in (".safetensors", ".gguf") or f.name.endswith(".bin")):
            total += f.stat().st_size if not f.is_symlink() else f.resolve().stat().st_size
    return total


def _declared_weights_bytes(model: Model) -> int | None:
    """Registry size used before the model is downloaded."""
    mem = getattr(model, "memory", None) or {}
    value = mem.get("weights_gib")
    if value is None:
        value = (getattr(model, "simple", None) or {}).get("size_gib")
    try:
        return int(float(value) * GIB) if value is not None else None
    except (TypeError, ValueError):
        return None


def _kv_bytes_per_token(model: Model) -> int | None:
    mem = getattr(model, "memory", None) or {}
    declared = mem.get("kv_bytes_per_token")
    if declared:
        return int(declared)
    base = model.resolve()
    if base is None or base.is_file():
        return None  # GGUF: no model config next to the file, KV is not estimated
    cfg_path = base / "config.json"
    if not cfg_path.exists():
        return None
    cfg = json.loads(cfg_path.read_text(encoding="utf-8"))
    t = cfg.get("text_config", cfg)
    layers = t.get("num_hidden_layers")
    kv_heads = t.get("num_key_value_heads") or t.get("num_attention_heads")
    head_dim = t.get("head_dim") or (t.get("hidden_size", 0) // max(1, t.get("num_attention_heads", 1)))
    if not (layers and kv_heads and head_dim):
        return None
    layer_types = t.get("layer_types")
    if layer_types:
        full = sum(1 for x in layer_types if x == "full_attention")
    elif t.get("full_attention_interval"):
        full = layers // int(t["full_attention_interval"])
    else:
        full = layers
    return full * 2 * kv_heads * head_dim * FP16


BUDGET_SHARE = 0.75  # plan to use at most this share of the Mac's total memory


def overhead_for(model, ctx: int) -> float:
    """Overhead for this model and context: interpolated from its measured points when it has them.

    Beyond the measured range the generic rule is used, which is the conservative side.
    """
    mem = getattr(model, "memory", None) or {}
    pts = mem.get("overhead_gib") or {}
    if not pts:
        return overhead_gib(ctx)
    xs = sorted((int(k), float(v)) for k, v in pts.items())
    if ctx <= xs[0][0]:
        return xs[0][1]
    if ctx >= xs[-1][0]:
        return xs[-1][1] + OVERHEAD_PER_64K_GIB * (ctx - xs[-1][0]) / 65536
    for (x0, y0), (x1, y1) in zip(xs, xs[1:]):
        if x0 <= ctx <= x1:
            return y0 + (y1 - y0) * (ctx - x0) / (x1 - x0)
    return overhead_gib(ctx)


def kv_scale(kv_bits: int | None) -> float:
    """Size of the KV cache relative to fp16 when it is quantized to `kv_bits`.

    Each group of 64 values also stores a 16-bit scale and a 16-bit bias, i.e. half a bit per value.
    Without quantization the factor is 1.
    """
    if not kv_bits:
        return 1.0
    return (kv_bits + 0.5) / 16


def prefill_peak_gib(model: Model, ctx: int) -> float | None:
    """Measured prefill peak for models that publish one, interpolated between context sizes."""
    pts = (getattr(model, "memory", None) or {}).get("prefill_peak_gib") or {}
    if not pts:
        return None
    xs = sorted((int(k), float(v)) for k, v in pts.items())
    if ctx <= xs[0][0]:
        return xs[0][1]
    if ctx >= xs[-1][0]:
        return xs[-1][1] + PREFILL_PEAK_PER_64K_GIB * (ctx - xs[-1][0]) / 65536
    for (x0, y0), (x1, y1) in zip(xs, xs[1:]):
        if x0 <= ctx <= x1:
            return y0 + (y1 - y0) * (ctx - x0) / (x1 - x0)
    return None


def memory_breakdown(model: Model, ctx: int, apc_gib: float = 0.0, kv_bits: int | None = None,
                     engine_key: str | None = None, ssd_offload: bool | None = None) -> dict | None:
    """Weights, KV, runtime and prefill peak for one model/engine/context combination."""
    weights = _weights_bytes(model) or _declared_weights_bytes(model)
    if weights is None:
        return None
    mem = getattr(model, "memory", None) or {}
    engine_key = engine_key or getattr(model, "engine", None)
    offload = ssd_offload if ssd_offload is not None else bool(
        engine_key and engine_key == mem.get("ssd_offload_engine")
    )
    weights_gib = weights / GIB
    resident = float(mem.get("resident_weights_gib", weights_gib)) if offload else weights_gib
    kv_tok = _kv_bytes_per_token(model)
    kv = kv_tok * ctx / GIB * kv_scale(kv_bits) if kv_tok else 0.0
    kv_ram = 0.0 if offload and mem.get("kv_on_ssd") else kv
    overhead = overhead_for(model, ctx)
    ram_total = resident + kv_ram + overhead + apc_gib
    peak = max(ram_total, prefill_peak_gib(model, ctx) or ram_total)
    return {
        "weights_gib": weights_gib,
        "resident_weights_gib": resident,
        "kv_gib": kv,
        "kv_ram_gib": kv_ram,
        "ssd_cache_gib": kv if offload and mem.get("kv_on_ssd") else 0.0,
        "overhead_gib": overhead,
        "ram_total_gib": ram_total,
        "peak_gib": peak,
        "total_gib": peak,
    }


def context_need_gib(model: Model, ctx: int, apc_gib: float = 0.0, kv_bits: int | None = None,
                     engine_key: str | None = None) -> float | None:
    """Memory needed to run `model` at `ctx` tokens, including the measured prefill peak."""
    parts = memory_breakdown(model, ctx, apc_gib, kv_bits, engine_key)
    return parts["total_gib"] if parts else None


def recommend_context(model: Model, choices: list[int], total_gib: float, share: float = BUDGET_SHARE,
                      apc_gib: float = 0.0, kv_bits: int | None = None,
                      engine_key: str | None = None) -> dict:
    """Largest context whose measured prefill peak fits in `share` of the Mac's total memory."""
    if memory_breakdown(model, min(choices or [32768]), engine_key=engine_key) is None:
        return {"ok": False, "message": "Download the model first: its size is needed for the advice."}
    if not choices:
        choices = (getattr(model, "memory", None) or {}).get("context_choices") or []
    if not choices:
        return {"ok": False, "message": "This engine has no context choices."}
    budget = total_gib * share
    options = []
    for ctx in sorted(choices, reverse=True):
        parts = memory_breakdown(model, ctx, apc_gib, kv_bits, engine_key)
        options.append({
            "ctx": ctx,
            "need_gib": round(parts["ram_total_gib"], 1),
            "peak_gib": round(parts["peak_gib"], 1),
            "ssd_cache_gib": round(parts["ssd_cache_gib"], 1),
            "fits": parts["peak_gib"] <= budget,
        })
    fitting = [o["ctx"] for o in options if o["fits"]]
    best = max(fitting) if fitting else min(choices)
    message = (f"Recommended for this Mac ({total_gib:.0f} GiB): {best // 1024}k context."
               if fitting else
               f"Even the smallest context ({min(choices) // 1024}k) is above the comfortable limit for this Mac "
               f"({budget:.0f} GiB of {total_gib:.0f} GiB). Use a smaller model.")
    return {"ok": True, "ctx": best, "fits": bool(fitting), "budget_gib": round(budget, 1),
            "total_gib": round(total_gib, 1), "engine_key": engine_key,
            "options": options, "message": message}


def fit_matrix(model: Model, engine_key: str | None, current: dict, profiles: list[dict]) -> dict:
    """Fit recommendations for the current Mac and common Apple Silicon configurations."""
    engine_key = engine_key or getattr(model, "engine", None)
    mem = getattr(model, "memory", None) or {}
    choices = mem.get("context_choices") or [32768, 65536, 131072, 262144]
    rows = []
    for profile in [current, *profiles]:
        ram = profile.get("ram_gib")
        if ram is None:
            rows.append({**profile, "ctx": None, "fits": False, "verdict": "unknown"})
            continue
        advice = recommend_context(model, choices, float(ram), engine_key=engine_key)
        best = advice.get("ctx")
        parts = memory_breakdown(model, best, engine_key=engine_key) if best else None
        rows.append({
            **profile,
            "ctx": best,
            "fits": advice.get("fits", False),
            "need_gib": round(parts["ram_total_gib"], 1) if parts else None,
            "peak_gib": round(parts["peak_gib"], 1) if parts else None,
            "ssd_cache_gib": round(parts["ssd_cache_gib"], 1) if parts else None,
            "verdict": "fits" if advice.get("fits") else "too-small",
        })
    offload = engine_key == mem.get("ssd_offload_engine")
    formula = (
        "RAM = resident weights + runtime overhead. KV pages to SSD; the measured prefill peak must stay below 75% of RAM."
        if offload else
        "RAM = weights + KV cache + runtime overhead. The measured prefill peak must stay below 75% of RAM."
    )
    return {
        "ok": True,
        "model": model.label,
        "engine": engine_key,
        "formula": formula,
        "rows": rows,
    }


def estimate(model: Model, ctx: int, reclaim_gib: float = 0.0, kv_bits: int | None = None,
             swap_warn_gib: float = 8.0, engine_key: str | None = None) -> dict:
    """reclaim_gib: memory freed if the current run of this same model is stopped.

    swap_warn_gib: the disk-as-memory sentence appears only above the threshold the Settings view
    offers, so the field a person sets is the field that speaks.
    """
    kv_tok = _kv_bytes_per_token(model)
    parts = memory_breakdown(model, ctx, kv_bits=kv_bits, engine_key=engine_key)
    vm = _vm()
    available = vm["free_gib"] + vm["inactive_gib"] + reclaim_gib
    result = {
        "weights_gib": round(parts["weights_gib"], 2) if parts else None,
        "resident_weights_gib": round(parts["resident_weights_gib"], 2) if parts else None,
        "kv_gib": round(parts["kv_gib"], 2) if parts else None,
        "kv_ram_gib": round(parts["kv_ram_gib"], 2) if parts else None,
        "ssd_cache_gib": round(parts["ssd_cache_gib"], 2) if parts else None,
        "overhead_gib": round(parts["overhead_gib"], 2) if parts else round(overhead_for(model, ctx), 2),
        "peak_gib": round(parts["peak_gib"], 2) if parts else None,
        "total_gib": round(parts["total_gib"], 2) if parts else None,
        "available_gib": round(available, 2),
        "reclaim_gib": round(reclaim_gib, 2),
        "swap_used_gib": round(vm["swap_used_gib"], 2),
        "verdict": "unknown",
        "message": "",
    }
    if parts is None:
        result["message"] = "model files not found"
        return result
    total = parts["total_gib"]
    if kv_tok is None:
        result["message"] = "KV cache not estimated (no config.json); estimate uses weights only"
        result["verdict"] = "ok" if total < available * 0.8 else "risk"
        return result
    # The words are the interface's own: a person reads "conversation length" on the field and
    # "disk used as memory" under the memory meter, so the sentence uses those and not the names of
    # the mechanisms behind them.
    if total > available:
        result["verdict"] = "risk"
        result["message"] = (f"About {total:.1f} GiB needed, about {available:.1f} GiB free. "
                             "It will not all fit in memory, so the program may be very slow or fail to start. "
                             "Shorten the conversation or close other apps.")
    elif total > available * 0.85:
        result["verdict"] = "tight"
        result["message"] = (f"About {total:.1f} GiB needed out of {available:.1f} GiB free. "
                             "That is little room to spare: close other apps.")
    else:
        result["verdict"] = "ok"
        result["message"] = f"About {total:.1f} GiB needed, {available:.1f} GiB free."
    if swap_warn_gib and vm["swap_used_gib"] > swap_warn_gib:
        result["message"] += f" The disk is already being used as memory ({vm['swap_used_gib']:.1f} GiB)."
    return result
