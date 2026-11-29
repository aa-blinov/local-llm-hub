"""Cancelling a component job marks it cancelled and stops its work."""
import subprocess
import threading
import time

from llm_hub.components import Jobs, _CURRENT


def test_cancel_running_job_stops_it(tmp_path, monkeypatch):
    monkeypatch.setattr("llm_hub.components.JOBS_DIR", tmp_path)
    jobs = Jobs()
    started = {}

    def slow(log):
        started["yes"] = True
        for _ in range(100):
            time.sleep(0.02)  # stands in for a long install step
        log("finished unexpectedly")

    job_id = jobs.submit("comp", "install", slow)["job"]
    for _ in range(100):
        if started.get("yes"):
            break
        time.sleep(0.01)
    assert jobs.cancel(job_id)["ok"]
    for _ in range(200):
        if jobs.get(job_id)["state"] != "running":
            break
        time.sleep(0.02)
    job = jobs.get(job_id)
    assert job["state"] == "cancelled"
    assert "finished unexpectedly" not in Jobs.tail(job)


def test_cancel_without_running_job_says_so(tmp_path, monkeypatch):
    monkeypatch.setattr("llm_hub.components.JOBS_DIR", tmp_path)
    assert Jobs().cancel("nope")["ok"] is False


def test_cancel_stops_the_install_command(tmp_path, monkeypatch):
    """The command a job started must die with the cancel.

    A missing import here raised an error instead of signalling the process, so a
    cancelled install kept building in the background.
    """
    monkeypatch.setattr("llm_hub.components.JOBS_DIR", tmp_path)
    jobs = Jobs()
    started = threading.Event()
    holder = {}

    def slow(log):
        proc = subprocess.Popen(["sleep", "30"], start_new_session=True)
        _CURRENT.job["proc"] = proc  # what a real install step does through _run()
        holder["proc"] = proc
        started.set()
        proc.wait()

    job_id = jobs.submit("engine:test", "install", slow)["job"]
    proc = holder.get("proc")
    try:
        assert started.wait(10), "the job never started its command"
        assert jobs.cancel(job_id)["ok"]
        proc = holder["proc"]
        for _ in range(200):
            if proc.poll() is not None:
                break
            time.sleep(0.02)
        assert proc.poll() is not None, "the command kept running after a cancel"
    finally:
        alive = holder.get("proc")
        if alive is not None and alive.poll() is None:
            alive.kill()
