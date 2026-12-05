"""Write the manual annotation template."""

import yaml


def create(run, steps):
    path = run / "annotations.yaml"
    with path.open("x", encoding="utf-8") as output:
        yaml.safe_dump({"steps": {step: {"outcome": None} for step in steps}}, output, sort_keys=False)
