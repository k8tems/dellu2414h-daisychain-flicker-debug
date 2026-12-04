# DxgKrnl activity around the candidate blackout

`compare_windows.py` ran with DuckDB 2.0.1 on the shared Parquet export.
Times are relative to the ETW session header. The 14–16 s search window
came from the name of a saved export and has yet to be aligned with the
visible blackout.

| Trace time | DxgKrnl rows | Dwm-Core rows |
| --- | ---: | ---: |
| 12–14 s | 14,295 | 3,872 |
| 14–16 s | 13,245 | 3,847 |
| 16–18 s | 170,578 | 166,495 |

The largest change in the inspected interval starts just after 16 s. At
16.4148906 s, a DxgKrnl payload names `DdiSetTimingsFromVidPn`, followed
immediately by records naming `DmmMiniportInterfaceQueryVidPnInterface`.
Dwm-Core has no recorded events in either of the 100 ms bins beginning at
16.5 and 16.6 s. Both providers then show a burst of activity beginning
in the 16.8 s bin, including DxgKrnl payloads naming VidPn and topology
operations. The recorded timing operation and subsequent burst make this
interval worth aligning against the video. Aggregate provider counts alone
cannot show when a given monitor stopped displaying frames.

The text search also finds `RESET` before and during the candidate window.
Those matches are scheduler records with the reason
`DXGKETW_UPDATE_CONTEXT_RUNNING_TIME_REASON_RESET`. Their presence alone
does not establish a display-driver reset or TDR. The display-path records
also leave the physical trigger unresolved.

The ETW session header reports 129,304 lost events. A lost event is a record
the trace did not save, for example when trace buffers fill faster than
they can be drained. The count covers the entire capture and gives no timing
information. The empty Dwm-Core bins therefore cannot by themselves
distinguish a compositor interruption from missing trace records.
[Microsoft ETW documentation](https://learn.microsoft.com/en-us/windows/win32/etw/about-event-tracing)

Evidence is saved in [window totals](../artifacts/window_summary.json),
[event counts](../artifacts/event_counts.csv),
[100 ms activity](../artifacts/activity_100ms.csv), and
[timestamped payload matches](../artifacts/diagnostic_text_matches.csv).
