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
