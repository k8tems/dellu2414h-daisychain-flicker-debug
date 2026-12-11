# Pegasus debug formatter arguments

The live Pegasus program contained 114 references to
`stdp4320_debug_printf` at `FF00:0063`. The raw scan found 115 matching
instructions or byte sequences, including `0x421FF4`, which lacked a
live reference and stays out of the annotation batch. The 111 proposed
direct comments contain 141 parameter and format pairs. Seventy-one
proposals use a selector inferred from repeated matches in the same
diagnostic group. The proposal records this evidence separately from
selectors propagated along decoded control flow.

The remaining live sites are `0x405CF2`, where `4056:063F` has a
plausible string but the selector lacks independent corroboration, and
the two forwarding calls at `0x40C294` and `0x4297C8`. The wrapper
inventory recovered format candidates at 128 of their 159 caller sites.
The review retains these separately because the format at each forwarding
instruction depends on its caller.

Tuples reflect the stack order seen by the formatter. They can include
runtime memory expressions and values produced by preceding calls. Two
proposals have missing stack-word slots, and 18 contain words whose
origins are unresolved beyond the push register. Some `%s` arguments
take far pointers from runtime tables. This run did not establish any
constant strings for those variadic arguments.

At `0x4069DD` the live annotation contains these parameters above the
instruction:

```text
(0x0464, 0x4065, word ptr [BP+0x08])
(0x0481, 0x4065, zero_extend8([BP+0x06]))
```

The EOL comment contains the corresponding formats in the same order:

```text
"MODULE_SYSTEM::REQ_DEBUG(%d)"
"Unsupported Request(%d)"
```

The [review manifest](../artifacts/comment_review.json) contains the full
proposal and reasons for held sites. The [argument inventory](../artifacts/argument_inventory.json)
records the instruction paths and raw pushes. The
[in-memory verification](../artifacts/verification.json) checked all 111
pairs, repeated the operation to confirm idempotency, and confirmed that
existing note text survives. The full live batch remains pending.

Paste [apply_comments_inline.py](../apply_comments_inline.py) into the
PyGhidra console with the Pegasus program active. The script applies the
manifest to the active program, checks the bytes at each call address,
preserves existing note text, and writes
`artifacts/batch_application.json` with the actual readback.
