"""Stopping a process together with everything it started.

Install and download commands run in their own process group (`start_new_session=True`),
so one signal reaches the command and its children: a package resolver, cmake and its
compiler jobs, the downloader inside the hub. When the group is already gone the signal
goes to the process alone, and a process that has exited is left in peace.
"""
import os
import signal
import subprocess
import time


def kill_group(proc) -> None:
    """Ask a process group to stop: SIGTERM to the group, or to the process alone if the group is gone."""
    if proc is None or proc.poll() is not None:
        return
    try:
        os.killpg(proc.pid, signal.SIGTERM)
    except OSError:
        try:
            proc.terminate()
        except OSError:
            pass


def process_marker(pid: int) -> str:
    """A process identity that is safe to compare after a panel restart."""
    if pid <= 1:
        return ""
    try:
        out = subprocess.run(["ps", "-o", "lstart=,command=", "-p", str(pid)],
                             capture_output=True, text=True, timeout=2).stdout
    except (OSError, subprocess.SubprocessError):
        return ""
    return " ".join(out.split())


def kill_recorded_group(pid: int | None, marker: str) -> bool:
    """Stop a persisted process group only if it is still the process we recorded."""
    if not pid or not marker or process_marker(pid) != marker:
        return False
    try:
        os.killpg(pid, signal.SIGTERM)
    except ProcessLookupError:
        return False
    except PermissionError:
        return False
    deadline = time.time() + 5
    while time.time() < deadline:
        if process_marker(pid) != marker:
            return True
        time.sleep(0.1)
    try:
        os.killpg(pid, signal.SIGKILL)
    except (ProcessLookupError, PermissionError):
        pass
    return True
