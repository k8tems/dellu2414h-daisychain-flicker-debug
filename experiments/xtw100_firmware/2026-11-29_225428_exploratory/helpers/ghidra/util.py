"""Shared read-only PyGhidra utilities for this experiment."""

from __future__ import annotations

import contextlib
from collections.abc import Iterator
from pathlib import Path

from .config import GhidraProjectName, get_ghidra_project


@contextlib.contextmanager
def open_program(
    name: GhidraProjectName,
    ghidra_install_dir: Path | None = None,
) -> Iterator[object]:
    configured = get_ghidra_project(name)
    try:
        import pyghidra
    except ModuleNotFoundError as error:
        raise RuntimeError(
            "PyGhidra is not installed in this Python environment. See README.md."
        ) from error

    pyghidra.start(install_dir=ghidra_install_dir)
    with pyghidra.open_project(
        configured.parent,
        configured.name,
        create=False,
    ) as project:
        with pyghidra.program_context(
            project, configured.program_path
        ) as program:
            yield program


def address_record(address) -> dict:
    return {
        "space": address.getAddressSpace().getName(),
        "offset": f"0x{address.getOffset():X}",
    }


def body_ranges(body) -> list[dict]:
    return [
        {
            "start": address_record(address_range.getMinAddress()),
            "end": address_record(address_range.getMaxAddress()),
        }
        for address_range in body.getAddressRanges()
    ]


def qualified_name(function) -> str:
    try:
        return function.getName(True)
    except Exception:
        return function.getName()


def namespace_name(symbol) -> str:
    namespace = symbol.getParentNamespace()
    try:
        return namespace.getName(True)
    except Exception:
        return namespace.getName()


def prototype(function) -> str | None:
    try:
        return function.getPrototypeString(False, False)
    except Exception:
        return None


def function_record(function, *, include_object: bool = False) -> dict:
    symbol = function.getSymbol()
    entry = function.getEntryPoint()
    record = {
        "entry": address_record(entry),
        "name": function.getName(),
        "qualified_name": qualified_name(function),
        "namespace": namespace_name(symbol),
        "symbol_source": str(symbol.getSource()),
        "body_ranges": body_ranges(function.getBody()),
        "body_size": int(function.getBody().getNumAddresses()),
        "prototype": prototype(function),
        "is_thunk": bool(function.isThunk()),
        "is_external": bool(function.isExternal()),
    }
    if include_object:
        record["function"] = function
    return record


def function_records(program, *, include_objects: bool = False) -> list[dict]:
    functions = [
        function_record(function, include_object=include_objects)
        for function in program.getFunctionManager().getFunctions(True)
    ]
    functions.sort(
        key=lambda item: (
            item["entry"]["space"],
            int(item["entry"]["offset"], 16),
        )
    )
    return functions


def function_record_map(program, *, include_objects: bool = False) -> dict:
    return {
        (
            record["entry"]["space"],
            int(record["entry"]["offset"], 16),
        ): record
        for record in function_records(program, include_objects=include_objects)
    }
