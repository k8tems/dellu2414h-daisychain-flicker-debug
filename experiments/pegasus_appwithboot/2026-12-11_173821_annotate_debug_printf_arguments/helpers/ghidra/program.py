"""Build an in-memory Turbo186 program from the verified raw image."""

import configparser
from contextlib import contextmanager
from pathlib import Path

from helpers.project.paths import artifacts_directory, pegasus_firmware_path


IMAGE_BASE = 0x400000
LANGUAGE = "x86:LE:16:Turbo186"


@contextmanager
def open_program():
    from pyghidra import HeadlessPyGhidraLauncher

    config_path = Path(__file__).resolve().parent / "config" / "ghidra_projects.ini"
    config = configparser.ConfigParser(interpolation=None)
    with config_path.open(encoding="utf-8") as stream:
        config.read_file(stream)
    artifacts = artifacts_directory()
    launcher = HeadlessPyGhidraLauncher(install_dir=Path(config["ghidra"]["install_dir"]))
    launcher.java_home = Path(config["ghidra"]["java_home"])
    launcher.add_vmargs(
        f"-Dapplication.settingsdir={artifacts / 'ghidra_settings'}",
        f"-Dapplication.cachedir={artifacts / 'ghidra_cache'}",
    )
    launcher.start()

    from ghidra.program.database import ProgramDB
    from ghidra.program.model.lang import LanguageID
    from ghidra.program.util import DefaultLanguageService
    from ghidra.util.task import TaskMonitor
    from java.io import FileInputStream
    from java.lang import Object
    from helpers.project.paths import EXPECTED_PEGASUS_SHA256

    path = pegasus_firmware_path()
    language = DefaultLanguageService.getLanguageService().getLanguage(LanguageID(LANGUAGE))
    consumer = Object()
    program = ProgramDB(path.name, language, language.getDefaultCompilerSpec(), consumer)
    address = program.getAddressFactory().getDefaultAddressSpace().getAddress(IMAGE_BASE)
    try:
        transaction = program.startTransaction("Map raw flash")
        success = False
        try:
            program.setImageBase(address, True)
            program.setExecutableSHA256(EXPECTED_PEGASUS_SHA256)
            with FileInputStream(str(path)) as stream:
                program.getMemory().createInitializedBlock(
                    "flash", address, stream, path.stat().st_size, TaskMonitor.DUMMY, False
                )
            success = True
        finally:
            program.endTransaction(transaction, success)
        yield program
    finally:
        program.release(consumer)
