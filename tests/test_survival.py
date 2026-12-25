"""The point of the project: which heartbeat keeps the lease while Python is blocked?"""
import subprocess
import time

import pytest

import heartbeats
from slow_job import slow_job

TTL = 1


@pytest.mark.parametrize("name, survives", [("python", False), ("java", True), ("rust", True)])
def test_lease_during_slow_job(name, survives, request):
    if name == "java":
        request.getfixturevalue("java")
    manager = subprocess.Popen(["cargo", "run", "-q", "-p", "rust-worker-manager", "--", str(TTL), "0"],
                               stdout=subprocess.PIPE, text=True)
    try:
        port = manager.stdout.readline().split()[-1]
        heartbeat = heartbeats.start(name, f"http://127.0.0.1:{port}", name, TTL)
        time.sleep(1.5)  # let it start and renew
        length, seconds = 24, 0
        while seconds < 2 * TTL:  # grow the job until it outlasts the lease on this machine
            length += 1
            started = time.monotonic()
            slow_job(length)
            seconds = time.monotonic() - started
        manager.terminate()  # before stop(), so stopping can't look like a lost lease
        expired = "lease expired" in manager.stdout.read()
        heartbeat.stop()
    finally:
        manager.kill()
        manager.wait()
    assert expired is not survives
