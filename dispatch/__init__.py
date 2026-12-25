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
