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
