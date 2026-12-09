"""Mac hardware profiles used by the model-fit calculator."""
import subprocess

from .recommend import memory_gib

GIB = 2**30

COMMON_CONFIGURATIONS = [
    {"key": "base-16", "label": "Base — 16 GB", "ram_gib": 16},
    {"key": "base-pro-24", "label": "Base / Pro — 24 GB", "ram_gib": 24},
    {"key": "pro-max-32", "label": "Pro / Max — 32 GB", "ram_gib": 32},
    {"key": "max-48", "label": "Max — 48 GB", "ram_gib": 48},
    {"key": "max-64", "label": "Max — 64 GB", "ram_gib": 64},
    {"key": "ultra-96", "label": "Ultra — 96 GB", "ram_gib": 96},
    {"key": "ultra-128", "label": "Ultra — 128 GB", "ram_gib": 128},
]


def chip_name() -> str | None:
    try:
        out = subprocess.run(
            ["sysctl", "-n", "machdep.cpu.brand_string"],
            capture_output=True,
            text=True,
            timeout=5,
        ).stdout.strip()
        return out or None
    except (OSError, subprocess.SubprocessError):
        return None


def current_profile() -> dict:
    ram = memory_gib()
    chip = chip_name()
    return {
        "key": "current",
        "label": chip or "This Mac",
        "ram_gib": round(ram, 1) if ram is not None else None,
        "current": True,
    }
