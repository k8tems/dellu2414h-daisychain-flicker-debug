"""Read an immutable program from the saved local Ghidra project."""

from contextlib import contextmanager
from pathlib import Path

from .config import get_ghidra_project


@contextmanager
def open_saved_program(install_dir: Path, java_home: Path, artifact_dir: Path):
    from pyghidra import HeadlessPyGhidraLauncher

    launcher = HeadlessPyGhidraLauncher(install_dir=install_dir)
    launcher.java_home = java_home
    launcher.add_vmargs(
        f"-Dapplication.settingsdir={artifact_dir / 'ghidra_settings'}",
        f"-Dapplication.cachedir={artifact_dir / 'ghidra_cache'}",
    )
    launcher.start()

    from ghidra.framework.data import DefaultProjectData
    from ghidra.framework.model import ProjectLocator
    from ghidra.util.task import TaskMonitor
    from java.lang import Object

    configured = get_ghidra_project("firmware")
    locator = ProjectLocator(str(configured.parent), configured.name)
    data = DefaultProjectData(locator, False, False)
    consumer = Object()
    try:
        domain_file = data.getFile(configured.program_path or "/PM25LD020_C.bin")
        if domain_file is None:
            raise ValueError("Firmware program missing from the configured Ghidra project")
        program = domain_file.getImmutableDomainObject(consumer, -1, TaskMonitor.DUMMY)
        try:
            yield program
        finally:
            program.release(consumer)
    finally:
        data.close()
