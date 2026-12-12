# Dell U2414H Pegasus investigation handoff

Start with the Dell U2414H and **Pegasus Splitter App 0.41**. The goal is to explain the flicker and intermittent blackouts seen with DisplayPort 1.2 MST enabled and find a practical fix. There are three Rev A00 U2414Hs, one disassembled for firmware acquisition. The tested daisy chain runs from an RTX 3060 to the first U2414H's DisplayPort input and from its DisplayPort output to the second U2414H.

## Linux and Windows symptoms

- **Linux DP 1.2 negotiation.** On Ubuntu with `nouveau`, enabling DP 1.2 caused a blackout and a partial display-stack stall even with DP Out disconnected. With two monitors chained, MST discovery and the initial EDID reads succeeded before a repeated remote EDID read timed out. [Ubuntu MST trace](dell_u2414h/daisychain_experiments/ubuntu_nouveau.md)
- **Windows Netflix and HDCP.** With DP 1.2 MST enabled, hovering over Netflix thumbnails could trigger flicker or a brief blackout. Direct Widevine initialization via `createMediaKeys()` also reproduced flicker. ETW recorded HDCP-enable requests on both display targets during the symptomatic hovers. Whether HDCP authentication on the link causes the symptom remains open. [Netflix and Widevine findings](widevine/netflix_thumbnail_hover.md)

## Pegasus address space

The user will usually have the mapped **Pegasus Splitter App 0.41** program open in Ghidra. Before using the connected Ghidra tools, verify the active program and its memory blocks. If the expected program or map is missing, tell the user that the wrong program is loaded and ask them to open **Pegasus Splitter App 0.41**. Use Ghidra language `x86:LE:16:Turbo186`. A far address resolves to `(segment << 8) + offset`.

All ranges include the start and exclude the end.

| Ghidra range | Contents | Source in the original workspace |
| --- | --- | --- |
| `0x000000–0x010000` | `low_memory_capture`, a 64 KiB live capture with interrupt-vector records and working data | `bin/dell_u2414h/firmware/pegasus/0000.bin` |
| `0x400000–0x440000` | Pegasus Splitter App 0.41 application flash, 256 KiB | `bin/dell_u2414h/firmware/pm25ld020/PM25LD020_C.bin` |
| `0xFF0000–0x1000000` | Pegasus IROM, a 64 KiB live capture identified by the `Pegasus IROM2.0` string | `bin/dell_u2414h/firmware/pegasus/FF00.bin` |

`PM25LD020_C.bin` is the source filename for the application block in the existing Ghidra project. The two additional files are user-supplied memory captures. Their exact acquisition commands and the monitor state at capture time are undocumented.

- Application entry is `0x400000`. The flash handoff at `0x43FFC0` jumps there. Startup copies `0x0F40` bytes from `0x42F200` to `0x000D00`.
- The low capture has vector records that point into the application and IROM. It includes a `DELL U2414H` EDID at `0x00288D`.
- IROM starts with 62 three-byte jump entries. An application call to `FF00:0063` lands at `0xFF0063`, whose entry jumps to `0xFF7704`. IROM startup begins at `0xFF00BB`. The physical backing of this range and the hardware reset address remain open.

Verified SHA-256 values for carrying the inputs over:

```text
0000.bin       8e7002788363eec46bf429a384a4864a2b90146f350f1e8ab61c42047d99cf03
PM25LD020_C.bin 3ef10551ba65d2f060e6bd3592276b1510cf98638ff63b5295151072bdc969d6
FF00.bin       ec1d1b270e864a2c51a70ce4898ca3e7992379bf2a7ad48606321ffc855e25c2
```

## Debug interface

**KtdpIsp.exe** is the **Kinetic AUX-ISP Tool v6.3.0**, at `bin/ktdpIsp/KtdpIsp.exe` in the original workspace. The user's `-DevInfo` run over the RTX 3060 DisplayPort connection reported `Pegasus v2.0` and `App v0.41 (Customer Rev: v8.0)`. The live query is recorded in `bin/ktdpIsp/KtdpISP_Console.log`. The tool has device-information and in-system programming modes. The recorded Dell run was a device-information query.

The project also has a Python reader for the Pegasus debug interface. It uses NVIDIA NVAPI for DisplayPort AUX and carries GProbe memory reads over I²C-over-AUX. The user reported successful reads in low memory and at IROM addresses `0xFF0063` and `0xFF7704`. The reader lives in `experiments/ktdpisp_exe/2026-12-12_003043_read_pegasus_memory/`, with `read_pegasus.py`, `dp_aux.py`, and `db.py`.

## New workspace layout

```text
docs/
├── pegasus/                       # 0.41 address map and debug interface notes
└── project_structure/
    ├── project_structure.md
    └── experiments.md             # formerly experiments_directory.md
bin/                               # reduced set of local binary inputs
experiments/
├── create_experiment.py
└── <group>/<YYYY-MM-DD_HHMMSS_experiment_name>/
    ├── docs/                      # plan.md, steps.md, result_interpretation.md
    ├── <experiment_script>.py
    └── artifacts/
```

Use `docs/` directly for maintained documentation. Preserve the `bin/` and grouped `experiments/` structures. Keep binary payloads local and Git-ignored. Preserve the scripts, configuration examples, evidence, and paths of retained experiments so they remain reproducible. Use `docs/steps.md` inside each experiment to record commands, settings, results, failures, and the evidence behind changes in direction.

### Rule to put in `docs/project_structure/experiments.md`

When the user asks for a Ghidra inline script, save the actual Python implementation in the relevant experiment directory. In the chat reply, provide a small, paste-ready PyGhidra console stub that loads the script by its **absolute filesystem path** and passes the active `currentProgram`. Provide the stub only in chat. Use a complete one-line console command, with the actual path substituted for the example below.

```python
import runpy; _ = runpy.run_path(r"C:\path\to\experiments\group\timestamp_experiment\script.py", init_globals={"currentProgram": currentProgram})
```

## Evidence to bring forward

These links refer to the original workspace. The handoff above can be pasted into a new session on its own.

- The [0.41 region map](../../experiments/pegasus_splitter_app_0.41/2026-12-12_181625_identify_regions/docs/result_interpretation.md) records the verified three-block layout, address ranges, startup, vectors, and EDIDs.
- The [0.41 function inventory](../../experiments/pegasus_splitter_app_0.41/2026-12-12_183619_inventory_functions/docs/result_interpretation.md) identifies seven call-backed function candidates. The [experiment log](../../experiments/pegasus_splitter_app_0.41/2026-12-12_183619_inventory_functions/docs/steps.md) records a revised application script verified headlessly after the live attempt rolled back. Check the active Ghidra listing for current status.
- The [reader experiment log](../../experiments/ktdpisp_exe/2026-12-12_003043_read_pegasus_memory/docs/steps.md) records the live GProbe results and implementation history.
