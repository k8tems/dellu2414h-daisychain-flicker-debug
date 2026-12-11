# Steps

1. Read the project and experiment rules, documentation index, and the Dell
   hardware, STDP4320 and Pegasus image notes. Confirmed the Ghidra program
   with `get_program_info` and matched its SHA-256 with `Get-FileHash`.
2. The exact function-name search came back empty. `get_current_function`
   found the user-named function at `0x00437f40`, spelled
   `kinetic_aux_isp_tool_consol` in the database.
3. Ran `uv run --no-project python experiments/create_experiment.py ktdpisp_exe
   trace_aux_isp_packets`. uv could not persist its sandbox interpreter cache.
   Ran the same initializer with local `python`, since it needs no external
   dependencies. Used `ktdpisp_exe` for the user-approved group to match the
   initializer's lowercase snake_case requirement.
4. Read and hashed both local logs and recorded the excerpts in the plan.
5. Used `decompile_function_by_address` and `get_function_calls` on
   `0x00437f40`. The console gates device information and ISP on different
   switches, so traced both and matched the Kinetic log to the information
   switch.
6. Followed `0x00437cc0 → 0x004443b0 → 0x00443890 → 0x004430f0` into
   adapter discovery. Used `list_strings` and `get_xrefs_to` for the
   branch-mismatch and DDC-read messages. Read the branch and fallback tables
   at `0x005be8f8` and `0x005beaa0` with `read_memory`. The table
   matched the two external-port outcomes, so prioritized Intel and its
   LS-PCON variant for the low-level trace.
7. Followed the DPCD and DDC wrappers through the Intel vtable at
   `0x005fc4d8` to the two COM request layouts. Followed the information
   call into `0x00446bc0` and the trailer reader. Checked GProbe framing
   against disassembly at `0x00450640` and calculated four sample
   write buffers by recomputing each XOR checksum.
8. Tried `disassemble_function` at the ISP worker pointer `0x00433de0`.
   Ghidra reported no defined function there. Read 32 bytes at the pointer
   with `read_memory`; decoded each x86 relative CALL against the next
   instruction address. This led to dispatcher `0x00441260` and the method
   in the GProbe control vtable at `0x005bfbd8`.
9. Decompiled `0x00448880` and its stage functions. The instruction at
   `0x004489a6` writes mode 2 only after the ISP driver has started, so
   followed mode 2 through the native mailbox instead of extending the
   DDC envelope to flash operations. Confirmed the mode switch, cleanup
   argument, erase opcode and mailbox reads against disassembly.
10. Saved the raw Ghidra responses as `artifacts/ghidra_trace.json`,
    hashed the bundled Pegasus files with `Get-FileHash`, and wrote the
    interpretation from the static trace and logs. No executable or
    hardware tests were run.
11. Recomputed the four DDC examples independently using Python. The first
    check found that the example calculation used the number of copied
    bytes in place of the encoder's inner length field. Recalculated the
    length bytes and checksums using `(inner_length + 2) | 0x80`, then
    repeated the check against the table.
