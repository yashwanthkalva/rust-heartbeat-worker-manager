"""The smallest example of calling the Rust module from Python: python example.py"""
import subprocess
import time

from rust_heartbeat import Heartbeat  # compiled from src/lib.rs
from slow_job import slow_job

LEASE_SECONDS = 3

manager = subprocess.Popen(
    ["cargo", "run", "-q", "-p", "rust-worker-manager", "--", str(LEASE_SECONDS), "9000"])
try:
    # Creating the object starts the Rust thread. Leaving the block stops it.
    with Heartbeat("http://127.0.0.1:9000", "my-worker", LEASE_SECONDS) as heartbeat:
        while not heartbeat.healthy:  # wait for the first renewal
            time.sleep(0.01)
        before = heartbeat.renewals
        started = time.monotonic()
        slow_job(27)  # Python can do nothing else until this returns
        blocked = time.monotonic() - started
        print(f"Python was blocked for {blocked:.1f} s (the lease is {LEASE_SECONDS} s)")
        print(f"Rust renewed {heartbeat.renewals - before} times meanwhile")
        print(f"Lease still valid: {heartbeat.healthy}")
finally:
    manager.terminate()
