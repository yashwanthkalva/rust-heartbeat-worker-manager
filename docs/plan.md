# rust-heartbeat-worker-manager Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Create a new repo, `rust-heartbeat-worker-manager`, a sample with five goals: (1) keep the worker while Python is busy; (2) free the worker when Python is stuck too long; (3) build a Rust module, test it, and use it from Python; (4) find the nearest driver, to show Rust's speed compared with Python and Java; (5) run the heartbeats of 50 apps, to show when Rust pays off.

**Architecture:** Three FastAPI apps on minikube run the same code and differ only in the language (`LANGUAGE`) that does the nearest-driver calculation and the heartbeat. Each app borrows a worker pod from a small Worker Manager, a Rust server that deletes any worker whose lease expires. The Rust heartbeat is a Python extension that renews from a native thread, so it never waits for Python's global lock (GIL).

**Tech Stack:** Rust (edition 2024), PyO3 0.30, Tokio 1, reqwest 0.13, maturin 1.17, axum 0.8, kube 5, Python 3.11+, FastAPI, Java 21, minikube, React 19 with Vite 8 (web page).

**Spec:** Agreed in conversation; the requirements are the constraints below.

## Architecture at a glance

```text
┌───────────────┐
│ WEB PAGE (or  │
│ demo.py)      │
└───────┬───────┘
        │ "do a slow job"
        ▼
┌───────────────┐                          ┌───────────┐                    ┌────────────┐
│ APP           │ 1. "start a worker"      │           │ 2. "create a pod"  │            │
│               │ ───────────────────────► │           │ ─────────────────► │            │
│               │ 3. "it's worker-123"     │  MANAGER  │                    │ KUBERNETES │
│               │ ◄─────────────────────── │  (Rust)   │ 5. "delete it"     │            │
│ ┌───────────┐ │ 4. "I still need it"     │           │ ─────────────────► │            │
│ │ HEARTBEAT │ │ ───────────────────────► │           │  only if silent    │            │
│ └───────────┘ │    every 3 seconds       │           │  for 10 seconds    │            │
└───────────────┘                          └───────────┘                    └─────┬──────┘
                                                                                  │ runs or
                                                                                  │ removes
                                                                                  ▼
                                                                            ┌────────────┐
                                                                            │   WORKER   │
                                                                            └────────────┘
```

When the app gets stuck, step 4 stops for a Python heartbeat, so the worker is lost. It continues
for Rust and Java, so the worker is kept. The Java heartbeat runs just outside the app, in the same pod.

The demo runs the same Python app three times (with a Python, a Java and a Rust heartbeat), one manager and three workers: seven pods on minikube.

## The demo page

`demo.py` prints the results in a terminal. A small React page shows the same tests live, for an audience, and `DEMO.md` is a script for the presenter. It starts with the Rust project (folders, stack and language features), then runs the demo:

```text
┌──────────────────────────────────────────────────────────────────────┐
│ SMALL RUST, BIG IMPACT                                               │
│ Keeps going. Runs fast. Stays light.                                 │
├──────────────────────────────────────────────────────────────────────┤
│ Python gets stuck. Who keeps the worker?             (goals 1 and 2) │
│    Python heartbeat        │                      ✗ Worker deleted   │
│    Java heartbeat          │█████████████████     ✓ 9 s left         │
│    Rust heartbeat          │██████████████████    ✓ 9 s left         │
│ [ Make Python busy ]  [ Freeze Python for too long ]                 │
├───────────────────────────────────┬──────────────────────────────────┤
│ Speed                    (goal 4) │ Memory: 50 apps         (goal 5) │
│ Python │██████████████  0.365 s   │ Python thread   │▌        82 MB  │
│ Java   │▍               0.008 s   │ Separate Python │██▌     511 MB  │
│ Rust   │▏               0.003 s   │ Java program    │█████ 1,883 MB  │
│ 100 times more orders:            │ Rust module     │▏        33 MB  │
│ Java   │██████████████  0.37 s    │                                  │
│ Rust   │█████████▋      0.26 s    │                                  │
│ [ Run the calculation ]           │ [ Measure 50 apps ]              │
└───────────────────────────────────┴──────────────────────────────────┘

Browser (React) ──► dashboard.py (your Mac) ──┬──► minikube: goals 1, 2 and 4
                                              └──► Docker:   goal 5
```

The page and `dashboard.py` run on your Mac, so there are still seven pods. Goal 3 has no button: it is
about building the module, and `example.py` shows it.

## How Rust helps a busy Python app

```text
                 Python app has heavy work to do
                              │
              ┌───────────────┴───────────────┐
              ▼                               ▼
   Can the heavy part be             If not, and Python
   written in Rust?                  gets stuck anyway:
              │                               │
              ▼                               ▼
   SPEED (goal 4)                    HEARTBEAT (goals 1 and 2)
   Done about 140 times faster,      Rust keeps the worker
   and Python isn't blocked          while Python is stuck
```

| Rust feature | Where this plan shows it | Better than Python? | Better than Java? |
|---|---|---|---|
| Runs without Python's lock | Heartbeat keeps going while Python is stuck | **Yes** | Tie: Java keeps going too |
| Plugs into Python | `import rust_heartbeat` | Not applicable | **Yes:** no second program or JVM |
| Low memory | Heartbeats for 50 apps: 33 MB | **Yes:** 82 MB, or 511 MB as separate programs | **Yes:** 1,883 MB |
| Speed | Nearest driver: 0.003 s | **Yes:** about 140 times | **Here, yes:** about 1.4 times in a longer run, but it varies |
| Ships as one small program | Worker Manager, about 15 MB | **Yes:** no Python to install | **Usually:** Java normally needs a JVM |
| Handles many things at once | The manager serves requests while running the timers | Yes, but not measured | Tie: Java does this well |
| Catches mistakes early | The compiler checks for missed errors and unsafe sharing between threads | **Yes** | Partly: Java checks a lot, but not unsafe sharing |
| Tools included | `cargo test`, `cargo fmt`, `cargo clippy` | Convenience only | Convenience only |

Only staying alive, memory and speed are measured. This plan doesn't test heavy traffic or running for days.

## Goals at a glance

| Goal | What it shows | Where |
|---|---|---|
| 1. Keep the worker while Python is busy | Rust keeps working when Python can't | `demo.py` |
| 2. Free the worker when Python is stuck too long | Rust notices what Python can't | `demo.py` |
| 3. Build a Rust module, test it, and use it from Python | Rust fits into Python easily | `src/`, `example.py` |
| 4. Find the nearest driver | Rust's speed, compared with Python and Java | `demo.py` |
| 5. Run the heartbeats of 50 apps | Rust pays off with many apps, or when memory is tight | `scale.py` |

Rust is used in two ways here: **inside a Python app** (`src/`, the heartbeat and the nearest-driver
calculation) and as **its own server** (`rust-worker-manager/`).

**The story:** a Python app borrows a worker pod from a Worker Manager. The app must keep saying
"I still need it", or the manager deletes the worker. That way, a crashed app can't leave workers
behind. These messages are the **heartbeat**, and the time limit is called a **lease**.

But what if the app is alive and just busy? If one long call blocks Python, a heartbeat written in
Python goes silent, and a healthy worker is deleted. A heartbeat written in Rust keeps going.

New to leases? Run `renewal.py` first. It shows a lease being renewed, then running out.

### Architecture in detail

```text
 YOUR MAC
┌───────────────────────────────────────────────────────────────┐
│ Web page (React + dashboard.py) or terminal (demo.py):        │
│ starts the jobs and shows which workers survive               │
└───────┬─────────────────────┬─────────────────────┬───────────┘
        │                     │                     │
========│=====================│=====================│== MINIKUBE ==
        ▼                     ▼                     ▼
┌───────────────┐     ┌───────────────┐     ┌───────────────┐
│ Python app 1  │     │ Python app 2  │     │ Python app 3  │
│               │     │               │     │               │
│ FastAPI       │     │ FastAPI       │     │ FastAPI       │
│ ├ slow job    │     │ └ slow job    │     │ ├ slow job    │
│ └ Python      │     │ Java program  │     │ └ Rust        │
│   heartbeat   │     │ └ heartbeat   │     │   heartbeat   │
└───────┬───────┘     └───────┬───────┘     └───────┬───────┘
        │ (1) "start a worker for me"               │
        │ (2) "I still need it", every 3 seconds    │
        ▼                     ▼                     ▼
┌───────────────────────────────────────────────────────────────┐
│ Worker Manager, a Rust server: gives each worker a 10 s timer │
└───────┬─────────────────────┬─────────────────────┬───────────┘
        │ (3) starts each worker                    │
        │ (4) deletes it after 10 silent seconds    │
        ▼                     ▼                     ▼
┌───────────────┐     ┌───────────────┐     ┌───────────────┐
│ Worker for    │     │ Worker for    │     │ Worker for    │
│ app 1         │     │ app 2         │     │ app 3         │
└───────────────┘     └───────────────┘     └───────────────┘
```

All three are the same Python app. Only two things differ: the language of the heartbeat, and the
language of the nearest-driver calculation. It is always Python that gets stuck, never Java or Rust. All seven pods use the same image.

Everything is in **one repo**:

```text
rust-heartbeat-worker-manager/
├── src/                    RUST           module used inside Python: heartbeat, nearest driver
├── rust-worker-manager/    RUST           server that starts and deletes workers
├── app.py, slow_job.py     PYTHON         the FastAPI app
├── worker.py               PYTHON         stands in for a worker doing useful work
├── heartbeats/, dispatch/  PYTHON, JAVA   the versions we compare Rust with
├── example.py, renewal.py  PYTHON         small examples, no Kubernetes needed
├── demo.py, scale.py       PYTHON         the measurements
├── dashboard.py, ui/       PYTHON, REACT  the same demo as a web page
├── tests/                  PYTHON         tests; the Rust tests are inside the Rust files
└── Dockerfile, k8s.yaml                   one image, run on minikube
```

### Goal 1: keep the worker while Python is busy

```text
        App borrows a worker and sends heartbeats
                          │
                          ▼
        Slow job starts: Python is blocked for about 13 seconds
                          │
                          ▼
              Can the heartbeat still run?
              │                          │
     NO: Python thread          YES: Rust thread,
              │                 or a separate Java program
              ▼                          ▼
     Silent for 10 seconds      "I still need it" continues
              │                          │
              ▼                          ▼
     HEALTHY WORKER DELETED     WORKER KEPT
```

### Goal 2: free the worker when Python is stuck too long

```text
Python is stuck ──┬── up to 30 s ──► Rust keeps saying     ──► worker KEPT
                  │                  "I still need it"         (just busy)
                  │
                  └── past 30 s ───► Rust goes silent, and  ──► worker DELETED
                                     the 10 s timer runs out    (after about 40 s)
```

### Goal 3: build a Rust module, test it, and use it from Python

```text
┌─────────────┐   cargo test    ┌─────────────┐
│ Rust code   │ ──────────────► │ Rust tests  │
│ src/        │                 └─────────────┘
│             │ maturin develop ┌─────────────┐  import  ┌─────────────┐
│             │ ──────────────► │ Module      │ ───────► │ Python      │
└─────────────┘                 └─────────────┘          │ example.py  │
                                                         └─────────────┘
```

Java can be called from Python too, but it normally needs its own runtime, the JVM. You either run
a second program, as this sample does, or load a JVM into Python with a bridge such as JPype. Rust
needs no runtime: it compiles to a small library that Python imports directly.

### Goal 4: find the nearest driver

Each app finds the nearest driver for 2,000 orders in its own language:

