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
