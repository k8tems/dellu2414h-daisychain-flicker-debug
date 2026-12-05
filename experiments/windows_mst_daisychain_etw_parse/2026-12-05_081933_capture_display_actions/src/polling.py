"""Run independent blocking pollers against a monotonic schedule."""

import json
from contextlib import contextmanager, nullcontext
from threading import Event, Lock, Thread
from time import perf_counter_ns

from . import display_state, nvidia
from .utils import stamp

SOURCES = {
    "display_state": lambda: nullcontext(display_state.snapshot),
    "nvidia": lambda: nvidia_snapshot(),
}
SOURCE_LOCKS = {source: Lock() for source in SOURCES}


@contextmanager
def nvidia_snapshot():
    with nvidia.sampler() as instance:
        yield instance.snapshot


def poll(output, source, interval_ms, stop, status):
    lock = SOURCE_LOCKS[source]
    if not lock.acquire(blocking=False):
        status[source] = "An earlier poll worker is still active."
        return
    interval = int(interval_ms * 1_000_000)
    try:
        with output.open("w", encoding="utf-8") as stream, SOURCES[source]() as read:
            deadline = perf_counter_ns()
            while not stop.is_set():
                if stop.wait(max(0, deadline - perf_counter_ns()) / 1_000_000_000):
                    break
                started = stamp()
                try:
                    result = {"sample": read()}
                except Exception as error:
                    result = {"error": str(error)}
                end = stamp()
                deadline_next = deadline + interval
                skipped = max(0, (end["monotonic_ns"] - deadline_next) // interval + 1)
                row = {
                    "scheduled_ns": deadline, "start": started, "end": end,
                    "duration_ns": end["monotonic_ns"] - started["monotonic_ns"],
                    "missed_deadlines": skipped, **result,
                }
                stream.write(json.dumps(row, ensure_ascii=False) + "\n")
                stream.flush()
                deadline = deadline_next + skipped * interval
    except Exception as error:
        status[source] = str(error)
    finally:
        lock.release()


@contextmanager
def workers(directory, intervals, join_seconds=2):
    stop = Event()
    status = {}
    threads = {}
    try:
        for source, interval in intervals.items():
            if interval <= 0:
                raise ValueError(f"{source}: polling interval must be positive.")
            thread = Thread(
                target=poll,
                args=(directory / f"{source}.jsonl", source, interval, stop, status),
                name=source, daemon=True,
            )
            thread.start()
            threads[source] = thread
        yield status
    finally:
        stop.set()
        for source, thread in threads.items():
            thread.join(timeout=join_seconds)
            if thread.is_alive():
                status[source] = "Poll call still blocked at shutdown."
