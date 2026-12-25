"""Stands in for a worker that does useful work for hours: python worker.py"""
import itertools
import time

for item in itertools.count(1):
    print(f"processed item {item}", flush=True)
    time.sleep(1)
