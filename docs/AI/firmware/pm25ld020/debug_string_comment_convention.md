# Debug string comment convention

Consult this convention when reviewing, adding, or updating Ghidra
comments for PM25LD020 debug formatter calls, including calls to
`debug_printf` at `FF00:0063`.

Add a `Format: "…"` line to the end-of-line comment at the callsite.
Quote the recovered string, preserve its whitespace and format
specifiers, and escape control characters such as `\n`. Preserve
existing comment text when adding a format annotation.

When different branches reach the same callsite with different format
strings, include the literal marker `<MULTIPLE BRANCHES>` in the comment
and list each distinct verified string on its own `Format:` line.
Each invocation uses the string supplied by the branch it took. If
several branches supply the same string, list it once.

For example, the branches reaching `0x4044F2` pass either of these
formats.

```text
<MULTIPLE BRANCHES>
Format: "Rx0 is Enabled"
Format: "Rx0 is disabled"
```

Trace the format argument along the incoming branches before adding the
comment. If an argument comes from the caller or a branch's format
cannot be resolved, record that limitation in the comment. See the
[debug formatter annotation experiment](../../../../experiments/pm25ld020_firmware/2026-12-10_222401_annotate_debug_printf_formats/docs/result_interpretation.md)
for examples and callsite evidence.
