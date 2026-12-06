# Per-stage Procmon capture test

The live test produced four PID-filtered PMLs for probe PID `8796`.
The probe ran without elevation and reported `OnInitialized(true)`.
All four CSVs were written after `DeinitializeCdmModule` ended and
each export matched its PML's event count.

| Startup call | Recorded events |
| --- | ---: |
| [`InitializeCdmModule_4`](../artifacts/2026-12-06_195453_202735/InitializeCdmModule_4/InitializeCdmModule_4.csv) | 0 |
| [`GetCdmVersion`](../artifacts/2026-12-06_195453_202735/GetCdmVersion/GetCdmVersion.csv) | 81 |
| [`CreateCdmInstance`](../artifacts/2026-12-06_195453_202735/CreateCdmInstance/CreateCdmInstance.csv) | 100 |
| [`CDM.Initialize`](../artifacts/2026-12-06_195453_202735/CDM.Initialize/CDM.Initialize.csv) | 100 |

The module-init CSV contains only its header because its source PML has
zero events. The overall procedure inserted about 15–17 seconds between
captured calls in this run, including the Procmon and UAC handoffs.
The test verifies capture separation and deferred CSV export. Monitor
behavior was unobserved.

[Probe stage log](../artifacts/2026-12-06_195453_202735/2026-12-06_195453_202735_8796_initialize.jsonl)
