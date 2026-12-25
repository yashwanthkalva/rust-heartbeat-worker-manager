"""FastAPI app that does its work in one language: python, java or rust.

It borrows a worker pod and keeps it with a heartbeat, even while a slow job blocks Python.
It also finds the nearest driver for each order.
"""
import os
import threading
import time
import urllib.request
from contextlib import asynccontextmanager

from fastapi import FastAPI

import heartbeats
from dispatch import dispatch
from slow_job import slow_job

LANGUAGE = os.environ["LANGUAGE"]
MANAGER_URL = os.environ["MANAGER_URL"]
TTL = float(os.environ["TTL"])
MAX_STUCK = 30  # seconds before the Rust heartbeat gives up on a stuck Python
state = {"worker": None, "job": "not started", "seconds": None, "heartbeat_mb": None}


def memory_mb(pid="self"):
    with open(f"/proc/{pid}/status") as status:
        return next(int(line.split()[1]) for line in status if line.startswith("VmRSS")) / 1024


def borrow_worker():
    """Ask the Worker Manager for a worker. Keep trying, because it may still be starting."""
    while True:
        try:
            url = f"{MANAGER_URL}/start?app={LANGUAGE}"
            return urllib.request.urlopen(url, data=b"", timeout=10).read().decode()
        except OSError as error:
            print(f"no worker yet: {error}", flush=True)
            time.sleep(1)


@asynccontextmanager
async def lifespan(app):
    state["worker"] = borrow_worker()
    before = memory_mb()
    heartbeat = heartbeats.start(LANGUAGE, MANAGER_URL, state["worker"], TTL, MAX_STUCK)
    time.sleep(3)  # let it renew a few times before measuring its memory
    helper = getattr(heartbeat, "process", None)
    state["heartbeat_mb"] = memory_mb(helper.pid) if helper else memory_mb() - before
    yield
    heartbeat.stop()


app = FastAPI(lifespan=lifespan)


@app.get("/")
def get_state():
    return state


@app.get("/dispatch")
def get_dispatch(orders: int, drivers: int):
    total, seconds = dispatch(LANGUAGE, orders, drivers)
    return {"total_distance": total, "seconds": seconds}


@app.post("/job")
def start_job(length: int):
    state["job"] = "running"
    threading.Thread(target=run_job, args=(length,), daemon=True).start()
    return state


def run_job(length):
    time.sleep(0.5)  # let the HTTP response go out first
    started = time.monotonic()
    slow_job(length)
    state.update(job="finished", seconds=time.monotonic() - started)
