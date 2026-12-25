"""Web page for the demo: python dashboard.py, then open http://127.0.0.1:8080

It runs on your computer, uses the functions in demo.py, and serves the React page in ui/.
"""
import json
import subprocess
import threading
import time
import traceback

import uvicorn
from fastapi import FastAPI, HTTPException
from fastapi.staticfiles import StaticFiles

import demo

WORKERS = f"/api/v1/namespaces/{demo.KUBECTL[-1]}/services/worker-manager:9000/proxy/workers"
app = FastAPI()
one_at_a_time = threading.Lock()
fresh = None  # the pods and their state, if no test has used them yet
state = {"running": None, "step": "", "stuck_since": None, "error": None,
         "keep": None, "free": None, "speed": [], "speed_more": [], "memory": []}


def fresh_apps():
    """Every survival test needs apps that aren't stuck and still have their worker."""
    global fresh
    state["step"] = "Giving every app a new worker..."
    pods, before = fresh or demo.start_fresh()
    fresh = None
    return pods, {name: app["worker"] for name, app in before.items()}


def get_stuck(pods, length):
    state.update(step="", stuck_since=time.time())
    for pod in pods:
        demo.start_job(pod, length)


def keep():
    """Goal 1: Python gets stuck in all three apps. Who keeps the worker?"""
    pods, workers = fresh_apps()
    get_stuck(pods.values(), demo.JOB_LENGTH)
    for pod in pods.values():
        demo.wait_for(f"job in {pod}", lambda: demo.job_seconds(pod), 180)
    state["keep"] = {name: demo.worker_status(worker) for name, worker in workers.items()}


def free():
    """Goal 2: Python gets stuck past the limit, in the app with the Rust heartbeat."""
    pods, workers = fresh_apps()
    get_stuck([pods["rust"]], demo.JOB_LENGTH + 4)
    demo.wait_for("deletion", lambda: demo.worker_status(workers["rust"]) == "LOST", 90)
    state["free"] = round(time.time() - state["stuck_since"])


def speed():
    """Goal 4: find the nearest driver. Round 2 has 100 times more orders, without Python."""
    global fresh
    if not fresh:
        state["step"] = "Restarting the apps..."
        fresh = demo.start_fresh()
    pods, _ = fresh
    rounds = [("speed", demo.ORDERS, ["python", "java", "rust"]),
              ("speed_more", demo.MORE_ORDERS, ["java", "rust"])]
    for key, orders, names in rounds:
        for name in names:
            state["step"] = f"Calculating in {name.title()}..."
            run = demo.nearest_driver(pods[name], orders)
            state[key].append({"name": name.title(), "value": run["seconds"]})


def memory():
    """Goal 5: the heartbeats of 50 apps. scale.py prints one table row at a time."""
    state["step"] = "Running 50 apps with each kind of heartbeat, about a minute..."
    command = ["docker", "run", "--rm", "rust-heartbeat-demo:1", "python", "scale.py"]
    with subprocess.Popen(command, stdout=subprocess.PIPE, text=True) as scale:
        for line in scale.stdout:
            if " MB |" in line:
                name, total = [cell.strip() for cell in line.split("|")[1:3]]
                value = int(total.removesuffix(" MB").replace(",", ""))
                state["memory"].append({"name": name, "value": value})
    if scale.returncode:
        raise RuntimeError("scale.py failed")


GOALS = {"keep": keep, "free": free, "speed": speed, "memory": memory}


@app.post("/api/run/{goal}")
def run(goal: str):
    if goal not in GOALS:
        raise HTTPException(404)
    if not one_at_a_time.acquire(blocking=False):
        raise HTTPException(409, "another test is running")
    if goal == "speed":
        state.update(speed=[], speed_more=[])
    elif goal == "memory":
        state.update(memory=[])
    else:
        state.update(keep=None, free=None)
    state.update(running=goal, error=None, stuck_since=None)
    threading.Thread(target=run_goal, args=(goal,), daemon=True).start()


def run_goal(goal):
    try:
        GOALS[goal]()
    except Exception as error:
        traceback.print_exc()
        state["error"] = str(error)
    finally:
        state.update(running=None, step="", stuck_since=None)
        one_at_a_time.release()


@app.get("/api/state")
def get_state():
    """Everything the page shows, including the seconds left for each app's newest worker."""
    found = demo.kubectl("get", "--raw", WORKERS)
    newest = None  # the page then says "No connection"
    if found.returncode == 0:
        left = sorted(json.loads(found.stdout).items())
        newest = {name.split("-")[1]: seconds for name, seconds in left}
    stuck = time.time() - state["stuck_since"] if state["stuck_since"] else None
    return {**state, "stuck_seconds": stuck, "seconds_left": newest}


app.mount("/", StaticFiles(directory="ui/dist", html=True))

if __name__ == "__main__":
    uvicorn.run(app, host="127.0.0.1", port=8080, log_level="warning")
