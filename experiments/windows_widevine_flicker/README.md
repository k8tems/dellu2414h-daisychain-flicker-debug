# Windows Widevine flicker

The `dataset/` directory holds captured files that any experiment in this
folder can use. Experiments can refer to the same capture without keeping
a separate copy.

```text
dataset/
└── procmon/
    └── <capture timestamp>/
        ├── <capture timestamp>_procmon.pml
        └── <capture timestamp>_procmon.csv  (optional export)
```

Each timestamped folder represents one Procmon run. Open the native `.pml`
in Process Monitor, or use the optional `.csv` for tabular analysis.
The CSV has one row per Procmon event. To identify the Widevine startup
stage for an event, match its time and PID to the stage timestamps in the
experiment's JSONL log. Use the same time zone for both files.

The [local stage log for the shared capture](2026-12-06_165429_procmon/artifacts/real/2026-12-06_183313_003538/2026-12-06_183313_003538_28396_initialize.jsonl)
stays with the original experiment run.
