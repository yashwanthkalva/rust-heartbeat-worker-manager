import re


def slow_job(length):
    """Check an email address with a naive regex. Bad input makes it take exponential time.

    It is one call into Python's C regex engine, which keeps the GIL until it returns.
    Each extra character roughly doubles the time.
    """
    return re.match(r"^([a-zA-Z0-9]+\.?)+@example\.com$", "a" * length + "!")
