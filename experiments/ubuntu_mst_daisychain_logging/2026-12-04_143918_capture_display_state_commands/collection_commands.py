"""Collect bounded Ubuntu display-state command outputs over SSH.

The public interface is :func:`collect_command_outputs`. Each command is run
independently so an unsupported or failing source does not suppress the other
evidence. The returned object contains only JSON-serializable values.
"""

from __future__ import annotations

import platform
import shlex
import subprocess
import time
from collections.abc import Mapping
from datetime import datetime
from typing import Any

from common import Settings


_SCHEMA_VERSION = 1

# Stable semantic identifiers are part of the result schema. Command text may
# evolve in successor experiments without changing what a result represents.
_COLLECTION_COMMANDS: Mapping[str, str] = {
    "connector_inventory": r"""
for path in /sys/class/drm/card*-*; do
    [ -f "$path/status" ] || continue
    basename "$path"
done
""".strip(),
    "connector_status": r"""
for path in /sys/class/drm/card*-*; do
    [ -f "$path/status" ] || continue
    printf '%s\t' "$(basename "$path")"
    cat "$path/status"
done
""".strip(),
    "connector_enabled": r"""
for path in /sys/class/drm/card*-*; do
    [ -f "$path/status" ] || continue
    printf '%s\t' "$(basename "$path")"
    if [ -f "$path/enabled" ]; then cat "$path/enabled"; else printf 'unavailable\n'; fi
done
""".strip(),
    "connector_modes": r"""
for path in /sys/class/drm/card*-*; do
    [ -f "$path/status" ] || continue
    printf 'connector=%s\n' "$(basename "$path")"
    if [ -f "$path/modes" ]; then cat "$path/modes"; else printf 'modes_unavailable\n'; fi
    printf '%s\n' '--'
done
""".strip(),
    "edid_metadata": r"""
for path in /sys/class/drm/card*-*; do
    file="$path/edid"
    [ -e "$file" ] || continue
    size="$(wc -c < "$file")"
    if [ "$size" -gt 0 ]; then hash="$(sha256sum "$file" | awk '{print $1}')"; else hash=empty; fi
    printf '%s\tsize=%s\tsha256=%s\n' "$(basename "$path")" "$size" "$hash"
done
""".strip(),
    "edid_base64": r"""
for path in /sys/class/drm/card*-*; do
    file="$path/edid"
    [ -e "$file" ] || continue
    printf '%s\t' "$(basename "$path")"
    base64 -w 0 "$file"
    printf '\n'
done
""".strip(),
    "drm_debugfs_inventory": (
        "sudo -n find /sys/kernel/debug/dri -maxdepth 3 -type f -printf '%p\\n'"
    ),
    "drm_atomic_state": r"""
sudo -n bash -c '
found=0
for file in /sys/kernel/debug/dri/*/state; do
    [ -f "$file" ] || continue
    found=1
    printf "file=%s\n" "$file"
    cat "$file"
    printf "%s\n" "--"
done
[ "$found" -eq 1 ]
'
""".strip(),
    "i915_mst_state": r"""
sudo -n bash -c '
declare -A seen=()
found=0
failed=0
for candidate in \
    /sys/kernel/debug/dri/*/i915_dp_mst_info \
    /sys/kernel/debug/dri/*/i915_params/enable_dp_mst
do
    [ -f "$candidate" ] || continue
    file="$(readlink -f "$candidate")" || continue
    [ -z "${seen[$file]+present}" ] || continue
    seen["$file"]=1
    found=1
    printf "file=%s\n" "$file"
    timeout 5 cat "$file" || failed=1
    printf "%s\n" "--"
done
if [ "$found" -eq 0 ]; then
    printf "no_matching_files\n"
fi
exit "$failed"
'
""".strip(),
    "gnome_logical_displays": r"""
user_id="$(id -u)"
XDG_RUNTIME_DIR="/run/user/$user_id" \
DBUS_SESSION_BUS_ADDRESS="unix:path=/run/user/$user_id/bus" \
gdctl show
""".strip(),
    "display_driver": "lspci -nnk | grep -A3 -E 'VGA|3D|Display'",
}


def _now() -> str:
    return datetime.now().astimezone().isoformat(timespec="microseconds")


def _text(value: str | bytes | None) -> str:
    if value is None:
        return ""
    if isinstance(value, bytes):
        return value.decode("utf-8", errors="replace")
    return value


def _run_remote_command(
    settings: Settings,
    identifier: str,
    remote_command: str,
) -> dict[str, Any]:
    ssh_command = [
        "ssh",
        settings.host_alias,
        f"bash -lc {shlex.quote(remote_command)}",
    ]
    started_at = _now()
    started = time.monotonic()
    try:
        result = subprocess.run(
            ssh_command,
            check=False,
            text=True,
            encoding="utf-8",
            errors="replace",
            capture_output=True,
            timeout=settings.command_timeout_seconds,
        )
        return {
            "identifier": identifier,
            "command": remote_command,
            "returncode": result.returncode,
            "stdout": result.stdout,
            "stderr": result.stderr,
            "timed_out": False,
            "status": "success" if result.returncode == 0 else "nonzero_exit",
            "started_at": started_at,
            "finished_at": _now(),
            "duration_seconds": round(time.monotonic() - started, 6),
        }
    except subprocess.TimeoutExpired as error:
        return {
            "identifier": identifier,
            "command": remote_command,
            "returncode": None,
            "stdout": _text(error.stdout),
            "stderr": _text(error.stderr),
            "timed_out": True,
            "status": "timeout",
            "started_at": started_at,
            "finished_at": _now(),
            "duration_seconds": round(time.monotonic() - started, 6),
        }
    except OSError as error:
        return {
            "identifier": identifier,
            "command": remote_command,
            "returncode": None,
            "stdout": "",
            "stderr": str(error),
            "timed_out": False,
            "status": "launch_error",
            "started_at": started_at,
            "finished_at": _now(),
            "duration_seconds": round(time.monotonic() - started, 6),
        }


def collect_command_outputs(settings: Settings) -> dict[str, object]:
    """Run all display-state collectors and return a JSON-serializable mapping."""

    started_at = _now()
    results = {
        identifier: _run_remote_command(settings, identifier, command)
        for identifier, command in _COLLECTION_COMMANDS.items()
    }
    return {
        "schema_version": _SCHEMA_VERSION,
        "collector": "collection_commands.collect_command_outputs",
        "controller_host": platform.node(),
        "target_host_alias": settings.host_alias,
        "started_at": started_at,
        "finished_at": _now(),
        "results": results,
    }

