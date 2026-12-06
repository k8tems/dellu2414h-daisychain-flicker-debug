# Standalone HDCP enable

## Objective

Determine whether the first HDCP-enable request can reproduce the display
flicker independently of Widevine. The [preceding debugger experiment](../../2026-12-06_215914_analyze_returned_vtable/docs/result_interpretation.md)
observed flicker after the first `Configure` entry and captured an
`OPM_SET_PROTECTION_LEVEL` request for `OPM_HDCP_ON`.

## Inputs and environment

Use Windows 10 or later, x64 CPython, the system `dxva2.dll`, and the monitor mapped
to `\\.\DISPLAY1` in the observed call sequence. The source experiment
is linked above. The [standalone monitor query](../../2026-12-06_211017_standalone_opm_monitor_query/query_opm_outputs.py)
supplied the Win32 monitor and OPM method layout. There are no copied
helpers or repository binary inputs.

## Procedure

Resolve the current monitor handle and open the first returned
`IOPMVideoOutput` with OPM semantics. Perform the documented
`StartInitialization` and `FinishInitialization` handshake, query the
connector type observed in the debugger, then issue one authenticated
`Configure` request with protection type HDCP and level ON. Log each
HRESULT and stop after the first configuration attempt. Release the
output interfaces and their returned array on exit.

Run [enable_hdcp.py](../enable_hdcp.py) from the experiment directory.

```powershell
$probeStamp = Get-Date -Format 'yyyy-MM-dd_HHmmss'
python -B .\enable_hdcp.py | Tee-Object -FilePath "artifacts/${probeStamp}_hdcp_enable.txt"
```

Pass `--stop-before-configure` to verify the handshake and prepare the
command without sending it. The probe reproduces the decoded connector
query and the decoded enable command. The debugger trace showed another
status call whose request was not identified.

The returned NVIDIA PKCS#7 chain contains an expired OPM driver
certificate. For this experiment, Windows validates the signatures and
constraints at 2007-01-01 UTC, a date within the captured chain's
validity period. The chain engine trusts only the Microsoft Digital
Media Authority 2005 public key pinned in [opm_crypto.py](../opm_crypto.py).
The probe also requires the OPM usage on the leaf. The validation date
and root store apply only to this process.

Save the console transcript under `artifacts/` and record whether the
display visibly flickers. If an earlier step fails, record its HRESULT
and the stage where the run stopped.

[Microsoft OPM handshake and command example](https://learn.microsoft.com/en-us/windows/win32/medfound/opm-example-code)
