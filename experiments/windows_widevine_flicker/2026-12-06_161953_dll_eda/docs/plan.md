# Widevine DLL exploratory analysis

## Experiment identity

- Group `windows_widevine_flicker`
- Name `dll_eda`

## Objective

Identify the address of the CDM instance's virtual `Initialize()` method in
Ghidra for the Widevine DLL used in the Dell U2414H blackout reproduction.

## Hypotheses and acceptance criteria

Resolve the slot used by the earlier interface 11 probe. Record the Ghidra
address and RVA of the virtual entry point and any direct jump from that
entry point to an implementation.

## Canonical inputs

- `bin/widevine/widevinecdm.dll`, the user-supplied Windows x64 PE used in
  the source experiment, version `4.10.3112.0`, size `22,970,008` bytes.
- SHA-256 `7b44e84403fbb3faee15ca2d56eb8432fdf4eb68812c4460abdd20972528e825`.
- Verify size and hash before relying on Ghidra addresses or comparing runs.

## Source experiment

The [initialization experiment](../../2026-12-06_151939_initialize/docs/result_interpretation.md)
reproduced the blackout when the standalone probe called the CDM instance's
`Initialize()` method. Its [run log](../../2026-12-06_151939_initialize/artifacts/2026-12-06_152255_613135_7644_initialize.jsonl)
provides the stage timing.

## Copied helpers

No helper packages were copied.

## Scripts and execution order

1. Verify the canonical DLL's size and SHA-256 against the imported PE.
2. In Ghidra, follow the interface 11 branch of `CreateCdmInstance` and
   determine which vtable the returned pointer addresses. A user-supplied
   screenshot showed Auto Analysis timing out while waiting for the Swing UI
   thread. Use the factory and constructor instructions and the raw vtable
   bytes to verify the result.
3. Read the slot used by the prior probe and disassemble its target. Record
   any adjustment of the instance pointer and the destination of the jump.

## Environment requirements

Ghidra with support for Windows x64 PE files and access to the canonical DLL.

## Expected outputs

Save the relevant disassembly, vtable bytes, and addresses under
`artifacts/`. Record the address derivation in `docs/result_interpretation.md`.

