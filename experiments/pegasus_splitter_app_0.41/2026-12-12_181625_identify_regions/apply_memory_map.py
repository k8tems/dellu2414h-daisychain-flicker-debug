"""Apply the approved block layout from the open program's PyGhidra console."""

from hashlib import sha256


PROGRAM_PATH = "/Pegasus Splitter App 0.41"
APPLICATION_SHA256 = "3ef10551ba65d2f060e6bd3592276b1510cf98638ff63b5295151072bdc969d6"
ORIGINAL_RANGES = (
    (0x000000, 0x00FFFF),
    (0x400000, 0x43FFFF),
    (0xFF0000, 0xFFFFFF),
)
# Inclusive addresses, as in Ghidra's Memory Map.
BLOCKS = (
    (0x000000, 0x00FFFF, "low_memory_capture", "RW"),
    (0x400000, 0x42F185, "app_code_and_data", "RX"),
    (0x42F186, 0x42F1FF, "app_code_padding", "R"),
    (0x42F200, 0x43013F, "app_init_data", "R"),
    (0x430140, 0x4302FF, "app_init_padding", "R"),
    (0x430300, 0x430BCB, "app_metadata", "R"),
    (0x430BCC, 0x43FFBF, "app_tail_padding", "R"),
    (0x43FFC0, 0x43FFD3, "app_handoff", "RX"),
    (0x43FFD4, 0x43FFFF, "app_trailer", "R"),
    (0xFF0000, 0xFF00B9, "irom_jump_table", "RX"),
    (0xFF00BA, 0xFF00BA, "irom_unknown_byte", "R"),
    (0xFF00BB, 0xFF8639, "irom_code_and_data", "RX"),
    (0xFF863A, 0xFFFFDF, "irom_tail_data_and_fill", "R"),
    (0xFFFFE0, 0xFFFFE4, "irom_startup_jump", "RX"),
    (0xFFFFE5, 0xFFFFFF, "irom_end_padding", "R"),
)
LABELS = (
    (0x000000, "low_memory_vector_slots"),
    (0x000D00, "app_init_data_ram"),
    (0xFF00BB, "irom_startup"),
    (0xFFFFE0, "irom_startup_jump"),
)
LOW_MEMORY_COMMENT = (
    "Initial vector-like slots start at 0x000000. The full extent is open. "
    "The application startup copy writes 0x000D00–0x001C3F inclusive."
)


def apply_memory_map(program):
    from ghidra.program.model.symbol import SourceType
    from jpype.types import JArray, JByte

    if (
        str(program.getDomainFile().getPathname()) != PROGRAM_PATH
        or str(program.getLanguageID()) != "x86:LE:16:Turbo186"
        or program.getExecutableSHA256() != APPLICATION_SHA256
    ):
        raise ValueError("Open /Pegasus Splitter App 0.41 with the verified Turbo186 import.")

    memory = program.getMemory()
    address_space = program.getAddressFactory().getDefaultAddressSpace()
    address = address_space.getAddress
    target_ranges = tuple((start, end) for start, end, _, _ in BLOCKS)
    original_starts = {start for start, _ in ORIGINAL_RANGES}

    def ranges():
        mapped = []
        for block in memory.getBlocks():
            if not block.isInitialized() or block.getStart().getAddressSpace() != address_space:
                raise ValueError(f"Unexpected uninitialized or non-default block: {block.getName()}")
            mapped.append((block.getStart().getOffset(), block.getEnd().getOffset()))
        return tuple(sorted(mapped))

    def capture_hashes():
        hashes = []
        for start, end in ORIGINAL_RANGES:
            buffer = JArray(JByte)(end - start + 1)
            if memory.getBytes(address(start), buffer) != len(buffer):
                raise ValueError(f"Could not read the full range at {start:#08x}.")
            hashes.append(sha256(bytes(buffer)).hexdigest())
        return tuple(hashes)

    transaction = program.startTransaction("Apply Pegasus Splitter App 0.41 memory map")
    commit = False
    try:
        current_ranges = ranges()
        if current_ranges not in (ORIGINAL_RANGES, target_ranges):
            raise ValueError(f"Unexpected starting block layout: {current_ranges!r}")
        before = capture_hashes()

        if current_ranges == ORIGINAL_RANGES:
            for start, _, _, _ in BLOCKS:
                if start not in original_starts:
                    boundary = address(start)
                    memory.split(memory.getBlock(boundary), boundary)

        if ranges() != target_ranges:
            raise RuntimeError("Split boundaries differ from the approved layout.")

        for start, _, name, permissions in BLOCKS:
            block = memory.getBlock(address(start))
            block.setName(name)
            block.setPermissions(True, "W" in permissions, "X" in permissions)
            if (
                block.getName() != name or not block.isRead()
                or block.isWrite() != ("W" in permissions)
                or block.isExecute() != ("X" in permissions)
            ):
                raise RuntimeError(f"Could not apply name or permissions to {name}.")

        low_block = memory.getBlock(address(0))
        old_comment = low_block.getComment() or ""
        if LOW_MEMORY_COMMENT not in old_comment:
            low_block.setComment("\n".join(filter(None, (old_comment, LOW_MEMORY_COMMENT))))

        symbols = program.getSymbolTable()
        for offset, name in LABELS:
            location = address(offset)
            if all(symbol.getName() != name for symbol in symbols.getSymbols(location)):
                symbols.createLabel(location, name, SourceType.USER_DEFINED)

        if capture_hashes() != before:
            raise RuntimeError("Mapped bytes changed during the split.")
        commit = True
    finally:
        program.endTransaction(transaction, commit)
    print(f"Verified {len(BLOCKS)} initialized blocks and unchanged bytes in all three captures.")


if "currentProgram" in globals():
    apply_memory_map(currentProgram)
