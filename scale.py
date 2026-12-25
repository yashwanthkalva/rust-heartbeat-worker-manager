"""How much memory do the heartbeats of many apps need? Runs inside the image: python scale.py"""
import subprocess
import sys
import time
from pathlib import Path

APPS = 50
URL = "http://127.0.0.1:9000"
# One small app. It starts the heartbeat under test, then waits.
APP = f"""
import subprocess, sys, time, heartbeats
kind, ticket = sys.argv[1:]
if kind == "separate Python program":
    helper = subprocess.Popen([sys.executable, "-c", '''
import sys
sys.path.insert(0, "heartbeats")
from python_heartbeat import PythonHeartbeat
PythonHeartbeat("{URL}", sys.argv[1], 5)
sys.stdin.read()
''', ticket], stdin=subprocess.PIPE)
elif kind != "none":
    heartbeat = heartbeats.start(kind.split()[0].lower(), "{URL}", ticket, 5)
time.sleep(3600)
"""


def total_memory_mb():
    """Memory of all processes, counting memory they share only once."""
    total = 0
    for process in Path("/proc").glob("[0-9]*/smaps_rollup"):
        try:
            lines = process.read_text().splitlines()
        except (FileNotFoundError, ProcessLookupError):
            continue  # it has just ended
        total += next(int(line.split()[1]) for line in lines if line.startswith("Pss:"))
    return total / 1024


def run_apps(kind):
    apps = [subprocess.Popen([sys.executable, "-c", APP, kind, f"app-{i}"]) for i in range(APPS)]
    time.sleep(10)  # let them all start and renew a few times
    memory = total_memory_mb()
    for app in apps:
        app.kill()
        app.wait()
    time.sleep(2)  # helpers exit by themselves once their app is gone
    return memory


manager = subprocess.Popen(["rust-worker-manager", "60", "9000"], stdout=subprocess.DEVNULL)
without = run_apps("none")
print(f"Extra memory for the heartbeats of {APPS} apps\n")
print("| Heartbeat | Total | Per app |\n|---|---|---|")
for kind in ("Python thread", "separate Python program", "Java program", "Rust module"):
    extra = run_apps(kind) - without
    print(f"| {kind} | {extra:,.0f} MB | {extra / APPS:.1f} MB |", flush=True)
manager.kill()
