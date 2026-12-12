"""Typed, validated filesystem paths used by this experiment."""

from __future__ import annotations

import configparser
import hashlib
from pathlib import Path


EXPERIMENT_DIR = Path(__file__).resolve().parents[2]
CONFIG_PATH = Path(__file__).resolve().parent / "config" / "paths.ini"
EXPECTED_INPUTS = {
    "application": (
        0x400000, 262_144,
        "3ef10551ba65d2f060e6bd3592276b1510cf98638ff63b5295151072bdc969d6",
    ),
    "low_memory": (
        0x000000, 65_536,
        "8e7002788363eec46bf429a384a4864a2b90146f350f1e8ab61c42047d99cf03",
    ),
    "high_memory": (
        0xFF0000, 65_536,
        "ec1d1b270e864a2c51a70ce4898ca3e7992379bf2a7ad48606321ffc855e25c2",
    ),
}


def _load_config() -> configparser.ConfigParser:
    if not CONFIG_PATH.is_file():
        raise FileNotFoundError(
            f"missing local project configuration: {CONFIG_PATH}; "
            "copy paths.example.ini to paths.ini and fill in local paths"
        )
    config = configparser.ConfigParser(interpolation=None)
    config.read(CONFIG_PATH, encoding="utf-8")
    return config


def _required(config: configparser.ConfigParser, section: str, key: str) -> str:
    if not config.has_section(section):
        raise ValueError(f"missing [{section}] section in {CONFIG_PATH}")
    if not config.has_option(section, key):
        raise ValueError(f"missing {key!r} in [{section}] in {CONFIG_PATH}")
    value = config.get(section, key).strip()
    if not value:
        raise ValueError(f"empty {key!r} in [{section}] in {CONFIG_PATH}")
    return value


def repository_root() -> Path:
    """Return the configured repository root after validating its identity."""
    config = _load_config()
    root = Path(_required(config, "project", "repository_root")).expanduser()
    root = (EXPERIMENT_DIR.parents[2] / root).resolve()
    if not root.is_dir():
        raise FileNotFoundError(f"repository root does not exist: {root}")
    if not (root / "pyproject.toml").is_file():
        raise FileNotFoundError(f"repository marker does not exist: {root / 'pyproject.toml'}")
    return root


def _repository_file(section: str, key: str) -> Path:
    config = _load_config()
    configured = Path(_required(config, section, key))
    path = configured if configured.is_absolute() else repository_root() / configured
    path = path.resolve()
    if not path.is_file():
        raise FileNotFoundError(f"configured file does not exist: {path}")
    return path


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def memory_inputs():
    """Yield the role, CPU base, and validated path of each input."""
    for role, (base, expected_size, expected_hash) in EXPECTED_INPUTS.items():
        path = _repository_file("inputs", role)
        if path.stat().st_size != expected_size or _sha256(path) != expected_hash:
            raise ValueError(f"unexpected size or SHA-256 for {role}: {path}")
        yield role, base, path


def artifacts_directory(*, create: bool = False) -> Path:
    """Return this experiment's artifacts directory."""
    path = EXPERIMENT_DIR / "artifacts"
    if create:
        path.mkdir(parents=True, exist_ok=True)
    if not path.is_dir():
        raise FileNotFoundError(f"artifacts directory does not exist: {path}")
    return path
