# DXVA2 breakpoint hit

The experimenter reported a successful breakpoint hit at
`dxva2!OPMGetVideoOutputsFromHMONITOR` while debugging the Widevine
initialization probe.

The hit establishes that execution reached the OPM export in this run.
The call stack and monitor behavior at the breakpoint were not recorded
in this report.

## DXVA2 export coverage

The experimenter reported extensive testing with logging breakpoints on all
39 named exports in the local x64 `dxva2.dll` using
[`log_opm_calls.txt`](../log_opm_calls.txt). During `CDM.Initialize()`,
the only export observed was `dxva2!OPMGetVideoOutputsFromHMONITOR`.
