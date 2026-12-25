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
