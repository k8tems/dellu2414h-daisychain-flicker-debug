"""Capture fixed DP 1.2 phases for one declared DP Out cable state."""

from __future__ import annotations

import argparse
import configparser
import json
import shlex
import shutil
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path
from typing import IO

from collection_commands import collect_command_outputs
from common import DEFAULT_CONFIG, EXPERIMENT_DIR, Settings, load_settings


_CONTINUOUS_LOG_COMMANDS = {
    "kernel-live": "exec sudo -n journalctl -kf -n 0 -o short-monotonic",
    "drm-udev": (
        "exec sudo -n udevadm monitor --kernel --property --subsystem-match=drm"
    ),
}
_LOGGER_STARTUP_SECONDS = 1.0
_LOGGER_STOP_SECONDS = 5.0
_DP_OUT_STATES = ("connected", "disconnected")
_PHASES = (
    (
        "enable_dp12",
        "Enable DP 1.2 on the first U2414H using its on-screen display, then "
        "wait until the attempted topology change has visibly completed.",
    ),
    (
        "disable_dp12_hidden",
        "Disable DP 1.2 on the first U2414H using the hidden method, then wait "
        "until the attempted topology change has visibly completed.",
    ),
)


def write_json(path: Path, value: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(value, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )


def now() -> str:
    return datetime.now().astimezone().isoformat(timespec="microseconds")


def capture_snapshot(settings: Settings, path: Path) -> None:
    print(f"Collecting {path.parent.name}/{path.stem} state...")
    write_json(path, collect_command_outputs(settings))


class ContinuousPhaseLogs:
    """Stream remote kernel and DRM-udev events into one local block directory."""

    def __init__(self, settings: Settings, block_dir: Path) -> None:
        self.settings = settings
        self.block_dir = block_dir
        self.processes: list[subprocess.Popen[bytes]] = []
        self.streams: list[IO[bytes]] = []
        self.timing: dict[str, object] = {
            "schema_version": 1,
            "target_host_alias": settings.host_alias,
            "commands": _CONTINUOUS_LOG_COMMANDS,
        }

    def start(self) -> None:
        self.block_dir.mkdir(parents=True, exist_ok=True)
        self.timing["logging_started_at"] = now()
        try:
            for name, remote_command in _CONTINUOUS_LOG_COMMANDS.items():
                stdout = (self.block_dir / f"{name}.log").open("wb")
                stderr = (self.block_dir / f"{name}.stderr.log").open("wb")
                self.streams.extend((stdout, stderr))
                process = subprocess.Popen(
                    ["ssh", "-T", self.settings.host_alias, remote_command],
                    stdin=subprocess.DEVNULL,
                    stdout=stdout,
                    stderr=stderr,
                )
                self.processes.append(process)

            time.sleep(_LOGGER_STARTUP_SECONDS)
            failed = [
                process.returncode
                for process in self.processes
                if process.poll() is not None
            ]
            if failed:
                raise RuntimeError(
                    "A continuous remote logger exited during startup; inspect "
                    f"the stderr logs in {self.block_dir} (return codes: {failed})"
                )
        except BaseException:
            self.stop()
            raise

    def record_operator_confirmation(self) -> None:
        self.timing["operator_confirmed_at"] = now()

    def stop(self) -> None:
        if "logging_stopped_at" in self.timing:
            return
        for process in self.processes:
            if process.poll() is None:
                process.terminate()
        for process in self.processes:
            if process.poll() is not None:
                continue
            try:
                process.wait(timeout=_LOGGER_STOP_SECONDS)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait()
        self.timing["logger_returncodes"] = [
            process.returncode for process in self.processes
        ]
        self.timing["logging_stopped_at"] = now()
        for stream in self.streams:
            stream.close()
        write_json(self.block_dir / "continuous_logging.json", self.timing)


def require_ssh() -> None:
    if shutil.which("ssh") is None:
        raise RuntimeError("Required local program not found: ssh")


def read_drm_debug(settings: Settings) -> str:
    result = subprocess.run(
        ["ssh", settings.host_alias, "sudo -n cat /sys/module/drm/parameters/debug"],
        check=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        capture_output=True,
        timeout=settings.command_timeout_seconds,
    )
    value = result.stdout.strip()
    if not value:
        raise RuntimeError("Remote drm.debug value was empty")
    return value


def write_drm_debug(settings: Settings, value: str) -> None:
    command = (
        f"printf '%s\\n' {shlex.quote(value)} | "
        "sudo -n tee /sys/module/drm/parameters/debug >/dev/null"
    )
    subprocess.run(
        ["ssh", settings.host_alias, f"bash -lc {shlex.quote(command)}"],
        check=True,
        timeout=settings.command_timeout_seconds,
    )


def capture_phase(
    settings: Settings,
    phase: str,
    instruction: str,
    phase_dir: Path,
) -> None:
    capture_snapshot(settings, phase_dir / "start.json")
    logger = ContinuousPhaseLogs(settings, phase_dir)
    logger.start()
    try:
        input(
            f"\nContinuous logging is active for {phase!r}.\n"
            f"{instruction}\n"
            "Press Enter after completing the action: "
        )
        logger.record_operator_confirmation()
        if settings.settle_seconds:
            print(
                f"Continuing logs for {settings.settle_seconds} seconds while "
                "the resulting state settles..."
            )
            time.sleep(settings.settle_seconds)
    finally:
        logger.stop()
    capture_snapshot(settings, phase_dir / "end.json")


def confirm_readiness(dp_out_state: str) -> None:
    input(
        "\nConfirm the initial physical state:\n"
        f"- DP Out cable is {dp_out_state}.\n"
        "- DP 1.2 is disabled on the first U2414H.\n"
        "- The Ubuntu target is reachable over SSH.\n\n"
        "Press Enter to begin, or Ctrl+C to cancel: "
    )


def run_capture(settings: Settings, dp_out_state: str) -> Path:
    if not sys.stdin.isatty() or not sys.stdout.isatty():
        raise RuntimeError("Capture requires an interactive terminal")
    require_ssh()
    if dp_out_state not in _DP_OUT_STATES:
        raise ValueError(f"Unsupported DP Out state: {dp_out_state}")
    confirm_readiness(dp_out_state)

    timestamp = datetime.now().astimezone().strftime("%Y-%m-%d_%H%M%S_%f%z")
    artifact_identifier = f"dp_out_{dp_out_state}"
    run_dir = EXPERIMENT_DIR / "artifacts" / f"{timestamp}_{artifact_identifier}"
    if run_dir.exists():
        raise FileExistsError(f"Refusing to reuse run directory: {run_dir}")

    original_drm_debug = read_drm_debug(settings)
    write_json(
        run_dir / "run.json",
        {
            "schema_version": 1,
            "target_host_alias": settings.host_alias,
            "artifact_identifier": artifact_identifier,
            "dp_out_state": dp_out_state,
            "phases": [phase for phase, _ in _PHASES],
            "original_drm_debug": original_drm_debug,
            "capture_drm_debug": "0x1ff",
            "started_at": now(),
        },
    )
    try:
        write_drm_debug(settings, "0x1ff")
        for phase, instruction in _PHASES:
            capture_phase(settings, phase, instruction, run_dir / phase)
    finally:
        write_drm_debug(settings, original_drm_debug)

    print(run_dir)
    return run_dir


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, default=DEFAULT_CONFIG)
    subparsers = parser.add_subparsers(dest="command", required=True)
    run_parser = subparsers.add_parser("run")
    run_parser.add_argument(
        "--dp-out-state",
        choices=_DP_OUT_STATES,
        required=True,
        help="Physical DP Out cable state held constant throughout this capture",
    )
    return parser


def main() -> int:
    args = build_parser().parse_args()

    settings = load_settings(args.config.resolve())
    if args.command == "run":
        run_capture(settings, args.dp_out_state)
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except KeyboardInterrupt:
        print("\nCancelled.", file=sys.stderr)
        raise SystemExit(130)
    except (
        OSError,
        ValueError,
        RuntimeError,
        configparser.Error,
        subprocess.CalledProcessError,
        subprocess.TimeoutExpired,
    ) as error:
        print(f"ERROR: {error}", file=sys.stderr)
        raise SystemExit(1)

