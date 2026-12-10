# Debug string comment convention

Consult this convention when reviewing, adding, or updating Ghidra
comments for PM25LD020 debug formatter calls, including calls to
`debug_printf` at `FF00:0063`.

Put the recovered string in double quotes in the end-of-line comment
at the callsite. Preserve its whitespace and format specifiers, and
escape control characters such as `\n`. Preserve other comment text
when adding or updating the quoted string.

When different branches reach the same callsite with different format
strings, include the literal marker `<MULTIPLE BRANCHES>` in the comment
and list each distinct verified string in double quotes on its own line.
Each invocation uses the string supplied by the branch it took. If
several branches supply the same string, list it once.

For example, the branches reaching `0x4044F2` pass either of these
formats.

```text
<MULTIPLE BRANCHES>
"Rx0 is Enabled"
"Rx0 is disabled"
```

Trace the format argument along the incoming branches before adding the
comment. If an argument comes from the caller or a branch's format
cannot be resolved, record that limitation in the comment. See the
[debug formatter annotation experiment](../../../../experiments/pm25ld020_firmware/2026-12-10_222401_annotate_debug_printf_formats/docs/result_interpretation.md)
for examples and callsite evidence.
