# Paste these lines into the PyGhidra console with the intended program active.
from pathlib import Path
from runpy import run_path
from ghidra.util.task import TaskMonitor

comments_script = Path("E:/Projects/dellu2414h-daisychain-flicker-debug/experiments/pegasus_appwithboot/2026-12-11_173821_annotate_debug_printf_arguments/apply_comments.py")
apply_debug_comments = run_path(str(comments_script))["main"]
apply_debug_comments(currentProgram, comments_script, globals().get("monitor") or TaskMonitor.DUMMY)
