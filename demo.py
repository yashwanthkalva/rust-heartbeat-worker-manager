"""Compare Python, Java and Rust on minikube: speed first, then whose worker survives."""
import json
import subprocess
import sys
import time

KUBECTL = ["kubectl", "--context", "minikube", "-n", "heartbeat-demo"]
EXPECTED = {"python": "LOST", "java": "kept", "rust": "kept"}
ORDERS, DRIVERS = 2_000, 5_000
MORE_ORDERS = 200_000  # round 2, without Python: it would need more than half a minute
JOB_LENGTH = 29  # about 13 s; add 1 to roughly double how long the job blocks Python


def kubectl(*args):
    return subprocess.run([*KUBECTL, *args], capture_output=True, text=True)


def running_pod(app):
    pods = json.loads(kubectl("get", "pods", "-l", f"app={app}", "-o", "json").stdout)["items"]
    return next(p["metadata"]["name"] for p in pods if "deletionTimestamp" not in p["metadata"])


def call(pod, path, data=None, timeout=2):
    """Call the app from inside its pod. Returns None while the app is blocked."""
    code = ("import urllib.request as u; "
            f"print(u.urlopen('http://127.0.0.1:8000{path}', {data!r}, {timeout}).read().decode())")
    result = kubectl("exec", pod, "--", "python", "-c", code)
    return json.loads(result.stdout) if result.returncode == 0 else None


def start_job(pod, length):
    if call(pod, f"/job?length={length}", b"") is None:
        raise RuntimeError(f"could not start the job in {pod}")


def worker_status(worker):
    found = kubectl("get", "pod", worker, "--ignore-not-found", "-o", "json")
    if found.returncode != 0:
        raise RuntimeError(found.stderr)
    if not found.stdout or "deletionTimestamp" in json.loads(found.stdout)["metadata"]:
        return "LOST"
    return "kept"


def wait_for(what, check, seconds):
    """Repeat check() until it returns something."""
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        if result := check():
            return result
        time.sleep(0.5)
    raise RuntimeError(f"{what}: nothing after {seconds} s")


def job_seconds(pod):
    state = call(pod, "/")
    return state["seconds"] if state and state["job"] == "finished" else None


def start_fresh():
    """Restart the apps, so that each one borrows a new worker. Return the pods and their state."""
    kubectl("rollout", "restart", *(f"deployment/{app}" for app in EXPECTED))
    for app in EXPECTED:
        subprocess.check_call([*KUBECTL, "rollout", "status", f"deployment/{app}",
                               "--timeout=120s"], stdout=subprocess.DEVNULL)
    pods = {app: running_pod(app) for app in EXPECTED}
    before = {app: call(pod, "/") for app, pod in pods.items()}
    for state in before.values():
        subprocess.check_call([*KUBECTL, "wait", "--for=condition=Ready", "--timeout=60s",
                               f"pod/{state['worker']}"], stdout=subprocess.DEVNULL)
    return pods, before


def nearest_driver(pod, orders=ORDERS):
    """Run the calculation three times and return the best run."""
    runs = [call(pod, f"/dispatch?orders={orders}&drivers={DRIVERS}", timeout=60) for _ in range(3)]
    return min(runs, key=lambda run: run["seconds"])


def compare_speed(pods, orders):
    print(f"Nearest driver for {orders:,} orders, {DRIVERS:,} drivers (best of 3)\n")
    print("| Language | Time | Total distance |\n|---|---|---|")
    totals = set()
    for app, pod in pods.items():
        run = nearest_driver(pod, orders)
        totals.add(run["total_distance"])
        print(f"| {app} | {run['seconds']:.3f} s | {run['total_distance']:,} blocks |")
    if len(totals) != 1:
        sys.exit("the languages disagree")
    print()


def compare_survival(pods, before):
    for pod in pods.values():
        start_job(pod, JOB_LENGTH)

    print("Does the app keep its worker during a job that blocks Python?\n")
    print("| Heartbeat | Worker | Python was blocked for | Extra memory |\n|---|---|---|---|")
    results = {}
    for app, pod in pods.items():
        seconds = wait_for(f"job in {pod}", lambda: job_seconds(pod), 180)
        results[app] = worker_status(before[app]["worker"])
        print(f"| {app} | {results[app]} | {seconds:.0f} s | {before[app]['heartbeat_mb']:.1f} MB |")
    return results == EXPECTED


def check_stuck_too_long(pod, worker):
    """The Rust heartbeat must let the worker go once Python is stuck past the 30 s limit."""
    started = time.monotonic()
    start_job(pod, JOB_LENGTH + 4)
    wait_for(f"deletion of {worker}", lambda: worker_status(worker) == "LOST", 90)
    seconds = time.monotonic() - started
    print(f"\nRust heartbeat, Python stuck for longer than the 30 s limit: worker removed after {seconds:.0f} s")
    return seconds > 30


def main():
    pods, before = start_fresh()
    compare_speed(pods, ORDERS)
    compare_speed({app: pods[app] for app in ("java", "rust")}, MORE_ORDERS)
    if not compare_survival(pods, before):
        sys.exit("\nnot the expected result")
    if not check_stuck_too_long(pods["rust"], before["rust"]["worker"]):
        sys.exit("\nthe worker was removed too early")


if __name__ == "__main__":
    main()
