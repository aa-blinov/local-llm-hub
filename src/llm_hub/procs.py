"""Stopping a process together with everything it started.

Install and download commands run in their own process group (`start_new_session=True`),
so one signal reaches the command and its children: a package resolver, cmake and its
compiler jobs, the downloader inside the hub. When the group is already gone the signal
goes to the process alone, and a process that has exited is left in peace.
"""
import os
import signal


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
