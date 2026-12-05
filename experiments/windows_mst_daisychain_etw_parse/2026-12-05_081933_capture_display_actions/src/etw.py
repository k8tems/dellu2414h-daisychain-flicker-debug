"""Capture raw ETL and export timestamp-filtered Windows Event Logs."""

from contextlib import contextmanager
from subprocess import TimeoutExpired
from uuid import uuid4
from xml.etree import ElementTree

from . import commands
from .utils import run_command, stamp, write_json

EVENT_LOG_CHANNELS = (
    "System",
    "Application",
    "Microsoft-Windows-DxgKrnl-Admin",
    "Microsoft-Windows-DxgKrnl-Operational",
)


@contextmanager
def recording(output, settings, runner=run_command):
    session = f"U2414H_{uuid4().hex}"
    providers = output / "providers.txt"
    providers.write_text(
        "".join(
            f"{name} {settings['keyword_mask']} {settings['level']}\n"
            for name in settings["providers"]
        ),
        encoding="ascii",
    )
    trace = output / "graphics.etl"
    status = {"session": session, "start_requested": stamp(), "errors": []}
    started = False
    try:
        runner(commands.start_etw(session, trace, providers, settings))
        started = True
        status["started"] = stamp()
        yield
    except BaseException as error:
        status["errors"].append(str(error) or type(error).__name__)
        raise
    finally:
        try:
            if started:
                try:
                    (output / "etw_session.txt").write_text(
                        runner(commands.query_etw(session)), encoding="utf-8"
                    )
                except (RuntimeError, OSError, TimeoutExpired) as error:
                    status["errors"].append(f"Session query: {error}")
                finally:
                    runner(commands.stop_etw(session))
                status["stopped"] = stamp()
                # Some logman configurations add a numeric suffix to the filename.
                if not trace.exists():
                    alternate = list(output.glob("graphics_*.etl"))
                    if len(alternate) == 1:
                        alternate[0].rename(trace)
                if not trace.is_file() or not trace.stat().st_size:
                    raise RuntimeError("ETW stopped without producing a nonempty graphics.etl.")
        except Exception as error:
            status["errors"].append(f"Finalization: {error}")
            raise
        finally:
            status["etl_bytes"] = trace.stat().st_size if trace.is_file() else None
            write_json(output / "etw_status.json", status)


def export_event_logs(output, start, end, runner=run_command):
    output.mkdir(parents=True, exist_ok=True)
    status = {"start_utc": start.isoformat(), "end_utc": end.isoformat(), "channels": {}}
    for channel in EVENT_LOG_CHANNELS:
        path = output / f"{channel}.evtx"
        try:
            runner(commands.export_event_log(channel, path, start, end))
            xml = runner(commands.count_event_log(path)).strip()
            records = sum(
                event.tag.rsplit("}", 1)[-1] == "Event"
                for event in ElementTree.fromstring(xml)
            ) if xml else 0
            status["channels"][channel] = {"records": records}
        except Exception as error:
            status["channels"][channel] = {"error": str(error), "file_saved": path.is_file()}
    write_json(output / "status.json", status)
    return status