```text
                  ┌──────────────────────────┐
              ┌─► │ FastAPI ──► Python       │  0.365 s
              │   ├──────────────────────────┤
Web page  ────┼─► │ FastAPI ──► Java         │  0.008 s
or demo.py    │   ├──────────────────────────┤
              └─► │ FastAPI ──► Rust         │  0.003 s
                  └──────────────────────────┘
```

Java and Rust are both tiny next to Python, so round 2 gives those two 100 times more orders:

```text
Java  │████████████████████  0.37 s
Rust  │█████████████▊        0.26 s
```

### Goal 5: when does Rust pay off?

One app can afford almost any heartbeat. But every app needs its own, so the cost multiplies.
This is the extra memory for the heartbeats of 50 apps:

```text
Survives a busy Python?
  no   Python thread               82 MB  ██
  yes  separate Python program    511 MB  ██████████
  yes  Java program             1,883 MB  ██████████████████████████████████████
  yes  Rust module                 33 MB  ▌
```

## Global Constraints

- Work in the existing folder `~/Codebase/rust-heartbeat-worker-manager`, on its `develop` branch.
- One repo, one Cargo workspace: the Python module in `src/` and the server in `rust-worker-manager/`.
- Always use the latest stable Rust and tools: run `rustup update stable` and `cargo update` before building.
- Keep the web page simple and professional, ready for a meetup: one page, three sections, four buttons, readable on a 1920 x 1080 projector without scrolling. It only accepts connections from this computer, because its buttons control minikube and Docker.
- Keep tests few and short. `cargo test` covers Rust's own logic; `pytest` covers how Python uses it.
- All heartbeats follow the same policy: renew every `ttl/3`, retry every `ttl/10` after a failure, time out requests after `ttl/3`, stop on HTTP 410.
- The slow job is a real computation that keeps the GIL, never a sleep.
- Every `kubectl` command names the `minikube` context, so it can't touch another cluster.
- The nearest-driver calculation uses the same steps and whole numbers in every language, so the answers must match exactly.
- Don't claim Python can't solve this itself. A free-threaded build or a separate program also works.
- Don't claim Java can't be used from Python. It can, but it needs a JVM.
- Don't claim Rust is always faster than Java. It was about 1.4 times faster in this calculation, and Java may be just as fast in another one.
- Don't claim one app needs Rust to save memory. The saving matters when there are many apps, or little memory.
- Don't claim Rust is more reliable than Java. Both keep the worker; Rust does it with less memory and no second process.

## Success criteria

All three languages give the same total distance, and Rust is clearly faster than Python.

| Heartbeat | Worker while the app is idle | Worker during the slow job |
|---|---|---|
| Python thread | kept | **deleted** |
| Java helper process | kept | kept, at much higher memory |
| Rust, inside the app | kept | **kept** |

With 50 apps, the Rust heartbeats use far less memory than Java programs or separate Python programs.

With the Rust heartbeat, the worker is also deleted if Python is stuck for longer than the 30 s limit.

---

### Task 1: Create the project

- [ ] **Step 1: Open the existing folder.** It's already a Git repo on the `develop` branch.

```bash
cd ~/Codebase/rust-heartbeat-worker-manager &&
git switch develop &&
mkdir -p src tests heartbeats dispatch rust-worker-manager/src docs
```

- [ ] **Step 2: Copy this plan into `docs/plan.md`**

- [ ] **Step 3: Install the tools**

```bash
curl --proto '=https' --tlsv1.2 -sSf https://sh.rustup.rs | sh
source "$HOME/.cargo/env"
rustup update stable       # always the latest Rust
rustup component add rustfmt clippy
brew install openjdk@21    # also: brew install minikube, if it's missing
export PATH="$(brew --prefix openjdk@21)/bin:$PATH"
python3 -m venv .venv && source .venv/bin/activate
pip install maturin pytest
```

---

### Task 2: Rust module

**Files:** Create `.gitignore`, `Cargo.toml`, `pyproject.toml`, `src/lib.rs`, `src/dispatch.rs`, `slow_job.py`. Test: `tests/test_heartbeat.py`, plus Rust tests inside both `src` files

**Interfaces:**
- Produces: `rust_heartbeat.Heartbeat(url: str, ticket: str, ttl: float, max_stuck: float | None = None)` with `.renewals: int`, `.healthy: bool`, `.last_error: str | None`, `.stop()`, and `with` support
- Produces: `slow_job(length: int)`, which blocks Python
- Produces: `rust_heartbeat.nearest_drivers(orders: int, drivers: int) -> int`, the total distance. Task 4 tests it against Python and Java.

A failed renewal must never stop the heartbeat silently: it retries, and reports the problem through `last_error`.

- [ ] **Step 1: Write the project files**

`.gitignore`

````text
/target
/.venv
/build
__pycache__/
*.so
node_modules/
/ui/dist
````

`Cargo.toml`

````toml
[package]
name = "rust-heartbeat"
version = "0.1.0"
edition = "2024"

[lib]
name = "rust_heartbeat"
crate-type = ["cdylib"]

[dependencies]
pyo3 = "0.30"
reqwest = { version = "0.13", default-features = false, features = ["rustls", "query"] }
tokio = { version = "1", features = ["rt", "sync", "time", "macros"] }

[workspace]
members = ["rust-worker-manager"]
````

`pyproject.toml`

````toml
[build-system]
requires = ["maturin>=1.17,<2"]
build-backend = "maturin"

[project]
name = "rust-heartbeat"
version = "0.1.0"
requires-python = ">=3.11"

[project.optional-dependencies]
dev = ["pytest", "fastapi", "uvicorn"]

[tool.pytest.ini_options]
testpaths = ["tests"]
pythonpath = ["."]
````

- [ ] **Step 2: Write the slow job and the failing tests**

`slow_job.py`

````python
import re


def slow_job(length):
    """Check an email address with a naive regex. Bad input makes it take exponential time.

    It is one call into Python's C regex engine, which keeps the GIL until it returns.
    Each extra character roughly doubles the time.
    """
    return re.match(r"^([a-zA-Z0-9]+\.?)+@example\.com$", "a" * length + "!")
````

`tests/test_heartbeat.py`

````python
"""How the Rust heartbeat behaves when the server misbehaves."""
import threading
import time
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest

from rust_heartbeat import Heartbeat
from slow_job import slow_job


@pytest.fixture
def server():
    """A lease server that answers with the queued statuses, then with 200s."""
    class Handler(BaseHTTPRequestHandler):
        def do_POST(self):
            self.send_response(statuses.pop(0) if statuses else 200)
            self.send_header("Content-Length", "0")
            self.end_headers()

        def log_message(self, *args):
            pass

    statuses = []
    http = HTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=http.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{http.server_port}", statuses
    http.shutdown()


def test_renews_until_stopped(server):
    url, _ = server
    with Heartbeat(url, "pod", 0.6) as heartbeat:
        time.sleep(1.5)
        assert heartbeat.healthy
        assert heartbeat.renewals >= 4
    assert not heartbeat.healthy
    stopped_at = heartbeat.renewals
    time.sleep(0.5)
    assert heartbeat.renewals == stopped_at


def test_recovers_from_server_errors(server):
    url, statuses = server
    statuses += [500, 500]
    with Heartbeat(url, "pod", 1.5) as heartbeat:
        time.sleep(1)
        assert heartbeat.healthy
        assert heartbeat.last_error is None


def test_reports_a_lost_lease(server):
    url, statuses = server
    statuses += [410]
    with Heartbeat(url, "pod", 0.6) as heartbeat:
        time.sleep(0.5)
        assert not heartbeat.healthy
        assert "410" in heartbeat.last_error


def test_unreachable_server_is_visible():
    with Heartbeat("http://127.0.0.1:1", "pod", 1) as heartbeat:
        time.sleep(0.3)
        assert not heartbeat.healthy
        assert heartbeat.last_error


def test_max_stuck_ignores_an_idle_app(server):
    url, _ = server
    with Heartbeat(url, "pod", 0.6, max_stuck=0.5) as heartbeat:
        time.sleep(1.5)
        assert heartbeat.healthy


@pytest.mark.parametrize("max_stuck, gives_up", [(1, True), (60, False)])
def test_gives_up_only_when_stuck_too_long(max_stuck, gives_up):
    # Nothing listens here. We only care whether the heartbeat stops trying.
    with Heartbeat("http://127.0.0.1:1", "pod", 0.6, max_stuck=max_stuck) as heartbeat:
        length, seconds = 24, 0
        while seconds < 2:  # grow the job until it blocks Python for 2 s on this machine
            length += 1
            started = time.monotonic()
            slow_job(length)
            seconds = time.monotonic() - started
        assert ("stuck" in heartbeat.last_error) is gives_up
````

- [ ] **Step 3: Check that they fail**

Run: `pytest tests/test_heartbeat.py`
Expected: `ModuleNotFoundError: No module named 'rust_heartbeat'`

- [ ] **Step 4: Write the module**

`Cargo.toml` also names the Worker Manager, so create a placeholder that Task 3 replaces:

```bash
cargo init --vcs none --name rust-worker-manager rust-worker-manager
```


`src/lib.rs`

````rust
//! Keeps a lease alive from a native thread that never needs Python's GIL.

mod dispatch;

use std::sync::{Arc, Mutex, Weak};
use std::thread::JoinHandle;
use std::time::{Duration, Instant};

use pyo3::exceptions::{PyRuntimeError, PyValueError};
use pyo3::prelude::*;
use reqwest::{Client, StatusCode, Url};
use tokio::sync::oneshot;

/// What the background thread reports back to Python.
struct State {
    renewals: u64,
    last_success: Option<Instant>,
    last_error: Option<String>,
    /// True once the lease is lost, or Python has been stuck for too long.
    gave_up: bool,
    /// When Python last let another thread have a turn.
    last_turn: Instant,
}

impl State {
    fn new() -> Self {
        Self {
            renewals: 0,
            last_success: None,
            last_error: None,
            gave_up: false,
            last_turn: Instant::now(),
        }
    }
}

#[pyclass]
struct Heartbeat {
    ttl: Duration,
    state: Arc<Mutex<State>>,
    stop: Option<oneshot::Sender<()>>,
    thread: Option<JoinHandle<()>>,
}

#[pymethods]
impl Heartbeat {
    /// Start renewing `ticket` at `url`. `ttl` is the lease length in seconds.
    /// If Python is stuck for more than `max_stuck` seconds, stop, so the lease runs out.
    #[new]
    #[pyo3(signature = (url, ticket, ttl, max_stuck=None))]
    fn new(url: &str, ticket: String, ttl: f64, max_stuck: Option<f64>) -> PyResult<Self> {
        let ttl = seconds("ttl", ttl)?;
        let max_stuck = max_stuck.map(|s| seconds("max_stuck", s)).transpose()?;
        let url: Url = format!("{}/refresh", url.trim_end_matches('/'))
            .parse()
            .map_err(|e| PyValueError::new_err(format!("invalid url: {e}")))?;
        let client = Client::builder()
            .timeout(ttl / 3)
            .build()
            .map_err(|e| PyRuntimeError::new_err(e.to_string()))?;
        let runtime = tokio::runtime::Builder::new_current_thread()
            .enable_all()
            .build()?;

        let state = Arc::new(Mutex::new(State::new()));
        if let Some(max_stuck) = max_stuck {
            let watched = Arc::downgrade(&state);
            let interval = (max_stuck / 10).min(Duration::from_secs(1));
            std::thread::Builder::new()
                .name("rust-heartbeat-watch".into())
                .spawn(move || watch_python(watched, interval))?;
        }
        let (stop, stopped) = oneshot::channel();
        let shared = state.clone();
        let thread = std::thread::Builder::new()
            .name("rust-heartbeat".into())
            .spawn(move || {
                runtime.block_on(async {
                    // Whichever finishes first wins, so stop() also cancels a request in flight.
                    tokio::select! {
                        _ = stopped => {}
                        _ = renew_loop(client, url, ticket, ttl, max_stuck, shared) => {}
                    }
                });
                runtime.shutdown_background();
            })?;
        Ok(Self {
            ttl,
            state,
            stop: Some(stop),
            thread: Some(thread),
        })
    }

