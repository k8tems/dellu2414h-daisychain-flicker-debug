# Ghidra script conventions

## Scripts pasted into the PyGhidra console

Scripts intended for copy and paste into the PyGhidra console in Ghidra's
UI must be paste-ready. Every nonblank, non-comment line should be a
complete Python command. A console paste may submit each line individually,
so avoid indented blocks, nested function definitions, and expressions that
span multiple lines.

For address-by-address review, put the addresses in a list and use an
iterator. For a long list, use separate complete `addresses += [...]`
commands.

```python
addresses = [0x4001D2, 0x400F27, 0x400FAA]
jumps = map(goTo, map(toAddr, addresses))
gen = lambda jumps=jumps: next(jumps, None)
```

Paste the setup once, then call `gen()` to jump to one address at a time.
It returns `None` after the last address. When checking paste behavior,
submit the example one line at a time as the console would. Compiling the
whole example as a Python file only checks file-level syntax.
[Flow-override review example](../../../experiments/pegasus_appwithboot/2026-12-11_163741_inventory_flow_overrides/review_flow_overrides.py)

## Scripts run as files or from outside Ghidra

The paste-ready requirement applies only to scripts intended for direct
paste into the PyGhidra console. Scripts run as files from Ghidra's Script
Manager and scripts that interact with the Ghidra UI externally can use
ordinary Python structure, including multiline expressions, functions, and
loops.
