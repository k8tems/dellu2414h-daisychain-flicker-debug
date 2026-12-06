"""Python wrapper interface for Sysinternals Process Monitor (Procmon).

ProcmonCapture records one native PML per startup stage and exports the
completed traces together as CSV. An elevated helper controls Procmon
while the caller keeps its existing privileges.
"""

from contextlib import contextmanager
import json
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


def _launch_helper(executable, control, *operation):
    script = Path(__file__).with_name("procmon_helper.ps1").resolve()
    powershell = Path(os.environ["SystemRoot"]) / "System32/WindowsPowerShell/v1.0/powershell.exe"
    arguments = subprocess.list2cmdline([
        "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(script),
        "-Procmon", str(executable), "-Control", str(control), *operation,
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


def _finish_helper(launcher, control, timeout):
    try:
        _, stderr = launcher.communicate(timeout=timeout)
    except subprocess.TimeoutExpired as error:
        launcher.kill()
        launcher.communicate()
        raise RuntimeError("Timed out waiting for the Procmon helper.") from error

    if launcher.returncode:
        error_file = control / "error"
        if error_file.exists():
            raise RuntimeError(error_file.read_text(encoding="utf-8").strip())
        detail = stderr.decode(errors="replace").strip()
        raise RuntimeError(f"Procmon helper exited with code {launcher.returncode}. {detail}".strip())


class ProcmonCapture:
    """Capture calls separately within a single experiment run directory."""

    def __init__(self, pml_root, executable):
        self.pml_root = pml_root.resolve()
        self.executable = executable.resolve()
        self.completed = []

    @contextmanager
    def capture(self, stage_name):
        """Start Procmon before the call and flush this stage's PML on exit."""
        stage_dir = self.pml_root / stage_name
        stage_dir.mkdir()
        destination = stage_dir / f"{stage_name}.pml"
        with TemporaryDirectory(prefix=".procmon-", dir=stage_dir) as directory:
            control = Path(directory)
            _write_pid_filter(control / "probe.pmc", os.getpid())
            with _launch_helper(
                self.executable, control, "-Destination", str(destination),
                "-ParentProcessId", str(os.getpid()),
            ) as launcher:
                ready = False
                try:
                    _wait_for_ready(launcher, control)
                    ready = True
                    yield
                finally:
                    (control / "stop").touch()
                    _finish_helper(launcher, control, timeout=65)
                    if ready:
                        with destination.open("rb") as stream:
                            if stream.read(4) != b"PML_":
                                raise RuntimeError(f"Procmon did not produce a native PML at {destination}.")
                        self.completed.append(destination)

    def export_csv(self):
        """Export the closed stage PMLs after the Widevine probe finishes."""
        if not self.completed:
            return
        with TemporaryDirectory(prefix=".procmon-export-", dir=self.pml_root) as directory:
            control = Path(directory)
            (control / "captures.json").write_text(
                json.dumps([str(path) for path in self.completed]), encoding="ascii"
            )
            with _launch_helper(self.executable, control, "-ExportCsv") as launcher:
                _finish_helper(launcher, control, timeout=90 + 95 * len(self.completed))
