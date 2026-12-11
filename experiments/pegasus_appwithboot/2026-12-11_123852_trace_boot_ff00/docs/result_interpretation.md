# First FF00 call in the Pegasus bootloader

On the nominal path through the supplied Pegasus image, the first transfer
to segment `FF00` is `CALLF FF00:0063` at `0x43E18E`. Its Turbo186 CPU
target is `0xFF0063`. The bootloader first finds `PEGG` at `0x43DFF0` and
passes a far pointer to `Sig OK` at `0x43E112` plus a zero word. This is
consistent with a diagnostic-message routine. Its implementation and output
destination remain open.
[Audited path](../artifacts/first_path_audit.json) · [Live Ghidra checks](../artifacts/ghidra_checks.json)

## Entry and path length

The trace starts at the presumed external-flash entry `0x43FFC0`.
It follows the tail stub's far jump at `0x43FFCF` to startup at `0x43E01E`.
Startup calls `0x43E299`, which passes the primary trailer pointer
`4300:DFF0` to the checker at `0x43E119`. The checker initializes its
local candidate records with eight bytes copied from flash. It compares the
four marker bytes, then reaches `0x43E18E`.

| Starting point or scenario | Before the call | Including the call | Destination |
| --- | ---: | ---: | --- |
| Tail stub at `0x43FFC0`, primary marker in the supplied image | 105 | 106 | `0xFF0063` |
| Boot startup at `0x43E01E`, same path | 97 | 98 | `0xFF0063` |
| Tail stub, hypothetical mismatch on the first byte at both marker locations | 131 | 132 | `0xFF0084` from `0x43EE47` |

Each `REP` opcode counts as one instruction, including the zero-iteration
`REP MOVSB` that the helper reaches. These counts measure static path length.
Hardware cycle count and boot time require runtime evidence. On the
verification run the graph traversal took 0.29 s and the script took
9.56 s including Ghidra startup and image loading.

The structural traversal allowed both outcomes at every conditional
branch. This produced a 105-instruction path including the call, one
shorter than the audited nominal path. The shorter path skips
`0x43E04E` through `JCXZ`, although the preceding register arithmetic
sets `CX=0x397E`. The audit takes the fallthrough and checks the four
subsequent marker comparisons against the image. The fallback calculation
takes the first-byte mismatch path twice. The alternate marker at
`4700:DFF0` lies outside the input, and the primary marker in the
supplied image passes. The fallback count is conditional on both reads
failing at the first byte.

## Writes before the first call

| Instruction | Source or value | CPU destination | Bytes written |
| --- | --- | --- | ---: |
| `0x43E03C` `REP MOVSW` | `0x43F000` | `0x000D00` | 2 |
| `0x43E04E` `REP STOSW` | Zero | `0x000D02–0x007FFE` if DF is clear on entry | 29,436 |
| `0x43E05F` `REP STOSW` | `0x5555` | `0x007800–0x008000`, written downward | 2,048 |
| `0x43E08D` `REP MOVSW` | `0x43E108` | `0x007FE2`, in the checker's stack frame | 8 |
| `0x43E091` `REP MOVSB` | Odd-byte remainder | No write for this eight-byte copy | 0 |

Destination ranges in the table exclude their end. The first copy executes
one word regardless of the incoming direction flag. The clear uses the
incoming flag, and its destination segment is zero in either direction.
The stack fill sets DF explicitly, then clears it before the checker runs.
Other stores before the nominal first call target low memory, including the
stub's write to `0000:C9C0`, and stack slots. No resolved write reaches
`0xFF0063` or the surrounding `0xFFxxxx` addresses.

## Scope and implications

An in-memory PyGhidra import verified the 262,144-byte image's SHA-256
against the prior region survey and decoded from the nominal handoff.
The raw scan found 39 direct FF00 byte patterns in the searched boot
ranges. The path traversal considered 216 call-stack-aware states and
stopped at each path's first known FF00 call, an unresolved transfer, or a
boundary. The live import independently confirmed the primary marker and
the first call's bytes. Two checked application decompilations exposed
calls to `0xFF0063` without usable arguments.
[Structural trace and analysis wall time](../artifacts/boot_trace.json) ·
[Image identity and map](../../../../docs/AI/dell_u2414h/firmware/pegasus_appwithboot/sections.md)

The result supports the target already being available at external-flash
handoff under the normal mapping assumptions. The STDP4320 documentation
places internal-ROM execution before external-flash execution. The
`0xFFxxxx` address mapping and the meaning of the stub's `0xC9C0` write
are still unknown. The trace also leaves `JMPF [0x0D02]` at `0x43E06F`
as an unresolved structural exit on other paths. Execution before the tail
stub and the code backing `0xFF0063` remain unverified.
[STDP4320 ROM evidence](../../../../docs/AI/firmware/pm25ld020/STDP4320_ROM.md)
