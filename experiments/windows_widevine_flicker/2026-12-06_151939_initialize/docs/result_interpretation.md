# Monitor blackout during Widevine initialization

Calling the Widevine instance's `Initialize()` method in the standalone
Python probe reproduced the monitor blackout.

The internal operation within `Initialize()` that caused the blackout
is still unknown.

[Run log](../artifacts/2026-12-06_152255_613135_7644_initialize.jsonl)
