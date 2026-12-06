## Procmon activity during the CDM instance's `Initialize()` call

The only graphics-related activity Procmon recorded for probe PID `21956`
during `widevinecdm.dll`'s instance `Initialize()` call was 18 read-only
registry events. They formed two similar bursts, about 2 ms and 70 ms
after the call began. The events opened and queried
`HKLM\HARDWARE\DEVICEMAP\VIDEO\MaxObjectNumber` and opened the device
interface class for monitors, `{E6F07B5F-EE97-4A90-B076-33F57BF4EAA7}`.
Both attempts to open that class's `Properties` subkey returned
`NAME NOT FOUND`. [Microsoft monitor interface documentation](https://learn.microsoft.com/en-us/windows-hardware/drivers/install/guid-devinterface-monitor)

The timing places the reads inside the DLL call in the probe process.
The stored stack addresses and module records did not identify which API
issued them. The PID-filtered trace showed no registry writes or
`DeviceIoControl` events. Whether the call triggered HDCP or other display
driver activity remains unresolved.

- [Procmon CSV](../../dataset/procmon/2026-12-06_184427_889409/2026-12-06_184427_889409_procmon.csv)
- [Native PML](../../dataset/procmon/2026-12-06_184427_889409/2026-12-06_184427_889409_procmon.pml)
- [Probe stage log](../../dataset/procmon/2026-12-06_184427_889409/2026-12-06_184427_889409_21956_initialize.jsonl)
