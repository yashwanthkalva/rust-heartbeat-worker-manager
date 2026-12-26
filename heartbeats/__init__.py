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