    /// Successful renewals so far.
    #[getter]
    fn renewals(&self) -> u64 {
        self.state.lock().unwrap().renewals
    }

    /// The most recent failure, or None if the last renewal worked.
    #[getter]
    fn last_error(&self) -> Option<String> {
        self.state.lock().unwrap().last_error.clone()
    }

    /// True while the heartbeat is running and the lease should still be valid.
    #[getter]
    fn healthy(&self) -> bool {
        let state = self.state.lock().unwrap();
        self.thread.is_some()
            && !state.gave_up
            && state.last_success.is_some_and(|at| at.elapsed() < self.ttl)
    }

    /// Stop renewing. Safe to call more than once.
    fn stop(&mut self, py: Python<'_>) {
        py.detach(|| self.shutdown());
    }

    fn __enter__(slf: Py<Self>) -> Py<Self> {
        slf
    }

    #[pyo3(signature = (*_exc))]
    fn __exit__(&mut self, py: Python<'_>, _exc: &Bound<'_, pyo3::types::PyTuple>) {
        self.stop(py);
    }
}

impl Heartbeat {
    fn shutdown(&mut self) {
        if let Some(stop) = self.stop.take() {
            let _ = stop.send(());
        }
        if let Some(thread) = self.thread.take() {
            let _ = thread.join();
        }
    }
}

impl Drop for Heartbeat {
    fn drop(&mut self) {
        self.shutdown();
    }
}

fn seconds(name: &str, value: f64) -> PyResult<Duration> {
    Duration::try_from_secs_f64(value)
        .ok()
        .filter(|duration| !duration.is_zero())
        .ok_or_else(|| {
            PyValueError::new_err(format!("{name} must be a positive number of seconds"))
        })
}

/// Keep asking Python for a turn. While Python is stuck, try_attach() waits here.
fn watch_python(state: Weak<Mutex<State>>, interval: Duration) {
    // try_attach() returns None once Python is shutting down.
    while Python::try_attach(|_| ()).is_some() {
        let Some(state) = state.upgrade() else { return };
        state.lock().unwrap().last_turn = Instant::now();
        drop(state);
        std::thread::sleep(interval);
    }
}

/// Renew every ttl/3. After a failure, retry every ttl/10.
/// Give up if the lease is gone, or if Python has been stuck for longer than `max_stuck`.
async fn renew_loop(
    client: Client,
    url: Url,
    ticket: String,
    ttl: Duration,
    max_stuck: Option<Duration>,
    state: Arc<Mutex<State>>,
) {
    loop {
        if let Some(max_stuck) = max_stuck {
            let mut state = state.lock().unwrap();
            if state.last_turn.elapsed() > max_stuck {
                state.last_error = Some(format!("Python was stuck for more than {max_stuck:?}"));
                state.gave_up = true;
                return;
            }
        }
        // Count from before the request: the server's clock starts no earlier than this.
        let sent = Instant::now();
        let result = client
            .post(url.clone())
            .query(&[("ticket", &ticket)])
            .send()
            .await;
        let lost = matches!(&result, Ok(r) if r.status() == StatusCode::GONE);
        let result = result.and_then(|r| r.error_for_status());

        let delay = {
            let mut state = state.lock().unwrap();
            match result {
                Ok(_) => {
                    state.renewals += 1;
                    state.last_success = Some(sent);
                    state.last_error = None;
                    ttl / 3
                }
                Err(error) => {
                    state.last_error = Some(error.to_string());
                    state.gave_up = lost;
                    ttl / 10
                }
            }
        };
        if lost {
            return;
        }
        tokio::time::sleep(delay).await;
    }
}

#[pymodule]
fn rust_heartbeat(m: &Bound<'_, PyModule>) -> PyResult<()> {
    m.add_class::<Heartbeat>()?;
    m.add_function(wrap_pyfunction!(dispatch::nearest_drivers, m)?)
}

#[cfg(test)]
mod tests {
    use super::*;

    #[tokio::test]
    async fn gives_up_when_python_is_stuck_too_long() {
        let state = Arc::new(Mutex::new(State::new()));
        std::thread::sleep(Duration::from_millis(20)); // Python had its last turn 20 ms ago
        let (ttl, max_stuck) = (Duration::from_secs(1), Duration::from_millis(10));
        let url = "http://127.0.0.1:1".parse().unwrap(); // never called
        renew_loop(
            Client::new(),
            url,
            "worker".into(),
            ttl,
            Some(max_stuck),
            state.clone(),
        )
        .await;
        assert!(state.lock().unwrap().gave_up);
    }
}
````

`src/dispatch.rs`

````rust
use pyo3::prelude::*;

/// Send the nearest driver to every order. Return the total distance in city blocks.
#[pyfunction]
pub fn nearest_drivers(py: Python<'_>, orders: i64, drivers: i64) -> i64 {
    // detach() releases the GIL, so other Python threads keep running meanwhile.
    py.detach(|| total_distance(orders, drivers))
}

fn total_distance(orders: i64, drivers: i64) -> i64 {
    // Made-up but repeatable positions on a 10,000 x 10,000 block city.
    let driver_positions: Vec<(i64, i64)> = (0..drivers)
        .map(|i| (i * 7919 % 10_000, i * 6101 % 10_000))
        .collect();
    let mut total = 0;
    for i in 0..orders {
        let (x, y) = (i * 3571 % 10_000, i * 9241 % 10_000);
        let mut nearest = 20_000;
        for (driver_x, driver_y) in &driver_positions {
            let distance = (x - driver_x).abs() + (y - driver_y).abs();
            if distance < nearest {
                nearest = distance;
            }
        }
        total += nearest;
    }
    total
}

#[cfg(test)]
mod tests {
    use super::total_distance;

    #[test]
    fn picks_the_nearest_driver() {
        // Order 0 is at (0, 0), right where driver 0 is.
        // Order 1 is at (3571, 9241). Driver 1, at (7919, 6101), is the nearest.
        assert_eq!(total_distance(2, 2), (7919 - 3571) + (9241 - 6101));
    }

    #[test]
    fn no_orders_means_no_distance() {
        assert_eq!(total_distance(0, 5), 0);
    }
}
````

- [ ] **Step 5: Run the Rust tests and checks**

```bash
cargo update                                 # latest compatible libraries
cargo test                                   # expected: 3 passed
cargo fmt --check                            # formatting; expected: no output
cargo clippy --all-targets -- -D warnings    # common mistakes; expected: no warnings
```

The Rust tests need no server and no Kubernetes.

- [ ] **Step 6: Build the module, and check that the Python tests pass**

Run: `maturin develop --release --extras dev && pytest tests/test_heartbeat.py`
Expected: `7 passed`

- [ ] **Step 7: Make the first commit**

```bash
git add .
git commit -m "feat: add Rust heartbeat and nearest-driver calculation"
```

---

### Task 3: Worker Manager, a Rust server

**Files:** Replace `rust-worker-manager/Cargo.toml` and `rust-worker-manager/src/main.rs`. Create `rust-worker-manager/src/leases.rs`, which holds its tests, and `worker.py`

**Interfaces:**
- Produces: `cargo run -q -p rust-worker-manager -- TTL PORT`. It prints `listening on PORT`, then `lease expired, deleting WORKER` when a lease runs out. Port 0 picks a free port.
- Produces: `POST /start?app=NAME`, which returns the worker's name, and `POST /refresh?ticket=WORKER`, which returns 200, or 410 once the lease has run out
- Produces: `GET /workers`, which returns the seconds left for each worker as JSON, for the web page

- [ ] **Step 1: Write the timer rules and their tests**

`rust-worker-manager/Cargo.toml`

````toml
[package]
name = "rust-worker-manager"
version = "0.1.0"
edition = "2024"

[dependencies]
axum = "0.8.9"
k8s-openapi = { version = "0.29.0", features = ["latest"] }
kube = { version = "5.3.0", default-features = false, features = ["client", "rustls-tls", "aws-lc-rs"] }
serde_json = "1.0.157"
tokio = { version = "1.55.0", features = ["rt-multi-thread", "macros", "net", "time"] }
````

`rust-worker-manager/src/leases.rs`

````rust
use std::collections::{HashMap, HashSet};
use std::time::{Duration, Instant};

/// Remembers when each worker was last needed. The ticket is the worker's name.
pub struct Leases {
    ttl: Duration,
    last_renewal: HashMap<String, Instant>,
    expired: HashSet<String>,
}

impl Leases {
    pub fn new(ttl: Duration) -> Self {
        Self {
            ttl,
            last_renewal: HashMap::new(),
            expired: HashSet::new(),
        }
    }

    /// Reset the worker's timer. Returns false if its lease has already run out.
    pub fn renew(&mut self, ticket: String) -> bool {
        if self.expired.contains(&ticket) {
            return false;
        }
        self.last_renewal.insert(ticket, Instant::now());
        true
    }

    /// Seconds left for every worker that is still leased.
    pub fn seconds_left(&self) -> HashMap<String, f64> {
        let left = |renewed: &Instant| self.ttl.saturating_sub(renewed.elapsed()).as_secs_f64();
        self.last_renewal
            .iter()
            .map(|(ticket, renewed)| (ticket.clone(), left(renewed)))
            .collect()
    }

