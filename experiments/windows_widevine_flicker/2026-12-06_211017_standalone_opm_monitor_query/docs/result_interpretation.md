# Standalone OPM monitor query result

The standalone Python probe ran on December 6, 2026 at 21:11:18 JST and
exited with code 0. `EnumDisplayMonitors` returned two monitor handles.
The probe called `OPMGetVideoOutputsFromHMONITOR` once for each handle
with `OPM_VOS_OPM_SEMANTICS`.

| Desktop rectangle | HRESULT | OPM outputs | Call time |
| --- | --- | ---: | ---: |
| `(1920, 0)–(3840, 1080)` | `S_OK (0x00000000)` | 1 | 13.411 ms |
| `(0, 0)–(1920, 1080)` | `S_OK (0x00000000)` | 1 | 18.161 ms |

The result confirms that the export creates OPM output objects on this
desktop independently of Widevine. Physical monitor behavior and the
connection topology were unobserved during this logged run.

The run used x64 CPython 3.12.14 from the repository virtual environment
and the system `dxva2.dll` version `10.0.26100.9818`. The DLL SHA-256
was `fdbecdc756a9d297f2a8faae5b1225e7087c6fd01909b98c5a6eaa8e8132b203`.

[Raw CSV](../artifacts/2026-12-06_211118_opm_outputs.csv)

## Repeated runs

The experimenter alternated between the standalone OPM probe and the
[previous Widevine initialization probe](../../2026-12-06_205102_dbg_dxva2_calls/initialize.py).
The standalone probe produced no visible flicker or blackout across the
repeated runs. The Widevine initialization probe still reproduced the
flicker during the comparison.

The alternating runs showed that the test setup could still reproduce the
original symptom. This made a missed setup step, such as enabling
DisplayPort 1.2, less likely to explain the standalone result.

## Ordered replay

The updated probe ran on December 6, 2026 at 21:26:17 JST and exited with
code 0. It resolved the same handles seen in the Widevine debugger trace
and called the export with semantics `1` in the observed order.

| Call | Display | HMONITOR | HRESULT | OPM outputs |
| --- | --- | --- | --- | ---: |
| 1 | `DISPLAY1` | `0x7B20981` | `S_OK (0x00000000)` | 1 |
| 2 | `DISPLAY2` | `0x11610677` | `S_OK (0x00000000)` | 1 |

Physical display behavior was unobserved during this replay.

[Replay CSV](../artifacts/2026-12-06_212617_opm_replay.csv)

## Flicker timing in the Widevine debugger run

The experimenter set breakpoints at the entry to
`OPMGetVideoOutputsFromHMONITOR` and at the first call's return address.
No flicker was visible by the time execution stopped at that return
address. After resuming from the return breakpoint, the experimenter saw
the flicker before the entry breakpoint hit for the second monitor.

The visible onset in this run was after the first call returned and
before the second began. The sequence narrows the interval to inspect.
Work initiated by the first call could still affect the display
asynchronously after it returns.

## Returned IOPMVideoOutput vtable

`OPMGetVideoOutputsFromHMONITOR` returns an array of
`IOPMVideoOutput*` interface pointers through its fourth argument. Each
interface pointer leads to a COM vtable. The standalone probe calls
`Release` on the returned objects. Any additional methods called by
Widevine in the interval between the two export calls remain unverified.
[Microsoft API reference](https://learn.microsoft.com/en-us/windows/win32/api/opmapi/nf-opmapi-opmgetvideooutputsfromhmonitor)

| Slot | x64 offset from vtable base | Method | Purpose |
| ---: | ---: | --- | --- |
| 0 | `0x00` | `QueryInterface` | Gets another supported interface |
| 1 | `0x08` | `AddRef` | Adds an interface reference |
| 2 | `0x10` | `Release` | Releases an interface reference |
| 3 | `0x18` | `StartInitialization` | Begins OPM session initialization |
| 4 | `0x20` | `FinishInitialization` | Completes OPM session initialization |
| 5 | `0x28` | `GetInformation` | Queries output status |
| 6 | `0x30` | `COPPCompatibleGetInformation` | Queries output status in COPP compatibility mode |
| 7 | `0x38` | `Configure` | Applies an output setting |

[Windows SDK vtable declaration](https://github.com/microsoft/win32metadata/blob/main/generation/WinSDK/RecompiledIdlHeaders/um/opmapi.h#L454-L519)

For a breakpoint on `StartInitialization`, use the first interface
pointer returned by the export, read the vtable pointer at the start of
that interface, and read the function pointer stored at
`vtable + 0x18`. Set the breakpoint on that function pointer. The slot
offset is fixed on x64. ASLR can change the absolute addresses. A target
inside a DLL has a stable module-relative address (RVA) across relocations
for the same DLL build and implementation.
[Microsoft PE format](https://learn.microsoft.com/en-us/windows/win32/debug/pe-format)
