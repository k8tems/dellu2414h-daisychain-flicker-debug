"""Prepare key-based SSH access and noninteractive sudo on the live Ubuntu host."""

from __future__ import annotations

import argparse
import configparser
import shlex
import shutil
import subprocess
import sys
from pathlib import Path

from common import DEFAULT_CONFIG, Settings, load_settings


def require_ssh() -> None:
    if shutil.which("ssh") is None:
        raise RuntimeError("Required local program not found: ssh")


def install_public_key(settings: Settings, public_key_path: Path) -> None:
    if not public_key_path.is_file():
        raise FileNotFoundError(f"SSH public key not found: {public_key_path}")

    public_key = public_key_path.read_text(encoding="utf-8").rstrip("\r\n") + "\n"
    print(
        f"Installing {public_key_path} on {settings.host_alias}. "
        "Enter the Ubuntu login password if prompted."
    )
    subprocess.run(
        [
            "ssh",
            settings.host_alias,
            "umask 077; mkdir -p ~/.ssh; cat >> ~/.ssh/authorized_keys",
        ],
        check=True,
        text=True,
        input=public_key,
    )


def configure_noninteractive_sudo(settings: Settings) -> None:
    setup_commands = " && ".join(
        [
            "echo 'ubuntu ALL=(ALL) NOPASSWD: ALL' | "
            "sudo tee /etc/sudoers.d/99-u2414h-experiment",
            "sudo chmod 440 /etc/sudoers.d/99-u2414h-experiment",
            "sudo visudo -cf /etc/sudoers.d/99-u2414h-experiment",
        ]
    )
    print(
        f"Configuring noninteractive sudo on {settings.host_alias}. "
        "Enter the Ubuntu sudo password if prompted."
    )
    subprocess.run(
        [
            "ssh",
            "-tt",
            settings.host_alias,
            f"bash -lc {shlex.quote(setup_commands)}",
        ],
        check=True,
    )


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, default=DEFAULT_CONFIG)
    parser.add_argument(
        "--public-key",
        type=Path,
        default=Path.home() / ".ssh" / "id_ed25519.pub",
    )
    args = parser.parse_args()

    require_ssh()
    settings = load_settings(args.config.resolve())
    install_public_key(settings, args.public_key.expanduser().resolve())
    configure_noninteractive_sudo(settings)
    print("SSH key installation and noninteractive sudo setup completed.")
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
