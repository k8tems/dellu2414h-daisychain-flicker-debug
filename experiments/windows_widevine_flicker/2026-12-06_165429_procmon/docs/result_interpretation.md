# Procmon CLI test capture

On December 6, 2026 at 17:23 JST, the elevated CLI runner started Procmon
4.13, ran the standalone Widevine probe on interface 11, and stopped the
capture after the probe exited. The native PML backing file was
**402,653,184 bytes (384 MiB)**. The test retained the PML and the probe's
JSONL stage log.

- [Native PML capture](../artifacts/test/2026-12-06_172315_091186/2026-12-06_172315_091186_procmon.pml)
- [Probe stage log](../artifacts/test/2026-12-06_172315_091186/2026-12-06_172316_109099_27640_initialize.jsonl)

The probe logged `CDM.Initialize` from 17:23:25.163 to 17:23:25.436 JST and
received `OnInitialized(true)`. This tested the capture workflow and file
size. Monitor behavior was unobserved for this run, and the PML event
contents remain unexamined.

The first attempts hit the existing-session check. The successful test ran
after the existing Procmon session was closed.
