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
