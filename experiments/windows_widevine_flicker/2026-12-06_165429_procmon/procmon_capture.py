"""Python wrapper interface for Sysinternals Process Monitor (Procmon).

Use capture() to record the calling process's events in a native PML file
and optionally export them to CSV or XML. An elevated helper controls
Procmon while the caller keeps its existing privileges.
"""

from contextlib import contextmanager
import os
from pathlib import Path
import struct
import subprocess
from tempfile import TemporaryDirectory
import time


def _config_record(name, value):
    name_bytes = (name + "\0").encode("utf-16-le")
    header_size = 16
    value_offset = header_size + len(name_bytes)
    return struct.pack("<4I", value_offset + len(value), header_size,
                       value_offset, len(value)) + name_bytes + value


def _write_pid_filter(path, pid):
    # PMC layout: github.com/eronnen/procmon-parser/blob/main/docs/PMC%20Format.md
    pid_column, is_relation, include = 40054, 0, 1
    value = f"{pid}\0".encode("utf-16-le")
    rules = (
        struct.pack("<BI", 1, 1)
        + struct.pack("<IIBI", pid_column, is_relation, include, len(value))
        + value
        + struct.pack("<II", pid, 0)
    )
    path.write_bytes(
        _config_record("FilterRules", rules)
        + _config_record("DestructiveFilter", struct.pack("<I", 1))
    )


def _quote(value):
    return "'" + str(value).replace("'", "''") + "'"


def _launch_helper(executable, destination, control, export_format):
    script = Path(__file__).with_name("procmon_helper.ps1").resolve()
    powershell = Path(os.environ["SystemRoot"]) / "System32/WindowsPowerShell/v1.0/powershell.exe"
    arguments = subprocess.list2cmdline([
        "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(script),
        "-Procmon", str(executable), "-Destination", str(destination),
        "-Control", str(control), "-ParentProcessId", str(os.getpid()),
        "-ExportFormat", export_format,
    ])
    command = (
        "$ErrorActionPreference = 'Stop'; "
        f"$helper = Start-Process -FilePath {_quote(powershell)} "
        f"-ArgumentList {_quote(arguments)} -Verb RunAs -WindowStyle Hidden -PassThru -Wait; "
        "exit $helper.ExitCode"
    )
    return subprocess.Popen(
        [str(powershell), "-NoProfile", "-NonInteractive", "-Command", command],
        stdout=subprocess.DEVNULL, stderr=subprocess.PIPE,
        creationflags=subprocess.CREATE_NO_WINDOW,
    )


def _wait_for_ready(launcher, control):
    deadline = time.monotonic() + 90
    while not (control / "ready").exists():
        if launcher.poll() is not None:
            raise RuntimeError("Procmon helper exited before the capture was ready.")
        if time.monotonic() >= deadline:
            raise RuntimeError("Timed out waiting for UAC approval or Procmon readiness.")
        time.sleep(0.05)


@contextmanager
def capture(destination, *, executable, export_format="none"):
    """Yield once Procmon is ready, then stop and optionally export its PML."""
    if export_format not in {"none", "csv", "xml"}:
        raise ValueError(f"Unsupported Procmon export format: {export_format}")
    destination = destination.resolve()
    executable = executable.resolve()
    if destination.exists():
        raise FileExistsError(f"Capture destination already exists: {destination}")
    if export_format != "none" and destination.with_suffix(f".{export_format}").exists():
        raise FileExistsError(f"{export_format.upper()} export already exists for {destination}")

    with TemporaryDirectory(prefix=".procmon-", dir=destination.parent) as directory:
        control = Path(directory)
        _write_pid_filter(control / "probe.pmc", os.getpid())
        with _launch_helper(executable, destination, control, export_format) as launcher:
            try:
                _wait_for_ready(launcher, control)
                yield
            finally:
                (control / "stop").touch()
                try:
                    _, stderr = launcher.communicate(timeout=65 if export_format == "none" else 155)
                except subprocess.TimeoutExpired as error:
                    launcher.kill()
                    launcher.communicate()
                    raise RuntimeError("Timed out waiting for Procmon to finish capture or export.") from error

                error_file = control / "error"
                if launcher.returncode and error_file.exists():
                    raise RuntimeError(error_file.read_text(encoding="utf-8").strip())
                if launcher.returncode:
                    detail = stderr.decode(errors="replace").strip()
                    raise RuntimeError(
                        f"Procmon helper exited with code {launcher.returncode}. {detail}".strip()
                    )

    with destination.open("rb") as stream:
        if stream.read(4) != b"PML_":
            raise RuntimeError(f"Procmon did not produce a native PML at {destination}.")
