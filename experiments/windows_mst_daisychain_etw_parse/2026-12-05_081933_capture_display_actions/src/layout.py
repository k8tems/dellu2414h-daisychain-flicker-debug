"""Own run, action, and output directory naming."""

import re
from datetime import datetime

from .utils import GROUP, ROOT

TEST_OUTPUT = ROOT / "test" / "artifacts"
SHARED_CAPTURE = GROUP / "capture"
STEP_NAME = re.compile(r"\d{3,}_(dp12_enable|thumbnail|dp12_disable)\Z")


def create_run(root, suffix):
    destination = root / f"{datetime.now():%Y-%m-%d_%H%M%S_%f}_{suffix}"
    destination.mkdir(parents=True)
    return destination


def create_step(run, index, action):
    path = run / f"{index:03d}_{action}"
    path.mkdir()
    return path
