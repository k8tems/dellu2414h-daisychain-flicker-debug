# DXVA2 breakpoint hit

The experimenter reported a successful breakpoint hit at
`dxva2!OPMGetVideoOutputsFromHMONITOR` while debugging the Widevine
initialization probe.

The hit establishes that execution reached the OPM export in this run.
The call stack and monitor behavior at the breakpoint were not recorded
in this report.
