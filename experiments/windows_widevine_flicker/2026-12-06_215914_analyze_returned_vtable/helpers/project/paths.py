"""Typed, validated filesystem paths used by this experiment."""

from __future__ import annotations

import configparser
import hashlib
from pathlib import Path


EXPERIMENT_DIR = Path(__file__).resolve().parents[2]
CONFIG_PATH = Path(__file__).resolve().parent / "config" / "paths.ini"
EXPECTED_WIDEVINE_SIZE = 22_970_008
EXPECTED_WIDEVINE_SHA256 = (
    "7b44e84403fbb3faee15ca2d56eb8432fdf4eb68812c4460abdd20972528e825"
)


def _load_config() -> configparser.ConfigParser:
    path = CONFIG_PATH if CONFIG_PATH.is_file() else CONFIG_PATH.with_name("paths.example.ini")
    config = configparser.ConfigParser(interpolation=None)
    with path.open(encoding="utf-8") as stream:
        config.read_file(stream)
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
    configured = Path(_required(config, "project", "repository_root")).expanduser()
    root = (EXPERIMENT_DIR.parents[2] / configured).resolve()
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


def widevine_dll_path() -> Path:
    """Return the canonical Widevine DLL after size and hash validation."""
    path = _repository_file("inputs", "widevine_dll")
    size = path.stat().st_size
    if size != EXPECTED_WIDEVINE_SIZE:
        raise ValueError(
            f"unexpected Widevine DLL size for {path}: "
            f"expected {EXPECTED_WIDEVINE_SIZE}, got {size}"
        )
    digest = _sha256(path)
    if digest != EXPECTED_WIDEVINE_SHA256:
        raise ValueError(
            f"unexpected Widevine DLL SHA-256 for {path}: "
            f"expected {EXPECTED_WIDEVINE_SHA256}, got {digest}"
        )
    return path


def artifacts_directory(*, create: bool = False) -> Path:
    """Return this experiment's artifacts directory."""
    path = EXPERIMENT_DIR / "artifacts"
    if create:
        path.mkdir(parents=True, exist_ok=True)
    if not path.is_dir():
        raise FileNotFoundError(f"artifacts directory does not exist: {path}")
    return path
