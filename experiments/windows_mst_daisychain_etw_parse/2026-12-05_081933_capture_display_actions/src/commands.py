"""Build argument vectors for independently testable Windows commands."""


def start_etw(session, output, providers, settings):
    return [
        "logman", "create", "trace", session, "-ets", "-o", str(output),
        "-pf", str(providers), "-f", "bin", "-ct", "perf",
        "-bs", str(settings["buffer_kib"]), "-nb",
        str(settings["min_buffers"]), str(settings["max_buffers"]),
    ]


def stop_etw(session):
    return ["logman", "stop", session, "-ets"]


def query_etw(session):
    return ["logman", "query", session, "-ets"]


def export_event_log(channel, output, start, end):
    query = (
        "*[System[TimeCreated"
        f"[@SystemTime >= '{start.isoformat(timespec='milliseconds').replace('+00:00', 'Z')}' "
        f"and @SystemTime <= '{end.isoformat(timespec='milliseconds').replace('+00:00', 'Z')}']]]"
    )
    return ["wevtutil", "epl", channel, str(output), f"/q:{query}", "/ow:false"]


def count_event_log(path):
    return ["wevtutil", "qe", str(path), "/lf:true", "/f:xml", "/e:Events"]


def trace_xml(trace, output, summary):
    return ["tracerpt", str(trace), "-o", str(output), "-of", "XML", "-summary", str(summary), "-y"]
