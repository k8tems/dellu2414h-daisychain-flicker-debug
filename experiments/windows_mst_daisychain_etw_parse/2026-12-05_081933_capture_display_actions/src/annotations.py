"""Write the manual annotation template and validate edited annotations."""

import math
import re

import yaml

STEP = re.compile(r"\d{3,}_(dp12_enable|thumbnail|dp12_disable)\Z")
OUTCOMES = ("flicker", "delayed_flicker", "blackout", "nothing", None)


class AnnotationLoader(yaml.SafeLoader):
    def construct_mapping(self, node, deep=False):
        result = {}
        for key_node, value_node in node.value:
            key = self.construct_object(key_node, deep=deep)
            if not isinstance(key, str) or key in result:
                raise ValueError(f"Invalid or duplicate annotation key: {key!r}")
            result[key] = self.construct_object(value_node, deep=deep)
        return result


def create(run, steps):
    path = run / "annotations.yaml"
    with path.open("x", encoding="utf-8") as output:
        yaml.safe_dump({"steps": {step: {"outcome": None} for step in steps}}, output, sort_keys=False)


def validate(run):
    path = run / "annotations.yaml"
    data = yaml.load(path.read_text(encoding="utf-8"), Loader=AnnotationLoader)
    if not isinstance(data, dict) or set(data) != {"steps"} or not isinstance(data["steps"], dict):
        raise ValueError("annotations.yaml must contain a steps mapping.")
    steps = data["steps"]
    expected = {item.name for item in run.iterdir() if item.is_dir() and STEP.fullmatch(item.name)}
    if set(steps) != expected:
        raise ValueError(f"Missing steps: {sorted(expected - steps.keys())}; unknown: {sorted(steps.keys() - expected)}")
    for name, value in steps.items():
        if not isinstance(value, dict) or "outcome" not in value or value["outcome"] not in OUTCOMES:
            raise ValueError(f"{name}: invalid outcome. Expected one of {OUTCOMES}.")
        if "delay_seconds" in value:
            delay = value["delay_seconds"]
            if type(delay) not in (float, int) or not math.isfinite(delay) or delay < 0:
                raise ValueError(f"{name}: delay_seconds must be a finite nonnegative number.")
    return len(steps)
