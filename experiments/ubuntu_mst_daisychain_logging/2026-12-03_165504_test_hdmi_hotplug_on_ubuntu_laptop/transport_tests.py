from __future__ import annotations

import argparse
import configparser
import os
import shlex
import subprocess
import sys
import tempfile
import uuid
from pathlib import Path

from common import (
    DEFAULT_CONFIG,
    Settings,
    load_settings,
    require_programs,
    run,
    sha256_file,
    ssh,
)


def test_login(settings: Settings) -> None:
    marker = f"u2414h-login-{uuid.uuid4().hex}"
    result = ssh(settings, f"printf '%s\\n' {shlex.quote(marker)}", capture_output=True)
    if result.stdout.strip() != marker:
        raise RuntimeError("SSH login test returned an unexpected marker")
    print("PASS: SSH login")


def test_upload(settings: Settings) -> None:
    require_programs("ssh", "scp")
    token = uuid.uuid4().hex
    remote_path = settings.remote_temporary_directory / f"u2414h-upload-{token}.bin"

    with tempfile.TemporaryDirectory(prefix="u2414h-upload-") as temp_dir:
        local_path = Path(temp_dir) / "upload.bin"
        local_path.write_bytes(os.urandom(4096))
        expected = sha256_file(local_path)
        try:
            run(["scp", str(local_path), f"{settings.host_alias}:{remote_path}"])
            result = ssh(
                settings,
                f"sha256sum {shlex.quote(str(remote_path))}",
                capture_output=True,
            )
            remote_hash = result.stdout.split()[0]
            if remote_hash != expected:
                raise RuntimeError(
                    f"Upload hash mismatch: local={expected} remote={remote_hash}"
                )
        finally:
            ssh(settings, f"rm -f -- {shlex.quote(str(remote_path))}")
    print("PASS: SCP upload and remote hash verification")


def test_download(settings: Settings) -> None:
    require_programs("ssh", "scp")
    token = uuid.uuid4().hex
    remote_path = settings.remote_temporary_directory / f"u2414h-download-{token}.bin"

    with tempfile.TemporaryDirectory(prefix="u2414h-download-") as temp_dir:
        local_path = Path(temp_dir) / "download.bin"
        try:
            create_result = ssh(
                settings,
                " && ".join(
                    [
                        f"head -c 4096 /dev/urandom > {shlex.quote(str(remote_path))}",
                        f"sha256sum {shlex.quote(str(remote_path))}",
                    ]
                ),
                capture_output=True,
            )
            remote_hash = create_result.stdout.split()[0]
            run(["scp", f"{settings.host_alias}:{remote_path}", str(local_path)])
            downloaded_hash = sha256_file(local_path)
            if downloaded_hash != remote_hash:
                raise RuntimeError(
                    f"Download hash mismatch: remote={remote_hash} local={downloaded_hash}"
                )
        finally:
            ssh(settings, f"rm -f -- {shlex.quote(str(remote_path))}")
    print("PASS: SCP download and local hash verification")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Test SSH and SCP transport")
    parser.add_argument(
        "--config",
        type=Path,
        default=DEFAULT_CONFIG,
        help=f"Machine-local INI file (default: {DEFAULT_CONFIG})",
    )
    parser.add_argument("test", choices=("login", "upload", "download", "all"))
    return parser


def main() -> int:
    args = build_parser().parse_args()
    settings = load_settings(args.config.resolve())

    if args.test in ("login", "all"):
        test_login(settings)
    if args.test in ("upload", "all"):
        test_upload(settings)
    if args.test in ("download", "all"):
        test_download(settings)
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (
        OSError,
        ValueError,
        RuntimeError,
        configparser.Error,
        subprocess.CalledProcessError,
    ) as error:
        print(f"ERROR: {error}", file=sys.stderr)
        raise SystemExit(1)
