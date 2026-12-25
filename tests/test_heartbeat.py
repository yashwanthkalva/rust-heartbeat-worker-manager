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
