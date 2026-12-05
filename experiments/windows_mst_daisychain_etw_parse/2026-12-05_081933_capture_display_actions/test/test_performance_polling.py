"""Measure polling latency and cadence independently of a display action."""

import argparse
import json
import statistics
from contextlib import nullcontext
from time import sleep

from src import etw, layout, polling
from src.main import positive_seconds
from src.utils import load_config, require_admin, write_json


def distribution(values):
    if not values:
        return None
    values = sorted(value / 1_000_000 for value in values)
    return {
        "median_ms": statistics.median(values),
        "p95_ms": values[(95 * len(values) - 1) // 100],
        "max_ms": values[-1],
    }


def summarize(path, error):
    if not path.is_file():
        return {"samples": 0, "worker_error": error or "No poll samples written."}
    # The worker flushes each complete JSON record.
    with path.open(encoding="utf-8") as stream:
        rows = [json.loads(line) for line in stream if line.endswith("\n")]
    samples = [row["sample"] for row in rows if "sample" in row]
    starts = [row["start"]["monotonic_ns"] for row in rows]
    return {
        "polls": len(rows),
        "samples": len(samples),
        "errors": len(rows) - len(samples),
        "worker_error": error,
        "call_latency": distribution([row["duration_ns"] for row in rows]),
        "sample_spacing": distribution([right - left for left, right in zip(starts, starts[1:])]),
        "missed_deadlines": sum(row["missed_deadlines"] for row in rows),
        "observed_value_changes": sum(left != right for left, right in zip(samples, samples[1:])),
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seconds", type=positive_seconds, default=3)
    parser.add_argument("--without-etw", action="store_true")
    args = parser.parse_args(argv)
    if not args.without_etw:
        try:
            require_admin()
        except PermissionError as error:
            parser.exit(1, f"{error}\n")
    settings = load_config()
    run = layout.create_run(layout.TEST_OUTPUT, "polling_benchmark")
    print(run, flush=True)
    both = tuple(polling.SOURCES)
    cases = [(source, (source,), False) for source in both] + [("both", both, False)]
    if not args.without_etw:
        cases.append(("both_etw", both, True))
    results = {}
    for interval in (50, 100):
        for label, sources, with_etw in cases:
            output = run / f"{interval}ms_{label}"
            output.mkdir()
            status = {}
            try:
                with etw.recording(output, settings["etw"]) if with_etw else nullcontext():
                    with polling.workers(output, dict.fromkeys(sources, interval)) as status:
                        sleep(args.seconds)
            except Exception as error:
                status["case"] = str(error)
            results[output.name] = {
                "interval_ms": interval,
                "case_error": status.get("case"),
                "sources": {
                    source: summarize(output / f"{source}.jsonl", status.get(source))
                    for source in sources
                },
            }
            write_json(run / "benchmark.json", {"seconds": args.seconds, "cases": results})
    return int(any(
        result["case_error"] or any(
            source["worker_error"] or not source["samples"] or source.get("errors")
            for source in result["sources"].values()
        )
        for result in results.values()
    ))


if __name__ == "__main__":
    raise SystemExit(main())
