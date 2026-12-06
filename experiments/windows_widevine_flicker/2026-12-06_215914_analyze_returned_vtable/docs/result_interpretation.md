# Flicker after the first OPM Configure call

`OPMGetVideoOutputsFromHMONITOR` returned the `IOPMVideoOutput`
interface used by the caller. In the debugger run, the experimenter saw
the flicker immediately after the first logged entry to
`IOPMVideoOutput::Configure`, before the second monitor's call to
`OPMGetVideoOutputsFromHMONITOR`. Later `Configure` calls in the same
run produced no reported flicker.
[Debugger trace](../artifacts/vtable_function_log.txt)

## Captured Configure request

The experimenter's debugger dump of the `Configure` argument at
`0x000000B52D7EDD18` contains a request to enable HDCP. The
`OPM_CONFIGURE_PARAMETERS` fields decode as follows.

| Buffer offset | Field | Captured value |
| --- | --- | --- |
| `0x10` | Command GUID | `9bb9327c-4eb5-4727-9f00-b42b0919c0da` (`OPM_SET_PROTECTION_LEVEL`) |
| `0x20` | Command sequence number | `0xB3E57D8E` |
| `0x24` | Payload size | `0x10` (16 bytes) |
| `0x28` | Protection type | `0x08` (`OPM_PROTECTION_TYPE_HDCP`) |
| `0x2C` | Protection level | `0x01` (`OPM_HDCP_ON`) |

The dump identifies the requested setting. Which logged hit supplied the
buffer, the return HRESULT, and the resulting link state were not
recorded in the trace.
[Windows SDK command GUID](https://github.com/microsoft/win32metadata/blob/main/generation/WinSDK/RecompiledIdlHeaders/um/opmapi.h#L81) ·
[Protection types](https://learn.microsoft.com/en-us/windows/win32/medfound/opm-protection-type-flags) ·
[HDCP protection levels](https://learn.microsoft.com/en-us/windows/win32/api/opmapi/ne-opmapi-opm_hdcp_protection_level)

## Address and binary provenance

- The `Configure` pointer is at vtable slot 7, byte offset `0x38`,
  for the x64 `IOPMVideoOutput` interface.
- The observed implementation is at `dxva2.dll + 0x5C00`. In the
  recorded session, the DLL base was `0x00007FF9D55D0000`, giving the
  absolute address `0x00007FF9D55D5C00`.
- The hashed file was the local x64 `C:\Windows\System32\dxva2.dll`,
  version `10.0.26100.9818`, size 211,736 bytes.
- SHA-256 `fdbecdc756a9d297f2a8faae5b1225e7087c6fd01909b98c5a6eaa8e8132b203`.

The slot offset describes the x64 interface layout. The DLL-relative
offset depends on the DLL build and implementation. The absolute
address also depends on the DLL load address. Resolve the live vtable
entry again when using another build or implementation.