    /// Return the workers whose lease has just run out.
    pub fn take_expired(&mut self) -> Vec<String> {
        let ttl = self.ttl;
        let expired: Vec<String> = self
            .last_renewal
            .extract_if(|_, renewed| renewed.elapsed() > ttl)
            .map(|(ticket, _)| ticket)
            .collect();
        self.expired.extend(expired.iter().cloned());
        expired
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn a_renewed_worker_is_kept() {
        let mut leases = Leases::new(Duration::from_secs(60));
        assert!(leases.renew("worker".into()));
        assert!(leases.take_expired().is_empty());
    }

    #[test]
    fn a_silent_worker_expires_for_good() {
        let mut leases = Leases::new(Duration::from_millis(1));
        leases.renew("worker".into());
        std::thread::sleep(Duration::from_millis(5));
        assert_eq!(leases.take_expired(), ["worker"]);
        assert!(!leases.renew("worker".into()));
    }
}
````

- [ ] **Step 2: Write the server and the worker**

`rust-worker-manager/src/main.rs`

````rust
//! Worker Manager: starts worker pods, and deletes a worker when its lease runs out.
//!
//! POST /start?app=<name>         start a worker and return its name, which is also its ticket
//! POST /refresh?ticket=<worker>  "I still need it": reset the worker's timer
//! GET  /workers                  the seconds left for each worker, for the web page
//!
//! Usage: rust-worker-manager TTL PORT   (outside Kubernetes it only pretends to run workers)

mod leases;

use std::collections::HashMap;
use std::error::Error;
use std::sync::{Arc, Mutex};
use std::time::{Duration, SystemTime, UNIX_EPOCH};

use axum::extract::{Query, State};
use axum::http::StatusCode;
use axum::routing::{get, post};
use axum::{Json, Router};
use k8s_openapi::api::core::v1::Pod;
use kube::api::{DeleteParams, PostParams};
use kube::{Api, Client, Config};
use leases::Leases;
use serde_json::json;

struct Manager {
    leases: Mutex<Leases>,
    /// None outside Kubernetes.
    pods: Option<Api<Pod>>,
}

type Params = Query<HashMap<String, String>>;

#[tokio::main]
async fn main() -> Result<(), Box<dyn Error>> {
    let mut args = std::env::args().skip(1);
    let ttl: f64 = args.next().ok_or("missing TTL")?.parse()?;
    let port: u16 = args.next().ok_or("missing PORT")?.parse()?;

    // Only ever use the cluster we run in, never the one in your kubectl settings.
    let pods = if std::env::var_os("KUBERNETES_SERVICE_HOST").is_some() {
        Some(Api::default_namespaced(Client::try_from(
            Config::incluster()?,
        )?))
    } else {
        None
    };
    let leases = Mutex::new(Leases::new(Duration::try_from_secs_f64(ttl)?));
    let manager = Arc::new(Manager { leases, pods });
    tokio::spawn(delete_expired_workers(manager.clone()));

    let app = Router::new()
        .route("/start", post(start))
        .route("/refresh", post(refresh))
        .route("/workers", get(workers))
        .with_state(manager);
    let listener = tokio::net::TcpListener::bind(("0.0.0.0", port)).await?;
    println!("listening on {}", listener.local_addr()?.port());
    axum::serve(listener, app).await?;
    Ok(())
}

async fn start(
    State(manager): State<Arc<Manager>>,
    Query(params): Params,
) -> Result<String, (StatusCode, String)> {
    let app = params
        .get("app")
        .ok_or((StatusCode::BAD_REQUEST, "missing app".into()))?;
    let name = create_worker(&manager, app)
        .await
        .map_err(|error| (StatusCode::SERVICE_UNAVAILABLE, error.to_string()))?;
    manager.leases.lock().unwrap().renew(name.clone());
    println!("started {name}");
    Ok(name)
}

async fn refresh(State(manager): State<Arc<Manager>>, Query(params): Params) -> StatusCode {
    let Some(ticket) = params.get("ticket") else {
        return StatusCode::BAD_REQUEST;
    };
    if manager.leases.lock().unwrap().renew(ticket.clone()) {
        StatusCode::OK
    } else {
        StatusCode::GONE
    }
}

async fn workers(State(manager): State<Arc<Manager>>) -> Json<HashMap<String, f64>> {
    Json(manager.leases.lock().unwrap().seconds_left())
}

async fn create_worker(manager: &Manager, app: &str) -> Result<String, Box<dyn Error>> {
    let now = SystemTime::now().duration_since(UNIX_EPOCH)?.as_millis();
    let name = format!("worker-{app}-{now}");
    if let Some(pods) = &manager.pods {
        let pod: Pod = serde_json::from_value(json!({
            "metadata": {"name": name, "labels": {"app": "worker"}},
            "spec": {
                "restartPolicy": "Never",
                "terminationGracePeriodSeconds": 1,
                "automountServiceAccountToken": false,
                "containers": [{
                    "name": "main",
                    "image": "rust-heartbeat-demo:1",
                    "imagePullPolicy": "Never",
                    "command": ["python", "worker.py"],
                }],
            },
        }))?;
        pods.create(&PostParams::default(), &pod).await?;
    }
    Ok(name)
}

async fn delete_expired_workers(manager: Arc<Manager>) {
    loop {
        let expired = manager.leases.lock().unwrap().take_expired();
        for worker in expired {
            println!("lease expired, deleting {worker}");
            if let Some(pods) = manager.pods.clone() {
                tokio::spawn(delete_worker(pods, worker));
            }
        }
        tokio::time::sleep(Duration::from_millis(100)).await;
    }
}

/// Keep trying until the pod is gone, so that a failed request can't leave a worker behind.
async fn delete_worker(pods: Api<Pod>, worker: String) {
    while let Err(error) = pods.delete(&worker, &DeleteParams::default()).await {
        if matches!(&error, kube::Error::Api(status) if status.code == 404) {
            return; // already gone
        }
        println!("could not delete {worker}, trying again: {error}");
        tokio::time::sleep(Duration::from_secs(1)).await;
    }
}
````

`worker.py`

````python
"""Stands in for a worker that does useful work for hours: python worker.py"""
import itertools
import time

for item in itertools.count(1):
    print(f"processed item {item}", flush=True)
    time.sleep(1)
````

- [ ] **Step 3: Run the Rust tests and checks**

```bash
cargo test --workspace                                   # expected: 3 passed, then 2 passed
cargo fmt --all --check                                  # expected: no output
cargo clippy --workspace --all-targets -- -D warnings    # expected: no warnings
```

- [ ] **Step 4: Try it**

Run: `cargo run -q -p rust-worker-manager -- 3 9000`, and in a second terminal: `curl -X POST "http://127.0.0.1:9000/start?app=me"`
Expected: `curl` prints a name such as `worker-me-1790000000000`. After 3 seconds the server prints `lease expired, deleting worker-me-...`. Stop it with Ctrl+C. Outside Kubernetes it only pretends, so no pod is created.

- [ ] **Step 5: Commit**

```bash
git add .
git commit -m "feat: add Worker Manager"
```

---

### Task 4: Python and Java equivalents, and the comparisons

**Files:** Create `renewal.py`, `example.py`, `heartbeats/__init__.py`, `heartbeats/python_heartbeat.py`, `heartbeats/JavaHeartbeat.java`, `dispatch/__init__.py`, `dispatch/python_dispatch.py`, `dispatch/JavaDispatch.java`, `tests/conftest.py`. Test: `tests/test_survival.py`, `tests/test_dispatch.py`

**Interfaces:**
- Consumes: `Heartbeat`, `nearest_drivers` and `slow_job` from Task 2, and `rust-worker-manager` from Task 3
- Produces: `heartbeats.start(name, url, ticket, ttl, max_stuck=None)` returning an object with `.stop()`, where `name` is `python`, `java` or `rust`; `dispatch.dispatch(name, orders, drivers) -> (total_distance, seconds)`

- [ ] **Step 1: Write the failing tests**

`tests/conftest.py`

````python
import shutil
import subprocess

import pytest


@pytest.fixture
def java():
    """Compile the Java classes, or skip the test if there is no JDK."""
    if not shutil.which("javac") or subprocess.run(["javac", "-version"]).returncode:
        pytest.skip("no JDK installed")
    subprocess.run(["javac", "-d", "build", "heartbeats/JavaHeartbeat.java",
                    "dispatch/JavaDispatch.java"], check=True)
````

`tests/test_survival.py`

````python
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
````

`tests/test_dispatch.py`

````python
import pytest

from dispatch import dispatch


def test_picks_the_nearest_driver():
    # Order 1 is at (3571, 9241). Drivers are at (0, 0) and (7919, 6101).
    # Order 0 is at (0, 0), right where driver 0 is.
    assert dispatch("python", 2, 2)[0] == 0 + (7919 - 3571) + (9241 - 6101)


@pytest.mark.parametrize("name", ["java", "rust"])
def test_same_answer_as_python(name, request):
    if name == "java":
        request.getfixturevalue("java")
    assert dispatch(name, 200, 500)[0] == dispatch("python", 200, 500)[0]
````

- [ ] **Step 2: Check that they fail**

Run: `pytest tests/test_survival.py tests/test_dispatch.py`
Expected: import errors, because `heartbeats.start` and `dispatch.dispatch` don't exist yet

- [ ] **Step 3: Write the equivalents**

`heartbeats/__init__.py`

````python
"""The three heartbeats behind one function: start("python" | "java" | "rust", ...)."""
import subprocess

from heartbeats.python_heartbeat import PythonHeartbeat

# Small-footprint JVM settings, so the memory comparison is fair to Java.
JAVA = ["java", "-XX:+UseSerialGC", "-XX:TieredStopAtLevel=1", "-Xmx16m",
        "-cp", "build", "JavaHeartbeat"]


class JavaProcess:
    """A helper process beside the app. It exits when its stdin closes."""

    def __init__(self, url, ticket, ttl):
        self.process = subprocess.Popen([*JAVA, url, ticket, str(ttl)], stdin=subprocess.PIPE)

    def stop(self):
        self.process.stdin.close()
        self.process.wait()


def start(name, url, ticket, ttl, max_stuck=None):
    """Only the Rust heartbeat supports `max_stuck`."""
    if name == "rust":
        # Imported here, so that scale.py counts the memory of loading the Rust module.
        from rust_heartbeat import Heartbeat

        return Heartbeat(url, ticket, ttl, max_stuck)
    return {"python": PythonHeartbeat, "java": JavaProcess}[name](url, ticket, ttl)
````

`heartbeats/python_heartbeat.py`

````python
import threading
import urllib.error
import urllib.request


class PythonHeartbeat:
    """A thread inside the app."""

    def __init__(self, url, ticket, ttl):
        self.url, self.ttl = f"{url}/refresh?ticket={ticket}", ttl
        self.stopped = threading.Event()
        threading.Thread(target=self.renew_loop, daemon=True).start()

    def renew_loop(self):
        while not self.stopped.is_set():
            delay = self.ttl / 3
            try:
                urllib.request.urlopen(self.url, data=b"", timeout=self.ttl / 3).close()
            except urllib.error.HTTPError as error:
                if error.code == 410:
                    return
                delay = self.ttl / 10
            except OSError:
                delay = self.ttl / 10
            self.stopped.wait(delay)

    def stop(self):
        self.stopped.set()
````

`heartbeats/JavaHeartbeat.java`

````java
import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse.BodyHandlers;
import java.time.Duration;

/** The same heartbeat in Java, run as a helper process beside the Python application. */
public class JavaHeartbeat {
    public static void main(String[] args) throws IOException {
        URI uri = URI.create(args[0] + "/refresh?ticket=" + args[1]);
        long ttlMillis = (long) (Double.parseDouble(args[2]) * 1000);
        Thread thread = new Thread(() -> renewLoop(uri, ttlMillis));
        thread.setDaemon(true);
        thread.start();
        System.in.readAllBytes(); // returns when the parent closes the pipe or dies
    }

