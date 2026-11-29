"""Housekeeping a Mac needs from time to time: handing back memory, and finding Homebrew.

Two different things are called "memory" and only one of them can be freed on purpose:

- inactive memory is RAM the system keeps as a cache of files and closed programs. macOS marks it
  as free the moment something needs it, but while it sits there a person sees "0.5 GiB free" and
  worries. `purge` hands it all back at once;
- swap is memory the system wrote to disk because RAM was short. No supported command empties it:
  it shrinks by itself only when the processes that own it exit, and after a restart it is empty.
  The panel therefore does not pretend to clear swap; it says so.

`purge` needs root, so the panel asks macOS for its own password dialog instead of holding a
password of its own. The dialog is the system's, and the command is visible in it.

Homebrew is where the engines that do not ship on PyPI come from. A Mac may have it and the panel
may still not see it - an application opened from Finder gets a bare PATH - so its two folders are
looked in first. When it is really missing, the panel opens Terminal on Homebrew's own installer:
the command is the one brew.sh prints, the password prompt is Homebrew's, and nothing is hidden.
"""
import os
import shutil
import subprocess
from pathlib import Path

PURGE = "/usr/sbin/purge"
BREW_FOLDERS = ("/opt/homebrew/bin/brew", "/usr/local/bin/brew")  # Apple Silicon, then Intel
BREW_INSTALLER = "https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh"


def can_purge() -> bool:
    """Whether this Mac has the tool and the dialog to run it with."""
    return sys_purge() is not None and shutil.which("osascript") is not None


def sys_purge() -> str | None:
    if os.path.exists(PURGE):
        return PURGE
    return shutil.which("purge")


def free_memory() -> dict:
    """Run purge through the system's administrator prompt and report what happened."""
    purge = sys_purge()
    if not purge:
        return {"ok": False, "error": "This Mac has no purge command, so memory cannot be freed from here."}
    if shutil.which("osascript") is None:
        return {"ok": False, "error": "The system dialog is not available, so memory cannot be freed from here."}
    script = f'do shell script "{purge}" with administrator privileges'
    try:
        done = subprocess.run(["osascript", "-e", script], capture_output=True, text=True, timeout=180)
    except subprocess.TimeoutExpired:
        return {"ok": False, "error": "The password dialog was not answered, so nothing was freed."}
    if done.returncode != 0:
        message = (done.stderr or "").strip().splitlines()
        text = message[-1] if message else "the command did not run"
        if "User canceled" in text or "-128" in text:
            return {"ok": False, "error": "Cancelled: nothing was freed."}
        return {"ok": False, "error": f"Memory was not freed: {text[:200]}"}
    return {"ok": True}


def homebrew() -> str | None:
    """Where Homebrew's command is, or None when this Mac has no Homebrew.

    The panel is usually started from the application window, and a process opened from Finder
    does not inherit a terminal's PATH: the two folders Homebrew installs into are therefore
    checked before PATH, so an installed Homebrew is never reported as missing.
    """
    for path in BREW_FOLDERS:
        if os.access(path, os.X_OK):
            return path
    return shutil.which("brew")


def installer_script(folder: Path) -> Path:
    """Write Homebrew's installer as a file Terminal can run with one double click."""
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / "install-homebrew.command"
    path.write_text(
        "#!/bin/bash\n"
        "# Opened by Local LLM Hub. This is Homebrew's own installer, the command brew.sh prints.\n"
        f'/bin/bash -c "$(curl -fsSL {BREW_INSTALLER})"\n'
        "\n"
        "echo\n"
        'echo "Homebrew is installed. Return to Local LLM Hub and press Install again."\n',
        encoding="utf-8")
    path.chmod(0o755)
    return path


def open_homebrew_installer(folder: Path) -> dict:
    """Open Terminal on Homebrew's installer. The password is asked for there, by Homebrew."""
    if homebrew():
        return {"ok": False, "error": "Homebrew is already installed. Press Install on the engine itself."}
    try:
        script = installer_script(folder)
    except OSError as exc:
        return {"ok": False, "error": f"Homebrew's installer could not be written: {exc.strerror}. "
                                      "Check that the panel's folder is writable."}
    try:
        done = subprocess.run(["open", "-a", "Terminal", str(script)],
                              capture_output=True, text=True, timeout=60)
    except (OSError, subprocess.TimeoutExpired) as exc:
        return {"ok": False, "error": f"Terminal did not open: {exc}. Install Homebrew from brew.sh instead."}
    if done.returncode != 0:
        text = ((done.stderr or "") + (done.stdout or "")).strip().splitlines()
        reason = text[-1] if text else "Terminal did not open"
        return {"ok": False, "error": f"Terminal did not open: {reason[:200]}. "
                                      "Install Homebrew from brew.sh instead."}
    return {"ok": True}
