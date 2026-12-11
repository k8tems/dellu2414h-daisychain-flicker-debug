# First FF00 call in the Pegasus Splitter App

The first application transfer to segment `FF00` is
`CALLF FF00:63AD` at `0x400424`, targeting CPU address `0xFF63AD`.
It occurs at instruction **56** counting from the presumed application
handoff at `0x43DFC0`, or at instruction **48** counting from the
application entry at `0x400000`. Both counts include the call and count
each `REP` opcode once. The structural traversal took 0.38 s and the
analysis took 13.36 s including launch and image loading. Hardware boot
time remains unmeasured.
[Audited application path](../artifacts/first_application_call.json) ·
[Structural trace](../artifacts/application_trace.json)

## Reachable startup

1. The stub at `0x43DFC0` writes `0x0400` at `0000:C9C0` and jumps
   to `0x400000`.
2. Application startup initializes the segments and stack, copies and
   clears low memory, and sets DF explicitly for the downward stack fill.
   It then clears DF and jumps from `0x400047` to `0x4005AD`.
3. The next routine performs word read-modify-writes at `0000:AA14`
   and `0000:BA14`, setting bit 7 in each. The purpose and hardware side
   effects of these accesses remain open.
4. The call from `0x4005C2` enters `0x40041B`. That routine sets
   `SI=0x6000`, pushes a zero word, and calls `FF00:63AD`.
   The target's argument convention and implementation remain open.

The traversal reached a single terminal call. Its structural shortest
path counted 55 instructions through the call because it allowed the
`JCXZ` at `0x40002E` to skip the clear. The preceding arithmetic sets
`CX=0x3075`, so the audited path includes the clear at `0x400030`.
The direct FF00 encoding at the lower address `0x4003D2` is outside
this pre-call path.

## Writes before the call

Address ranges include their start and exclude their end.

| Instruction | Source or operation | CPU destination |
| --- | --- | --- |
| `0x43DFC5` | Write `0x0400` | `0x00C9C0–0x00C9C2` |
| `0x40001E` `REP MOVSW` | Copy `0x1214` bytes from `0x439100–0x43A314` | `0x000D00–0x001F14` |
| `0x400030` `REP STOSW` | Clear `0x60EA` bytes | `0x001F14–0x007FFE` |
| `0x400041` `REP STOSW` | Fill `0x800` bytes downward with `0x5555` | `0x007800–0x008000` |
| `0x4005B6` | Set bit 7 in a word | `0x00AA14–0x00AA16` |
| `0x4005BE` | Set bit 7 in a word | `0x00BA14–0x00BA16` |

The first copy and clear ranges assume DF is clear at application entry.
Both instructions use `ES=0`, so direction changes the offsets written
within the low segment. The other pre-call writes are stack operations
with `SS=0`. No resolved CPU write reaches `0xFFxxxx` before the call.

## Application data and comparison

The separate populated region at `0x43A500–0x43B39C` contains the
`Pegasus Splitter App 0.60.21.40` version string at `0x43A530`. It
starts beyond the initialized-data copy. The pre-call path shows no
resolved access into it, and live Ghidra reported no references to the
region base or the version string itself. Its readers later in startup
or on other paths remain open.
[Ghidra byte and reference checks](../artifacts/ghidra_checks.json)

The bootloader's first FF00 call is instead `FF00:0063` for the
`Sig OK` message. The distinct PM25LD020 dump also has the exact
`CALLF FF00:63AD` encoding at `0x400417`. The two Pegasus startup
traces support the FF00 targets being available before their respective
first calls. They leave the backing memory and any initialization before
the external-flash handoff unresolved.
[Pegasus boot trace](../../2026-12-11_123852_trace_boot_ff00/docs/result_interpretation.md) ·
[PM25LD020 FF00 evidence](../../../../docs/AI/firmware/pm25ld020/STDP4320_ROM.md)
