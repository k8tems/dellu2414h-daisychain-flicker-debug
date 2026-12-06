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

## Capture context and stage timing test

At 18:02 JST, the revised runner started one Procmon capture through
the elevated helper. The probe logged `elevated: false` and completed
its native calls in 0.864 seconds. `CDM.Initialize` took about 283 ms,
reported `OnInitialized(true)`, and was followed by the queued
output-protection response and normal cleanup.

The native PML was **48,454,030 bytes (46.2 MiB)**. This run used no Procmon
filter and generated no CSV or XML exports. The file size applies to this
individual run. Monitor behavior was unobserved.

- [Native PML capture](../artifacts/test/2026-12-06_180227_082896/2026-12-06_180227_082896_procmon.pml)
- [Probe stage log](../artifacts/test/2026-12-06_180227_082896/2026-12-06_180227_082896_12224_initialize.jsonl)

## PID-filtered capture test

At 18:05 JST, the runner applied a PID include rule with **Drop Filtered
Events** before starting the probe. Reading the native PML event records
confirmed that all 218 events belonged to probe PID `9016`. Of these, 216
had call stacks. The PML was **959,448 bytes (937 KiB)**. The preceding
unfiltered capture contained 97,334 events from 309 PIDs and occupied
48,454,030 bytes.

The probe reported `OnInitialized(true)`. This run verified capture scope
and file size. Monitor behavior was unobserved. No CSV or XML export was
generated.

- [Native PML capture](../artifacts/test/2026-12-06_180513_619148/2026-12-06_180513_619148_procmon.pml)
- [Probe stage log](../artifacts/test/2026-12-06_180513_619148/2026-12-06_180513_619148_9016_initialize.jsonl)

## Optional export tests

The first exports inherited restrictive permissions from the helper control
directory. The helper now stages exports beside the PML so they inherit the
capture directory's permissions. Both retest exports were readable without
elevation. Each contained the full set of events in its PID-filtered PML.

| Format | Events | Export size | Retained PML size |
| --- | ---: | ---: | ---: |
| [CSV](../artifacts/test/2026-12-06_181026_275049/2026-12-06_181026_275049_procmon.csv) | 217 | 38,930 bytes | 928,519 bytes |
| [XML with stacks](../artifacts/test/2026-12-06_181009_855284/2026-12-06_181009_855284_procmon.xml) | 241, including 239 with stack frames | 4,239,352 bytes | 998,123 bytes |
