# Widevine instance initialization address

| Interface 11 address | Ghidra address | DLL RVA |
| --- | --- | --- |
| `Initialize()` virtual entry | `0x1801D8860` | `0x1D8860` |
| Implementation reached by the entry | `0x180226D00` | `0x226D00` |

Ghidra uses image base `0x180000000`. Its program SHA-256 matched the
canonical DLL used in the [blackout reproduction](../../2026-12-06_151939_initialize/docs/result_interpretation.md).

1. On the successful interface 11 path, `CreateCdmInstance` calls the
   constructor at `0x1801D8730` and returns the object address plus eight
   bytes. The constructor stores the vtable pointer `0x18079D310` at
   that offset.
2. The [standalone probe](../../2026-12-06_151939_initialize/initialize.py)
   dispatches `Initialize()` through vtable slot 0. At `0x18079D310`, its
   eight little-endian bytes are `60 88 1D 80 01 00 00 00`, which decode
   to `0x1801D8860`.
3. The entry loads the implementation object's pointer with
   `MOV RCX, [RCX + 0x8]` and jumps directly to `0x180226D00`.

This was a static address lookup in Ghidra. The earlier runtime reproduction
identifies the initialization stage where the blackout occurred. The operation
within that stage that causes the blackout remains unknown.

[Disassembly and vtable evidence](../artifacts/initialize_address.json)

## Ghidra analysis gaps

The current project has functions defined at both addresses under generated
`FUN_...` names. Ghidra lists the jump from `0x1801D8864` to
`0x180226D00`, but its reference query returns zero outgoing references
from vtable slot 0 at `0x18079D310`. The raw bytes at that slot still
resolve to `0x1801D8860`. The missing reference is a gap in the current
database. Its relationship to the Auto Analysis timeout is undetermined.

## Functions of interest during `Initialize()`

The [standalone run log](../../2026-12-06_151939_initialize/artifacts/2026-12-06_152255_613135_7644_initialize.jsonl)
records the CDM calling the host's `QueryOutputProtectionStatus()` and
`OnInitialized(true)` before `Initialize()` returned. The Windows calls
below are candidates whose execution during that interval remains unverified.

| DLL or layer | Call type | Functions and relevance |
| --- | --- | --- |
| `dxva2.dll` | Exported Win32 API | `OPMGetVideoOutputsFromHMONITOR` opens Output Protection Manager (OPM) interfaces for the physical outputs associated with a monitor handle. Chromium preloads this DLL on Windows for OPM access. [Chromium loader](https://chromium.googlesource.com/chromium/src/+/HEAD/media/cdm/cdm_module.cc) · [Microsoft OPM API](https://learn.microsoft.com/en-us/windows/win32/api/opmapi/nf-opmapi-opmgetvideooutputsfromhmonitor) |
| OPM in `dxva2.dll` | COM vtable | `IOPMVideoOutput::StartInitialization` and `FinishInitialization` set up the OPM session. `GetInformation` queries protection state. `Configure` with `OPM_SET_PROTECTION_LEVEL` can request an HDCP state change. [Microsoft OPM API](https://learn.microsoft.com/en-us/windows/win32/medfound/using-output-protection-manager) |
| `dxgkrnl.sys` to GPU display miniport | Kernel driver callbacks | `DxgkDdiOPMCreateProtectedOutput`, `DxgkDdiOPMGetInformation`, and `DxgkDdiOPMConfigureProtectedOutput` are the driver-side callbacks for creating, querying, and configuring a protected output. [Microsoft OPM driver interface](https://learn.microsoft.com/en-us/windows-hardware/drivers/display/using-the-opm-ddi) |
| `user32.dll` | Exported Win32 APIs | `EnumDisplayMonitors`, `GetMonitorInfoW`, `QueryDisplayConfig`, and `DisplayConfigGetDeviceInfo` discover monitors and display paths. `SetDisplayConfig` can apply a topology or mode change. [Monitor enumeration](https://learn.microsoft.com/en-us/windows/win32/gdi/enumeration-and-display-control) · [Display configuration](https://learn.microsoft.com/en-us/windows/win32/api/winuser/nf-winuser-querydisplayconfig) |
| `dxgi.dll` and `d3d11.dll` | Exported Win32 APIs | `CreateDXGIFactory1` creates the DXGI factory and `D3D11CreateDevice` creates a graphics device. [DXGI overview](https://learn.microsoft.com/en-us/windows/win32/direct3ddxgi/d3d10-graphics-programming-guide-dxgi) |
| DXGI and Direct3D 11 | COM vtable | `IDXGIAdapter::EnumOutputs` enumerates display outputs. `ID3D11VideoDevice::CreateCryptoSession` can set up hardware-backed protection when that path is selected. [DXGI overview](https://learn.microsoft.com/en-us/windows/win32/direct3ddxgi/d3d10-graphics-programming-guide-dxgi) · [D3D11 content protection](https://learn.microsoft.com/en-us/windows/win32/medfound/gpu-based-content-protection-d3d11) |
| `dxva2.dll` monitor control | Exported Win32 APIs | `GetPhysicalMonitorsFromHMONITOR`, `GetVCPFeatureAndVCPFeatureReply`, and `SetVCPFeature` are lower-priority candidates for DDC/CI monitor control. `SetVCPFeature` writes a monitor setting. [Microsoft monitor-control API](https://learn.microsoft.com/en-us/windows/win32/monitor/using-the-low-level-monitor-configuration-functions) |

### PE import findings

In the regular PE import table for the verified `widevinecdm.dll` version
`4.10.3112.0`, `user32.dll!EnumDisplayMonitors` and
`user32.dll!GetMonitorInfoW` are the only direct imports among the functions
listed above. The DLL has no import entries for `dxva2.dll`, `dxgi.dll`, or
`d3d11.dll`. The delay-load import directory is empty.

The DLL imports `LoadLibraryW`, `LoadLibraryExA`, `LoadLibraryExW`, and
`GetProcAddress` from `kernel32.dll`. It could load libraries at runtime
with the `LoadLibrary` family and resolve exports with `GetProcAddress`.
Whether it does so for these candidates during `Initialize()` remains
unverified.

COM calls dispatch through interface pointers, so the method names may be
absent from the DLL's import table. For OPM activity, record the request
type, physical output, and timestamp to distinguish a status query from a
protection change.
