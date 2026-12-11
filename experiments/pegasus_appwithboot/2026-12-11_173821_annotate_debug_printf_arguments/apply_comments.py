#@runtime PyGhidra
"""Apply the reviewed Pegasus arguments and formats to the active listing."""

import json
from pathlib import Path


CALL_BYTES = bytes.fromhex("9a 63 00 00 ff")


def merge_comment(previous, block, *, remove_old_marker=False):
    """Put the reviewed block first and preserve other comment lines."""
    old_lines = str(previous).splitlines() if previous else []
    block_lines = block.splitlines()
    rest = [line for line in old_lines
            if line not in block_lines and not (remove_old_marker and line.strip() == "<MULTIPLE BRANCHES>")]
    return "\n".join([*block_lines, *rest])


def annotate(program, rows, task_monitor):
    from ghidra.program.model.listing import CommentType

    listing = program.getListing()
    space = program.getAddressFactory().getDefaultAddressSpace()
    outcomes = []
    transaction = program.startTransaction("Annotate Pegasus debug formatter calls")
    commit = False
    try:
        for row in rows:
            task_monitor.checkCancelled()
            if row["hold_reasons"]:
                continue
            address = space.getAddress(int(row["site"], 16))
            instruction = listing.getInstructionAt(address)
            if instruction is None or bytes(int(value) & 0xff for value in instruction.getBytes()) != CALL_BYTES:
                outcomes.append({"site": row["site"], "status": "instruction changed or missing"})
                continue
            before = {}
            after = {}
            for key, kind in (("pre", CommentType.PRE), ("eol", CommentType.EOL)):
                old = listing.getComment(kind, address)
                before[key] = str(old) if old is not None else None
                value = merge_comment(old, row[key], remove_old_marker=key == "eol")
                if value != before[key]:
                    listing.setComment(address, kind, value)
                after[key] = str(listing.getComment(kind, address))
                if after[key] != value:
                    raise RuntimeError(f"Comment readback failed at {address}")
            outcomes.append({"site": row["site"], "status": "verified", "before": before, "after": after})
        commit = True
    finally:
        program.endTransaction(transaction, commit)
    return outcomes


def main(program, source_path, task_monitor):
    directory = Path(source_path).resolve().parent / "artifacts"
    rows = json.loads((directory / "comment_review.json").read_text(encoding="utf-8"))
    outcomes = annotate(program, rows, task_monitor)
    output = directory / "batch_application.json"
    output.write_text(json.dumps(outcomes, indent=2) + "\n", encoding="utf-8")
    print(f"{sum(row['status'] == 'verified' for row in outcomes)} call comments verified. Report {output}")


if __name__ == "__main__":
    main(currentProgram, str(getSourceFile().getAbsolutePath()), monitor)
