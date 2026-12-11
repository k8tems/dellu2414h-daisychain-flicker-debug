"""Exercise the review manifest and native comment transaction in memory."""

import json

from apply_comments import annotate
from helpers.ghidra.program import open_program
from helpers.project.paths import artifacts_directory


def main():
    directory = artifacts_directory()
    review = json.loads((directory / "comment_review.json").read_text(encoding="utf-8"))
    ready = [row for row in review if not row["hold_reasons"]]
    assert len({row["site"] for row in ready}) == len(ready)
    for row in ready:
        assert len(row["pre"].splitlines()) == len(row["eol"].splitlines()) == len(row["paths"])
        assert all(isinstance(json.loads(line), str) for line in row["eol"].splitlines())
    example = next(row for row in ready if row["site"] == "004069dd")
    live = json.loads((directory / "live_example_application.json").read_text(encoding="utf-8"))
    assert live["pre_result"]["comment"] == example["pre"]
    assert live["listing"]["comment"] == example["eol"]

    with open_program() as program:
        from ghidra.program.disassemble import Disassembler
        from ghidra.program.model.address import AddressSet
        from ghidra.program.model.listing import CommentType
        from ghidra.util.task import TaskMonitor

        monitor = TaskMonitor.DUMMY
        space = program.getAddressFactory().getDefaultAddressSpace()
        listing = program.getListing()
        disassembler = Disassembler.getDisassembler(program, monitor, None)
        transaction = program.startTransaction("Prepare in-memory comment verification")
        try:
            for row in ready:
                address = space.getAddress(int(row["site"], 16))
                disassembler.disassemble(address, AddressSet(address, address.add(4)), False)
                assert listing.getInstructionAt(address) is not None, row["site"]
            address = space.getAddress(int(example["site"], 16))
            listing.setComment(address, CommentType.PRE, "Prior parameter note")
            listing.setComment(address, CommentType.EOL, "<MULTIPLE BRANCHES>\nPrior listing note")
        finally:
            program.endTransaction(transaction, True)
        first = annotate(program, ready, monitor)
        second = annotate(program, ready, monitor)
        assert len(first) == len(second) == len(ready)
        assert all(row["status"] == "verified" for row in first)
        assert all(row["before"] == row["after"] for row in second)
        applied = next(row for row in first if row["site"] == example["site"])
        assert applied["after"]["pre"] == example["pre"] + "\nPrior parameter note"
        assert applied["after"]["eol"] == example["eol"] + "\nPrior listing note"

    result = {"validated_sites": len(ready), "second_pass_unchanged": True, "preserved_prior_notes": True}
    (directory / "verification.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(result)


if __name__ == "__main__":
    main()