    static void renewLoop(URI uri, long ttlMillis) {
        HttpClient client = HttpClient.newHttpClient();
        HttpRequest request = HttpRequest.newBuilder(uri)
                .timeout(Duration.ofMillis(ttlMillis / 3))
                .POST(HttpRequest.BodyPublishers.noBody())
                .build();
        try {
            while (true) {
                long delay = ttlMillis / 10;
                try {
                    int status = client.send(request, BodyHandlers.discarding()).statusCode();
                    if (status == 410) return;
                    if (status == 200) delay = ttlMillis / 3;
                } catch (IOException e) {
                    // Retry after the shorter delay.
                }
                Thread.sleep(delay);
            }
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
        }
    }
}
````

`dispatch/__init__.py`

````python
"""Find the nearest driver for every order, in "python", "java" or "rust"."""
import subprocess
import time

import rust_heartbeat
from dispatch import python_dispatch


def dispatch(name, orders, drivers):
    """Return the total distance, and how many seconds the calculation took."""
    if name == "java":
        # Java times itself, so starting the JVM doesn't count against it.
        output = subprocess.check_output(
            ["java", "-cp", "build", "JavaDispatch", str(orders), str(drivers)])
        total, seconds = output.split()
        return int(total), float(seconds)
    function = {"python": python_dispatch, "rust": rust_heartbeat}[name].nearest_drivers
    started = time.perf_counter()
    total = function(orders, drivers)
    return total, time.perf_counter() - started
````

`dispatch/python_dispatch.py`

````python
def nearest_drivers(orders, drivers):
    """Send the nearest driver to every order. Return the total distance in city blocks."""
    # Made-up but repeatable positions on a 10,000 x 10,000 block city.
    driver_positions = [(i * 7919 % 10_000, i * 6101 % 10_000) for i in range(drivers)]
    total = 0
    for i in range(orders):
        x, y = i * 3571 % 10_000, i * 9241 % 10_000
        nearest = 20_000
        for driver_x, driver_y in driver_positions:
            distance = abs(x - driver_x) + abs(y - driver_y)
            if distance < nearest:
                nearest = distance
        total += nearest
    return total
````

`dispatch/JavaDispatch.java`

````java
public class JavaDispatch {
    /** Send the nearest driver to every order. Return the total distance in city blocks. */
    static long nearestDrivers(int orders, int drivers) {
        // Made-up but repeatable positions on a 10,000 x 10,000 block city.
        long[] driverX = new long[drivers];
        long[] driverY = new long[drivers];
        for (int i = 0; i < drivers; i++) {
            driverX[i] = i * 7919L % 10_000;
            driverY[i] = i * 6101L % 10_000;
        }
        long total = 0;
        for (int i = 0; i < orders; i++) {
            long x = i * 3571L % 10_000, y = i * 9241L % 10_000;
            total += nearest(x, y, driverX, driverY);
        }
        return total;
    }

    /** The distance to the nearest driver. A separate method, so that the JVM can compile it fully. */
    static long nearest(long x, long y, long[] driverX, long[] driverY) {
        long nearest = 20_000;
        for (int d = 0; d < driverX.length; d++) {
            long distance = Math.abs(x - driverX[d]) + Math.abs(y - driverY[d]);
            if (distance < nearest) {
                nearest = distance;
            }
        }
        return nearest;
    }

