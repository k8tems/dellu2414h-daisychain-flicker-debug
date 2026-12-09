# Functions associated with Turbo186 segments 4000–4004

The [JSON function catalog](../artifacts/function_catalog.json) records
26 routines and alternate entry points. Each record includes the inferred
inputs and their locations, return behavior, description, confidence, and
standard-function match when supported. The snapshot and live excerpts preserve
the evidence for reviewing those judgments.
[Listing evidence](../artifacts/listing_evidence.json) ·
[Live spot checks](../artifacts/live_spot_checks.json)

The byte scan found 17 distinct immediate far destinations encoded with a CS
in the requested range. Fourteen use `4000` and three use `4003`. The catalog
adds seven entries associated through same-CS calls, copied code, or adjacent
near-call adapters, plus two early routine candidates with unresolved CS.
In total, 18 entries are assigned to
`4000`, six to `4003`, and two are unassigned. No immediate far destination
encoded `4001`, `4002`, or `4004`. The shifted segment bases are only
256 bytes apart, so the address alone cannot identify the executing CS.

The clearest matches are the near and far forms of `memcpy` and `memset`,
an overlap-safe far copy equivalent to `memmove`, a far `memcmp`, and the
context-save and restore pair corresponding to `setjmp` and `longjmp`.
The `memmove`-like routine returns a direction residue in AX. The `memcpy`-like
entry at `0x40011C` takes the source first, gets the count from CX, and
pops its two pointer arguments. Compiler runtime names for the arithmetic
helpers give operation matches with a different ABI. The original compiler
and symbol names remain unverified.
[Memory copy semantics](https://man7.org/linux/man-pages/man3/memcpy.3.html) ·
[Overlapping copy semantics](https://man7.org/linux/man-pages/man3/memmove.3.html) ·
[Context-save semantics](https://man7.org/linux/man-pages/man3/setjmp.3.html) ·
[GCC arithmetic routine semantics](https://gcc.gnu.org/onlinedocs/gccint/Integer-library-routines.html)

Eight Ghidra entries were identified as splits or overlaps. For example,
`0x400161` is inside the unsigned division helper, and the two apparent
incoming calls are actually near jumps to `0x410161`. At `0x40067A` the
opposite happened. The byte stream shows a real far-called service routine
whose code was split in the analyzed listing. Unresolved indirect targets
and unreferenced code can still affect segment coverage.
