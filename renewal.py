"""Watch a lease being renewed, then running out: python renewal.py"""
import subprocess
import time

from rust_heartbeat import Heartbeat

LEASE_SECONDS = 3


def watch(heartbeat, seconds):
    """Print how much of the lease is left, twice a second."""
    renewals, renewed_at = heartbeat.renewals, time.monotonic()
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        note = ""
        if heartbeat.renewals > renewals:
            renewals, renewed_at = heartbeat.renewals, time.monotonic()
            note = f"  renewed (number {renewals})"
        left = max(0, LEASE_SECONDS - (time.monotonic() - renewed_at))
        print(f"{'#' * round(left * 5):15} {left:.1f} s left{note}", flush=True)
        time.sleep(0.5)


manager = subprocess.Popen(
    ["cargo", "run", "-q", "-p", "rust-worker-manager", "--", str(LEASE_SECONDS), "9000"])
try:
    heartbeat = Heartbeat("http://127.0.0.1:9000", "my-worker", LEASE_SECONDS)
    while heartbeat.renewals == 0:  # wait for the first one
        time.sleep(0.01)
    print("Heartbeat running: the lease keeps being renewed")
    watch(heartbeat, 4)
    print("Heartbeat stopped: nobody renews the lease")
    heartbeat.stop()
    watch(heartbeat, 3.5)
finally:
    manager.terminate()