    public static void main(String[] args) {
        long started = System.nanoTime();
        long total = nearestDrivers(Integer.parseInt(args[0]), Integer.parseInt(args[1]));
        System.out.println(total + " " + (System.nanoTime() - started) / 1e9);
    }
}
````

- [ ] **Step 4: Check that they pass**

Run: `pytest tests/test_survival.py tests/test_dispatch.py -v`
Expected: `6 passed`. If Java is skipped, the JDK isn't on your `PATH`.

The `python` case passes **because its lease is lost**. If it kept the lease, the job wouldn't be blocking Python and the comparison would prove nothing.

- [ ] **Step 5: Add the two small examples**

`renewal.py`

````python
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
````

Run: `python renewal.py`
Expected: the time left jumps back to 3.0 s at each renewal. After the heartbeat stops it falls to 0, and `lease expired, deleting my-worker` appears.

`example.py`

````python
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
````

Run: `python example.py`
Expected (your times will differ):

```text
listening on 9000
Python was blocked for 4.3 s (the lease is 3 s)
Rust renewed 4 times meanwhile
Lease still valid: True
```

If the block is shorter than 3 s on your machine, raise `slow_job(27)` by 1.

- [ ] **Step 6: Commit**

```bash
git add .
git commit -m "feat: compare Python, Java and Rust"
```

---

### Task 5: Run it on minikube

**Files:** Create `app.py`, `Dockerfile`, `.dockerignore`, `k8s.yaml`, `demo.py`, `scale.py`

**Interfaces:**
- Consumes: `heartbeats.start`, `dispatch.dispatch`, `slow_job` and the Worker Manager from Tasks 2 to 4
- Produces: `GET /dispatch?orders=N&drivers=N`, `GET /` (worker name, job state and heartbeat memory) and `POST /job?length=N` on each app; `python demo.py`, which exits 0 only if the results match the success criteria

- [ ] **Step 1: Write the app**

`app.py`

````python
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
````

- [ ] **Step 2: Write the image and manifests**

`.dockerignore`

````text
.git
.venv
target
build
docs
ui
````

`Dockerfile`

````text
FROM rust:1-slim-bookworm AS rust

FROM python:3.14-slim-bookworm AS build
COPY --from=rust /usr/local/rustup /usr/local/rustup
COPY --from=rust /usr/local/cargo /usr/local/cargo
ENV RUSTUP_HOME=/usr/local/rustup CARGO_HOME=/usr/local/cargo PATH=/usr/local/cargo/bin:$PATH
RUN apt-get update && apt-get install -y --no-install-recommends build-essential cmake
RUN pip install --no-cache-dir "maturin>=1.17,<2"
WORKDIR /src
COPY Cargo.toml Cargo.lock pyproject.toml ./
COPY src src
COPY rust-worker-manager rust-worker-manager
RUN maturin build --release --locked --out /wheels
RUN cargo build --release --locked -p rust-worker-manager

FROM eclipse-temurin:21-jdk AS java
COPY heartbeats/JavaHeartbeat.java dispatch/JavaDispatch.java /src/
RUN javac -d /classes /src/*.java

FROM python:3.14-slim-bookworm
COPY --from=eclipse-temurin:21-jre /opt/java/openjdk /opt/java
ENV PATH=/opt/java/bin:$PATH PYTHONUNBUFFERED=1
COPY --from=build /wheels /wheels
RUN pip install --no-cache-dir /wheels/*.whl "fastapi>=0.168,<1" "uvicorn>=0.58,<1"
COPY --from=build /src/target/release/rust-worker-manager /usr/local/bin/
WORKDIR /app
COPY --from=java /classes build
COPY heartbeats heartbeats
COPY dispatch dispatch
COPY *.py ./
CMD ["uvicorn", "app:app", "--host", "0.0.0.0", "--port", "8000"]
````

`k8s.yaml`

````yaml
# Three copies of one app that differ only in LANGUAGE, plus the Worker Manager.
# The Worker Manager starts the worker pods, so they are not listed here.
# There is no liveness probe on purpose: a blocked app would fail it too, and
# the test would restart the app instead of showing what happens to its worker.
apiVersion: v1
kind: Namespace
metadata: {name: heartbeat-demo}
---
apiVersion: v1
kind: ServiceAccount
metadata: {name: worker-manager, namespace: heartbeat-demo}
---
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata: {name: worker-manager, namespace: heartbeat-demo}
rules:
  - {apiGroups: [""], resources: [pods], verbs: [create, delete]}
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata: {name: worker-manager, namespace: heartbeat-demo}
roleRef: {apiGroup: rbac.authorization.k8s.io, kind: Role, name: worker-manager}
subjects:
  - {kind: ServiceAccount, name: worker-manager, namespace: heartbeat-demo}
---
apiVersion: v1
kind: Service
metadata: {name: worker-manager, namespace: heartbeat-demo}
spec:
  selector: {app: worker-manager}
  ports: [{port: 9000}]
---
apiVersion: apps/v1
kind: Deployment
metadata: {name: worker-manager, namespace: heartbeat-demo}
spec:
  # Leases live in memory, so two managers must never run at once.
  strategy: {type: Recreate}
  selector: {matchLabels: {app: worker-manager}}
  template:
    metadata: {labels: {app: worker-manager}}
    spec:
      serviceAccountName: worker-manager
      terminationGracePeriodSeconds: 1
      containers:
        - name: main
          image: rust-heartbeat-demo:1
          imagePullPolicy: Never
          command: [rust-worker-manager, "10", "9000"]
---
apiVersion: apps/v1
kind: Deployment
metadata: {name: python, namespace: heartbeat-demo}
spec:
  selector: {matchLabels: {app: python}}
  template:
    metadata: {labels: {app: python}}
    spec:
      terminationGracePeriodSeconds: 1
      automountServiceAccountToken: false
      containers:
        - name: main
          image: rust-heartbeat-demo:1
          imagePullPolicy: Never
          env:
            - {name: LANGUAGE, value: python}
            - {name: TTL, value: "10"}
            - {name: MANAGER_URL, value: "http://worker-manager:9000"}
          readinessProbe:
            httpGet: {path: /, port: 8000}
            periodSeconds: 1
---
apiVersion: apps/v1
kind: Deployment
metadata: {name: java, namespace: heartbeat-demo}
spec:
  selector: {matchLabels: {app: java}}
  template:
    metadata: {labels: {app: java}}
    spec:
      terminationGracePeriodSeconds: 1
      automountServiceAccountToken: false
      containers:
        - name: main
          image: rust-heartbeat-demo:1
          imagePullPolicy: Never
          env:
            - {name: LANGUAGE, value: java}
            - {name: TTL, value: "10"}
            - {name: MANAGER_URL, value: "http://worker-manager:9000"}
          readinessProbe:
            httpGet: {path: /, port: 8000}
            periodSeconds: 1
---
apiVersion: apps/v1
kind: Deployment
metadata: {name: rust, namespace: heartbeat-demo}
spec:
  selector: {matchLabels: {app: rust}}
  template:
    metadata: {labels: {app: rust}}
    spec:
      terminationGracePeriodSeconds: 1
      automountServiceAccountToken: false
      containers:
        - name: main
          image: rust-heartbeat-demo:1
          imagePullPolicy: Never
          env:
            - {name: LANGUAGE, value: rust}
            - {name: TTL, value: "10"}
            - {name: MANAGER_URL, value: "http://worker-manager:9000"}
          readinessProbe:
            httpGet: {path: /, port: 8000}
            periodSeconds: 1
````

- [ ] **Step 3: Write the demo and the memory test**

`demo.py`

````python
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
````

`scale.py`

````python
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
````

- [ ] **Step 4: Build and deploy** (Docker must be running)

```bash
minikube start --driver=docker
docker build --pull -t rust-heartbeat-demo:1 .
kubectl --context minikube delete namespace heartbeat-demo --ignore-not-found
minikube image rm rust-heartbeat-demo:1    # minikube would keep using an older copy
minikube image load rust-heartbeat-demo:1
kubectl --context minikube apply -f k8s.yaml
```

- [ ] **Step 5: Check that idle apps keep their workers**

Wait 60 seconds (six leases), then run: `kubectl --context minikube -n heartbeat-demo get pods`
Expected: seven pods, all `1/1 Running` with 0 restarts: the manager, three apps, and three workers older than 30 seconds.

To see a worker working, run `kubectl --context minikube -n heartbeat-demo logs -l app=worker --tail=2`.

- [ ] **Step 6: Run the demo**

Run: `python demo.py; echo "exit $?"`
Expected: exit 0 and tables like these, measured on minikube while writing the plan:

| Language | Time | Total distance |
|---|---|---|
| python | 0.365 s | 153,624 blocks |
| java | 0.008 s | 153,624 blocks |
| rust | 0.003 s | 153,624 blocks |

| Language | Time | Total distance |
|---|---|---|
| java | 0.373 s | 15,340,440 blocks |
| rust | 0.258 s | 15,340,440 blocks |

| Heartbeat | Worker | Python was blocked for | Extra memory |
|---|---|---|---|
| python | LOST | 14 s | 0.1 MB |
| java | kept | 14 s | 57.6 MB |
| rust | kept | 14 s | 1.9 MB |

Rust heartbeat, Python stuck for longer than the 30 s limit: worker removed after 39 s

Each run restarts the apps first, so you can repeat it.

If your machine is fast enough that the Python heartbeat keeps its worker, raise `JOB_LENGTH` by 1.

- [ ] **Step 7: Confirm that the Worker Manager deleted them**

Run: `kubectl --context minikube -n heartbeat-demo logs deploy/worker-manager`
Expected: `started` lines for the workers, then `lease expired, deleting worker-python-...` and, from the stuck-too-long test, `worker-rust-...`. Restarting the apps also releases their previous workers, so those appear as well.

- [ ] **Step 8: Measure the heartbeats of 50 apps**

Run: `docker run --rm rust-heartbeat-demo:1 python scale.py` (about a minute; needs about 3 GB of memory for Docker)
Expected: a table like this one. Among the heartbeats that survive a busy Python, Rust needs by far the least.

| Heartbeat | Total | Per app |
|---|---|---|
| Python thread | 82 MB | 1.6 MB |
| separate Python program | 511 MB | 10.2 MB |
| Java program | 1,883 MB | 37.7 MB |
| Rust module | 33 MB | 0.7 MB |

- [ ] **Step 9: Commit**

```bash
git add .
git commit -m "feat: add minikube demo and memory test"
```

---

### Task 6: Web page

**Files:** Create `dashboard.py`, `ui/package.json`, `ui/vite.config.js`, `ui/index.html`, `ui/src/main.jsx`, `ui/src/style.css`

**Interfaces:**
- Consumes: `start_fresh`, `start_job`, `job_seconds`, `wait_for`, `worker_status` and `nearest_driver` from `demo.py`; `scale.py`; `GET /workers` on the Worker Manager
- Produces: `python dashboard.py`, which serves the page at http://127.0.0.1:8080. `GET /api/state` returns everything the page shows. `POST /api/run/GOAL` starts one test, where `GOAL` is `keep`, `free`, `speed` or `memory`.

- [ ] **Step 1: Write the server**

`dashboard.py`

````python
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
````

- [ ] **Step 2: Write the page**

`ui/package.json`

````json
{
  "name": "rust-heartbeat-ui",
  "private": true,
  "type": "module",
  "scripts": {
    "build": "vite build"
  },
  "dependencies": {
    "react": "^19.3.1",
    "react-dom": "^19.3.1"
  },
  "devDependencies": {
    "@vitejs/plugin-react": "^6.4.0",
    "vite": "^8.4.6"
  }
}
````

`ui/vite.config.js`

````javascript
import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";

export default defineConfig({ plugins: [react()] });
````

`ui/index.html`

````html
<!doctype html>
<html lang="en">
  <head>
    <meta charset="utf-8" />
    <meta name="viewport" content="width=device-width, initial-scale=1" />
    <title>Small Rust, Big Impact</title>
    <link rel="icon" href="data:," />
  </head>
  <body>
    <div id="root"></div>
    <script type="module" src="/src/main.jsx"></script>
  </body>
</html>
````

`ui/src/main.jsx`

````jsx
import { useEffect, useState } from "react";
import { createRoot } from "react-dom/client";
import "./style.css";

const TIMER = 10; // seconds, the same as in k8s.yaml
const LIMIT = 30; // seconds, the same as MAX_STUCK in app.py
const APPS = { python: "Python", java: "Java", rust: "Rust" };

function App() {
  const [state, setState] = useState(null);

  useEffect(() => {
    const refresh = () =>
      fetch("/api/state").then((reply) => reply.json()).then(setState, () => setState(null));
    refresh();
    const timer = setInterval(refresh, 500);
    return () => clearInterval(timer);
  }, []);

  if (!state) return <main>Waiting for dashboard.py...</main>;
  const button = (goal, text) => (
    <button disabled={!!state.running} onClick={() => fetch(`/api/run/${goal}`, { method: "POST" })}>
      {text}
    </button>
  );

  return (
    <main>
      <header>
        <h1>Small Rust, Big Impact</h1>
        <p>Keeps going. Runs fast. Stays light.</p>
      </header>
      {state.error && <p className="error">Something went wrong: {state.error}</p>}

      <section className="wide">
        <h2>Python gets stuck. Who keeps the worker?</h2>
        <p>Each heartbeat keeps saying "I still need my worker". Silent for {TIMER} s, and it is deleted.</p>
        {Object.entries(APPS).map(([app, name]) => (
          <Timer key={app} name={name} left={state.seconds_left && state.seconds_left[app]} />
        ))}
        <footer>
          {button("keep", "Make Python busy")}
          {button("free", "Freeze Python for too long")}
          <strong>{story(state)}</strong>
        </footer>
      </section>

      <section>
        <h2>Speed</h2>
        <p>Find the nearest of 5,000 drivers for 2,000 orders</p>
        <Bars rows={state.speed} show={(value) => `${value.toFixed(3)} s`} />
        {state.speed_more.length > 0 && <p>100 times more orders, without Python</p>}
        <Bars rows={state.speed_more} show={(value) => `${value.toFixed(2)} s`} />
        <footer>
          {button("speed", "Run the calculation")}
          <strong>{state.running === "speed" ? state.step : speedResult(state)}</strong>
        </footer>
      </section>

      <section>
        <h2>Memory</h2>
        <p>Extra memory for the heartbeats of 50 apps</p>
        <Bars rows={state.memory} show={(value) => `${value.toLocaleString("en")} MB`} />
        <footer>
          {button("memory", "Measure 50 apps")}
          <strong>{state.running === "memory" ? state.step : memoryResult(state)}</strong>
        </footer>
      </section>
    </main>
  );
}

/** One sentence that tells the audience what is happening. */
function story(state) {
  const seconds = Math.round(state.stuck_seconds ?? 0);
  if (state.running === "keep") return state.step || `Python has been stuck for ${seconds} s`;
  if (state.running === "free") {
    if (state.step) return state.step;
    return seconds <= LIMIT
      ? `Python stuck for ${seconds} s: Rust keeps the worker, up to ${LIMIT} s`
      : `Python stuck for ${seconds} s: past the limit, Rust lets go`;
  }
  if (state.free) return `Rust let go after ${state.free} s, so a frozen app can't hold a worker forever`;
  if (state.keep) {
    const kept = Object.keys(APPS).filter((app) => state.keep[app] === "kept");
    return `Kept their worker: ${kept.map((app) => APPS[app]).join(" and ") || "nobody"}`;
  }
  return "";
}

const find = (rows, name) => rows.find((row) => row.name === name)?.value;

function speedResult({ speed, speed_more }) {
  if (speed_more.length < 2) return "";
  const python = Math.round(find(speed, "Python") / find(speed, "Rust"));
  const java = (find(speed_more, "Java") / find(speed_more, "Rust")).toFixed(1);
  return `Rust: ${python}× faster than plain Python, ${java}× faster than Java in this test`;
}

function memoryResult({ memory }) {
  if (memory.length < 4) return "";
  const times = Math.round(find(memory, "separate Python program") / find(memory, "Rust module"));
  return `The Python thread goes silent when Python is stuck. Of the rest, Rust needs ${times}× less than the next best`;
}

function Timer({ name, left }) {
  if (left === null) return <Row name={`${name} heartbeat`} share={0}><span className="pill">No connection</span></Row>;
  const lost = left === undefined;
  return (
    <Row name={`${name} heartbeat`} share={lost ? 0 : left / TIMER}>
      <span className={lost ? "pill bad" : "pill good"}>
        {lost ? "✗ Worker deleted" : `✓ ${Math.ceil(left)} s left`}
      </span>
    </Row>
  );
}

function Bars({ rows, show }) {
  const longest = Math.max(...rows.map((row) => row.value));
  return rows.map((row) => (
    <Row key={row.name} name={row.name} share={row.value / longest}>{show(row.value)}</Row>
  ));
}

function Row({ name, share, children }) {
  return (
    <div className={name.startsWith("Rust") ? "row rust" : "row"}>
      <span className="name">{name}</span>
      <span className="track">
        <span className="bar" style={{ width: `${share * 100}%` }} />
      </span>
      <span className="value">{children}</span>
    </div>
  );
}

createRoot(document.getElementById("root")).render(<App />);
````

`ui/src/style.css`

````css
:root { color-scheme: light; font: 20px/1.4 system-ui, sans-serif; color: #191919; background: #f5f5f3; }
body { margin: 0; }
main { max-width: 1500px; margin: 0 auto; padding: 28px 32px; display: grid; grid-template-columns: 1fr 1fr; gap: 20px; }
header, .wide, .error { grid-column: 1 / -1; }
h1 { font-size: 40px; letter-spacing: -0.02em; margin: 0; }
h2 { font-size: 26px; margin: 0; }
p { margin: 4px 0 14px; color: #595959; }
header p { margin-bottom: 0; font-size: 24px; }
section { display: flex; flex-direction: column; background: #fff; border: 1px solid #e4e4e0; border-radius: 14px; padding: 22px 26px; }
.row { display: grid; grid-template-columns: 240px 1fr 110px; gap: 16px; align-items: center; height: 38px; }
.wide .row { grid-template-columns: 200px 1fr 200px; height: 46px; }
.name::first-letter { text-transform: uppercase; }
.value { font-variant-numeric: tabular-nums; }
.track { height: 22px; border-left: 2px solid #999; }
.bar { display: block; height: 100%; background: #9a9a9a; border-radius: 0 4px 4px 0; transition: width 0.5s linear; }
.rust .bar { background: #eb6834; }
.rust .name, .rust .value { font-weight: 700; }
.pill { padding: 4px 12px; border-radius: 999px; white-space: nowrap; }
.good { background: #e6f4e8; color: #0b5a18; }
.bad { background: #fbe6e6; color: #a01f20; }
footer { display: flex; flex-wrap: wrap; align-items: center; gap: 12px; margin-top: auto; padding-top: 16px; min-height: 46px; }
button { font: inherit; font-weight: 600; padding: 9px 18px; border: 0; border-radius: 8px; background: #191919; color: #fff; cursor: pointer; }
button:hover:enabled { background: #3a3a3a; }
button:disabled { background: #d5d5d1; color: #6b6b6b; cursor: default; }
.error { color: #a01f20; }
@media (max-width: 1000px) { main { grid-template-columns: 1fr; } }
````

- [ ] **Step 3: Build and open it** (needs Node, and the demo from Task 5 running on minikube)

```bash
npm --prefix ui install
npm --prefix ui run build
python dashboard.py    # then open http://127.0.0.1:8080
```

- [ ] **Step 4: Press each button once**

| Button | Expected |
|---|---|
| Make Python busy | Python gets stuck in all three apps. The Python heartbeat's timer runs out and its worker is deleted. The Java and Rust heartbeats keep refilling theirs. |
| Freeze Python for too long | Python gets stuck in the app with the Rust heartbeat. Rust keeps the worker for 30 s, then lets it go. It is deleted after about 40 s. |
| Run the calculation | Three bars, then a second round with only Java and Rust. Rust's is the shortest in both. |
| Measure 50 apps | Four bars appear one by one, in about a minute. Rust's is the shortest. |

The two worker tests may first restart the apps to give them new workers, which takes some seconds.

- [ ] **Step 5: Commit**

```bash
git add .
git commit -m "feat: add demo web page"
```

---

### Task 7: README and presenter script

**Files:** Create `README.md`, `DEMO.md`

- [ ] **Step 1: Write the README.** Replace the results with your own from Task 5.

`README.md`

````markdown
# rust-heartbeat-worker-manager

A sample that keeps a Python app's important messages going, even while Python is stuck. It has five goals:

| Goal | What it shows | Where |
|---|---|---|
| 1. Keep the worker while Python is busy | Rust keeps working when Python can't | `demo.py` |
| 2. Free the worker when Python is stuck too long | Rust notices what Python can't | `demo.py` |
| 3. Build a Rust module, test it, and use it from Python | Rust fits into Python easily | `src/`, `example.py` |
| 4. Find the nearest driver | Rust's speed, compared with Python and Java | `demo.py` |
| 5. Run the heartbeats of 50 apps | Rust pays off with many apps, or when memory is tight | `scale.py` |

Rust is used in two ways here: **inside a Python app** (`src/`, the heartbeat and the nearest-driver
calculation) and as **its own server** (`rust-worker-manager/`).

**The story:** a Python app borrows a worker pod from a Worker Manager. The app must keep saying
"I still need it", or the manager deletes the worker. That way, a crashed app can't leave workers
behind. These messages are the **heartbeat**, and the time limit is called a **lease**.

But what if the app is alive and just busy? If one long call blocks Python, a heartbeat written in
Python goes silent, and a healthy worker is deleted. A heartbeat written in Rust keeps going.

New to leases? Run `renewal.py` first. It shows a lease being renewed, then running out.

## Architecture in detail

```text
 YOUR MAC
┌───────────────────────────────────────────────────────────────┐
│ Web page (React + dashboard.py) or terminal (demo.py):        │
│ starts the jobs and shows which workers survive               │
└───────┬─────────────────────┬─────────────────────┬───────────┘
        │                     │                     │
========│=====================│=====================│== MINIKUBE ==
        ▼                     ▼                     ▼
┌───────────────┐     ┌───────────────┐     ┌───────────────┐
│ Python app 1  │     │ Python app 2  │     │ Python app 3  │
│               │     │               │     │               │
│ FastAPI       │     │ FastAPI       │     │ FastAPI       │
│ ├ slow job    │     │ └ slow job    │     │ ├ slow job    │
│ └ Python      │     │ Java program  │     │ └ Rust        │
│   heartbeat   │     │ └ heartbeat   │     │   heartbeat   │
└───────┬───────┘     └───────┬───────┘     └───────┬───────┘
        │ (1) "start a worker for me"               │
        │ (2) "I still need it", every 3 seconds    │
        ▼                     ▼                     ▼
┌───────────────────────────────────────────────────────────────┐
│ Worker Manager, a Rust server: gives each worker a 10 s timer │
└───────┬─────────────────────┬─────────────────────┬───────────┘
        │ (3) starts each worker                    │
        │ (4) deletes it after 10 silent seconds    │
        ▼                     ▼                     ▼
┌───────────────┐     ┌───────────────┐     ┌───────────────┐
│ Worker for    │     │ Worker for    │     │ Worker for    │
│ app 1         │     │ app 2         │     │ app 3         │
└───────────────┘     └───────────────┘     └───────────────┘
```

All three are the same Python app. Only two things differ: the language of the heartbeat, and the
language of the nearest-driver calculation. It is always Python that gets stuck, never Java or Rust. All seven pods use the same image.

Everything is in **one repo**:

```text
rust-heartbeat-worker-manager/
├── src/                    RUST           module used inside Python: heartbeat, nearest driver
├── rust-worker-manager/    RUST           server that starts and deletes workers
├── app.py, slow_job.py     PYTHON         the FastAPI app
├── worker.py               PYTHON         stands in for a worker doing useful work
├── heartbeats/, dispatch/  PYTHON, JAVA   the versions we compare Rust with
├── example.py, renewal.py  PYTHON         small examples, no Kubernetes needed
├── demo.py, scale.py       PYTHON         the measurements
├── dashboard.py, ui/       PYTHON, REACT  the same demo as a web page
├── tests/                  PYTHON         tests; the Rust tests are inside the Rust files
└── Dockerfile, k8s.yaml                   one image, run on minikube
```

## The Rust code

There are two Rust projects in one workspace, about 500 lines in total, including the tests:

```text
rust-heartbeat-worker-manager/
├── Cargo.toml              the module's packages, and the workspace
├── src/                    THE MODULE: runs inside Python
│   ├── lib.rs              the heartbeat
│   └── dispatch.rs         the nearest-driver calculation
└── rust-worker-manager/    THE SERVER: runs in its own pod
    ├── Cargo.toml          the server's packages
    └── src/
        ├── main.rs         web requests, starting and deleting workers
        └── leases.rs       the timer of each worker
```

The stack:

| Tool or package | What it does here |
|---|---|
| Cargo | Downloads packages, builds and runs the tests |
| PyO3 | Lets Python use Rust functions and classes |
| maturin | Builds the module and installs it, like any Python package |
| Tokio | Runs timers and network calls without blocking |
| reqwest | Sends the heartbeat over HTTP |
| axum | The Worker Manager's web server |
| kube | Creates and deletes pods through the Kubernetes API |

The language features that do the work:

| Rust feature | Where | What it gives us |
|---|---|---|
| `#[pyclass]`, `#[pyfunction]` | `lib.rs`, `dispatch.rs` | A Rust struct or function becomes a Python class or function |
| `struct` and `impl` | `Heartbeat`, `Leases` | Data, and the functions that work on it |
| Ownership and `move` | `Heartbeat::new` | The thread owns what it uses, so memory is freed without a garbage collector |
| `Arc<Mutex<State>>` | `lib.rs` | Two threads share data, and can only reach it through the lock |
| `async`, `await`, `select!` | `renew_loop`, `Heartbeat::new` | Waits for the timer and network, and can be cancelled at any time |
| `Result`, `?` and `match` | `renew_loop`, `main.rs` | A failure is a value that the code has to deal with |
| `Option` | `max_stuck`, `pods` | "Nothing" is spelled out, so there are no null surprises |
| `Drop` | `Heartbeat` | The thread stops by itself when the object goes away |
| `#[test]` | `lib.rs`, `dispatch.rs`, `leases.rs` | Tests sit beside the code and stay out of the release build |

## Goal 1: keep the worker while Python is busy

```text
        App borrows a worker and sends heartbeats
                          │
                          ▼
        Slow job starts: Python is blocked for about 13 seconds
                          │
                          ▼
              Can the heartbeat still run?
              │                          │
     NO: Python thread          YES: Rust thread,
              │                 or a separate Java program
              ▼                          ▼
     Silent for 10 seconds      "I still need it" continues
              │                          │
              ▼                          ▼
     HEALTHY WORKER DELETED     WORKER KEPT
```

## Goal 2: free the worker when Python is stuck too long

```text
Python is stuck ──┬── up to 30 s ──► Rust keeps saying     ──► worker KEPT
                  │                  "I still need it"         (just busy)
                  │
                  └── past 30 s ───► Rust goes silent, and  ──► worker DELETED
                                     the 10 s timer runs out    (after about 40 s)
```

## Goal 3: build a Rust module, test it, and use it from Python

```text
┌─────────────┐   cargo test    ┌─────────────┐
│ Rust code   │ ──────────────► │ Rust tests  │
│ src/        │                 └─────────────┘
│             │ maturin develop ┌─────────────┐  import  ┌─────────────┐
│             │ ──────────────► │ Module      │ ───────► │ Python      │
└─────────────┘                 └─────────────┘          │ example.py  │
                                                         └─────────────┘
```

Java can be called from Python too, but it normally needs its own runtime, the JVM. You either run
a second program, as this sample does, or load a JVM into Python with a bridge such as JPype. Rust
needs no runtime: it compiles to a small library that Python imports directly.

## Goal 4: find the nearest driver

Each app finds the nearest driver for 2,000 orders in its own language:

```text
                  ┌──────────────────────────┐
              ┌─► │ FastAPI ──► Python       │  0.366 s
              │   ├──────────────────────────┤
Web page  ────┼─► │ FastAPI ──► Java         │  0.008 s
or demo.py    │   ├──────────────────────────┤
              └─► │ FastAPI ──► Rust         │  0.003 s
                  └──────────────────────────┘
```

Java and Rust are both tiny next to Python, so round 2 gives those two 100 times more orders:

```text
Java  │████████████████████  0.38 s
Rust  │██████████████        0.27 s
```

## Goal 5: when does Rust pay off?

One app can afford almost any heartbeat. But every app needs its own, so the cost multiplies.
This is the extra memory for the heartbeats of 50 apps:

```text
Survives a busy Python?
  no   Python thread               82 MB  ██
  yes  separate Python program    511 MB  ██████████
  yes  Java program             1,883 MB  ██████████████████████████████████████
  yes  Rust module                 33 MB  ▌
```

`demo.py` measures speed first, because the other two tests delete workers.

## Result 1: who keeps the worker?

When a Python app makes one long call that keeps Python's global lock (the GIL), a heartbeat
running in a Python thread can't run either. The worker is healthy, but it gets deleted.

| Heartbeat | Worker | Python was blocked for | Extra memory |
|---|---|---|---|
| python | LOST | 13 s | 0.1 MB |
| java | kept | 13 s | 57.8 MB |
| rust | kept | 13 s | 1.9 MB |

Rust keeps the worker like a separate Java process does, but inside the app and with about 2 MB
instead of 58 MB. Rust's figure leaves out the module's own code, about 1 MB, which the app had already
loaded for its calculation.

The Rust heartbeat also has a limit, `max_stuck`, set to 30 s here. It regularly asks Python for a
turn. In a second test Python was stuck past the limit, so Rust stopped renewing and the worker
was deleted after 37 s. An idle app still gives Rust its turn, so it isn't affected.

These are from one run on an Apple Silicon Mac, with a 10 s lease and small-footprint JVM settings
for the Java heartbeat.

## Result 2: speed

A delivery app has 2,000 orders and 5,000 drivers. Which driver is nearest to each order? Every
order is checked against every driver, so that is 10 million distance checks.

| Language | Time | Total distance |
|---|---|---|
| python | 0.366 s | 153,624 blocks |
| java | 0.008 s | 153,624 blocks |
| rust | 0.003 s | 153,624 blocks |

Rust is about 140 times faster than plain Python here. That run is too short to judge Java fairly,
so round 2 has 200,000 orders, without Python:

| Language | Time | Total distance |
|---|---|---|
| java | 0.378 s | 15,340,440 blocks |
| rust | 0.266 s | 15,340,440 blocks |

Here Rust is about 1.4 times faster than Java. Java's times leave out starting the JVM.

This is one calculation. In another one, Java may be just as fast. A compiled Python package such as NumPy could narrow Python's gap. A real
delivery app would also use a smarter search than checking every driver.

## Result 3: memory with many apps

`scale.py` starts 50 small Python apps, gives each one a heartbeat, and measures the memory of all
processes. The table shows what the heartbeats add. Memory that processes share is counted once.

| Heartbeat | Total | Per app |
|---|---|---|
| Python thread | 82 MB | 1.6 MB |
| separate Python program | 511 MB | 10.2 MB |
| Java program | 1,883 MB | 37.7 MB |
| Rust module | 33 MB | 0.7 MB |

A Python thread is cheap too, but it is the one that goes silent. Of the three that keep working,
Rust needs far less memory. For a single app, a separate Python program is often good enough:
**Rust pays off when you run many apps, or when memory is tight.**

The numbers per app differ from Result 1. Java and Rust are lower here, because Result 1 counts shared
memory in full. The Python thread is higher here, because the app in Result 1 had already used
Python's web library to borrow its worker.

## Result 4: the Worker Manager in Rust

The Worker Manager is a normal web server that starts and deletes pods through the Kubernetes API.
It would work in Python too. It mostly waits for messages, so this isn't about speed, and there is
only one manager, so memory matters little. Rust gives a server that ships as one file and needs no
Python, at the cost of more code and slower builds. The timer rules are in
`rust-worker-manager/src/leases.rs`.

## Use it

    from rust_heartbeat import Heartbeat, nearest_drivers

    print(nearest_drivers(orders=2_000, drivers=5_000))

    with Heartbeat("http://worker-manager:9000", ticket="my-worker", ttl=30, max_stuck=300) as heartbeat:
        do_long_work()
        print(heartbeat.healthy, heartbeat.renewals, heartbeat.last_error)

## Does this happen in practice?

Yes, though this project doesn't show how often. A team using Ray Serve
[reported](https://discuss.ray.io/t/ray-actor-remote-call-blocks-forever/6820) (post 11) that
workers running long computations were killed for failing health checks, because a Python
extension didn't release the GIL. That was a health check rather than a lease, and they fixed it
by releasing the GIL.

A separate process also solves it, but not always easily: Celery's workers
[can't start `multiprocessing` children](https://github.com/celery/celery/issues/4551), although
plain `subprocess` works.

The job here is a naive email regex given bad input. It is small, but it is a real call that
keeps the GIL until it finishes.

## Can't Python do this itself?

Yes, in some setups. This is what happens when a job blocks Python for longer than the lease:

| Heartbeat | Lease kept? | Catch |
|---|---|---|
| Python thread, normal Python | No | |
| Python thread, free-threaded Python | Yes | Needs that special build, and packages that support it |
| Separate Python program | Yes | One more program to run and more memory, see Result 3 |
| Rust, inside the app | Yes | Some Rust to build and maintain |

## When not to use Rust

- The app mostly waits for a network or database. Rust won't make that faster.
- You can fix the slow call or release the GIL. Do that first.
- No single call lasts as long as the lease. A Python thread is simpler and works.
- A longer lease is acceptable. The cost is noticing dead apps later.
- You run only a few apps and have memory to spare. A separate Python program is simpler.
- You run a free-threaded Python build. A Python heartbeat thread works there.
- The app is written in Java. Use a `ScheduledExecutorService`.

`max_stuck` only notices Python code that never lets other threads run. A job that loops forever
in ordinary Python, or waits forever on a network, still looks alive. Those need a progress check.

## Run it

Needs the latest stable Rust (`rustup update stable`), Python 3.11+, JDK 21, Docker and minikube.

    python3 -m venv .venv && source .venv/bin/activate
    pip install maturin && maturin develop --release --extras dev
    cargo test --workspace    # the Rust tests, for the module and the Worker Manager
    pytest                    # the Python tests, which call the Rust module
    python renewal.py         # watch a lease being renewed, then running out
    python example.py         # smallest example of calling the Rust module from Python

    minikube start --driver=docker
    docker build --pull -t rust-heartbeat-demo:1 .
    docker run --rm rust-heartbeat-demo:1 python scale.py

    kubectl --context minikube delete namespace heartbeat-demo --ignore-not-found
    minikube image rm rust-heartbeat-demo:1    # minikube would keep using an older copy
    minikube image load rust-heartbeat-demo:1
    kubectl --context minikube apply -f k8s.yaml
    python demo.py

To show the demo in a browser instead (needs Node):

    npm --prefix ui install && npm --prefix ui run build
    python dashboard.py    # then open http://127.0.0.1:8080

Presenting it? `DEMO.md` has a script to follow.
````

- [ ] **Step 2: Write the presenter script**

`DEMO.md`

````markdown
# Presenter script

Title: **Small Rust, Big Impact: Keeps going. Runs fast. Stays light.**

About 10 minutes, plus questions: first the Rust project (4 minutes), then the live demo (6 minutes).
**Show** is what to have on screen, **Do** is what you press or run, and **Say** is what you can tell
the audience.

## Before the meetup

Do this at home, because the first build downloads a lot. The demo itself needs no internet.

1. Follow "Run it" in `README.md` until the page opens at http://127.0.0.1:8080.
2. Press all four buttons once, and run `cargo test --workspace` once, to check that everything works.
3. Take screenshots of the results, in case something fails on the day.

## Just before you start

1. Plug in the laptop, start Docker, and close heavy programs. They would distort the speed results.
2. Run these commands:

       minikube start
       kubectl --context minikube -n heartbeat-demo rollout restart deployment/python deployment/java deployment/rust
       kubectl --context minikube -n heartbeat-demo rollout status deployment --timeout=120s
       source .venv/bin/activate && python dashboard.py

   The restart gives every app a new worker. Without it, the last practice run can leave Rust's row
   saying "Worker deleted".

3. Open http://127.0.0.1:8080 in full screen, and check that all three rows are green. The page
   fits a 1920 x 1080 projector. On a smaller one, zoom out in the browser.
4. Open `README.md` (as a preview), `src/dispatch.rs`, `src/lib.rs` and `example.py` in your editor, with
   large text. Open a second terminal in the project folder and run
   `source .venv/bin/activate` there too.

## 1. The Rust project (1 minute)

**Show:** the web page.

**Say:** "Small Rust, big impact. It keeps going, it runs fast, and it stays light. You'll see all three
live, but first, let's look at the Rust."

**Show:** the section "The Rust code" in `README.md`, starting with the folders.

**Say:** "This is a Python app with two small pieces of Rust, about 500 lines including the tests. The
first is a module that runs *inside* Python. It sends a heartbeat and does one heavy calculation. The
second is a normal server, which starts and deletes pods."

**Do:** scroll to the stack.

**Say:** "Cargo builds and tests everything. PyO3 connects Rust to Python, and maturin installs the
result like any Python package. Tokio does the waiting, reqwest sends the heartbeat, axum is the web
server, and kube talks to Kubernetes."

## 2. The Rust language, in four stops (3 minutes)

**Stop 1. Show:** `src/dispatch.rs`, the function `nearest_drivers`.

**Say:** "This is a normal Rust function. The line `#[pyfunction]` makes it callable from Python.
`py.detach` lets go of Python's lock, so other Python threads can run during the calculation."

**Stop 2. Show:** `src/lib.rs`, the function `new` in `Heartbeat`, from `Arc::new` to the end.

**Say:** "Here we start a real thread. `move` hands it the data it needs, so it's always clear who owns
what, and Rust needs no garbage collector. Python and the thread share one piece of data: `Arc` does
the sharing, `Mutex` is the lock. If I forget the lock, this doesn't compile. `select!` waits for two
things, the heartbeat loop or a stop signal, and ends when either one finishes."

**Stop 3. Show:** the function `renew_loop` in the same file, at `match result`.

**Say:** "Rust has no exceptions. A request returns a `Result`, either `Ok` or `Err`, and `match`
handles both. If I leave one out, it doesn't compile. That matters for code that must never stop."

**Stop 4. Do:** run `cargo test --workspace`.

**Say:** "The tests sit in the same files as the code, and need no extra framework. There are five, for
the module and the server." Then show `example.py`: "And in Python, it's just an import."

## 3. The problem (1 minute)

**Show:** the web page.

**Say:** "This is a normal Python app. It has borrowed a worker, a pod that does a long job for it. To
keep the worker, the app has to keep saying 'I still need it'. That message is called a heartbeat.
If it stops for 10 seconds, the worker is deleted, so a crashed app can't leave workers behind."

**Say:** "But what if the app hasn't crashed, and Python is just busy?"

## 4. Python gets stuck (1 minute)

**Do:** press **Make Python busy**. New workers may take some seconds to start.

**Say, while the bars move:** "The same Python app runs three times. Only the heartbeat differs:
Python, Java or Rust. Python is now stuck in all three. Watch the top bar."

**Wait for:** the Python row to say "Worker deleted".

**Say:** "That worker was healthy. We lost it because the heartbeat was stuck behind the same lock as
the job. The Java one survives as a separate program. The Rust one survives *inside* the Python app."

## 5. Optional: stuck for too long (1 minute)

**Do:** press **Freeze Python for too long**. It takes about 45 seconds.

**Say:** "Should Rust protect a frozen app forever? No. It checks whether Python still responds. After
30 seconds it stops asking, and the worker is freed."

## 6. Speed (1 minute)

**Do:** press **Run the calculation**. It takes about 10 to 20 seconds.

**Say:** "A delivery app looks for the nearest driver for 2,000 orders. That is 10 million distance
checks, with the same steps and the same answer in each language."

**Say, when the second round appears:** "Java and Rust both look tiny next to Python, so here they get
100 times more orders. Rust is still ahead, but Java is close, and in another calculation it
could be just as fast."

## 7. Memory (1 to 2 minutes)

**Do:** press **Measure 50 apps**. It takes about a minute, so keep talking.

**Say, while waiting:** "Any of these is fine for one app. But every app needs its own heartbeat, so
what happens with 50? The Python thread is cheap, but it is the one that goes silent. The other
three keep working, so compare those."

**Say, at the end:** "Rust needs a small fraction of the others, because it adds no second program."

## 8. Close (30 seconds)

**Do:** press **Make Python busy** once more, and talk while it runs. The page then ends with Rust
keeping its worker.

**Say:** "That was small Rust, big impact. It kept going, it ran fast, and it stayed light. You don't have
to rewrite your app. Keep Python, and add Rust where it counts."

## Questions you may get

| Question | Short answer |
|---|---|
| Can't Python do this itself? | Yes: with a separate process, or the free-threaded build if your packages support it. Rust does it inside a normal Python app, with less memory. |
| Is Rust always faster than Java? | No. It was here, but it depends on the calculation. |
| Would NumPy be faster than plain Python? | Very likely. It would narrow the gap. |
| Is the slow job real? | It is a real, badly written regular expression given bad input. It isn't a sleep. |
| Is Rust hard to learn? | Ownership takes getting used to. A small module like this one is a good way to start. |
| Is there any `unsafe` code? | None in our own code. Packages such as PyO3 use it inside. |
| Does Rust keep going if the app crashes? | No, it stops with the app. That is right: the worker should then be freed. |
| When should I not use Rust? | When the app mostly waits for a network or database, or when you can simply fix the slow call. |

## If something goes wrong

| Problem | Do this |
|---|---|
| The page says "Waiting for dashboard.py" | Start `python dashboard.py` again |
| The rows say "No connection" | The page can't reach minikube. Wait a moment, or run `minikube start` again |
| All three rows say "Worker deleted" | Press **Make Python busy**. It gives every app a new worker |
| "Something went wrong" appears | Press the button again. The details are in the terminal |
| Python keeps its worker | The laptop is too fast for the job: raise `JOB_LENGTH` in `demo.py` by 1, then restart `dashboard.py` |
| Nothing works | Show your screenshots, or run `python example.py`. It needs no Kubernetes |
````

- [ ] **Step 3: Commit**

```bash
git add README.md DEMO.md
git commit -m "docs: add README and presenter script"
```

---

### Task 8: Check everything once more

- [ ] **Step 1: Run every check**

```bash
cargo test --workspace    # expected: 3 passed, then 2 passed
pytest                    # expected: 13 passed
python renewal.py         # expected: the lease is renewed, then expires
python example.py         # expected: "Lease still valid: True"
docker run --rm rust-heartbeat-demo:1 python scale.py    # expected: Rust uses the least of those that survive
python demo.py            # expected: exit code 0, with the results from Task 5
git status --short        # expected: no output
```

- [ ] **Step 2: Leave the demo running**

Don't delete the pods or stop minikube. `demo.py` ends by letting Rust's worker go, so give every app a
new worker first. Then start the web page and leave it open, with all three rows green:

```bash
kubectl --context minikube -n heartbeat-demo rollout restart deployment/python deployment/java deployment/rust
kubectl --context minikube -n heartbeat-demo rollout status deployment --timeout=120s
python dashboard.py    # then open http://127.0.0.1:8080
```

To shut everything down later, press Ctrl+C in that terminal, then run:

```bash
kubectl --context minikube delete namespace heartbeat-demo
minikube stop
```
