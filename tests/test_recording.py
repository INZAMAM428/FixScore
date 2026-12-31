"""Regression checks for the public experiment."""

import hashlib
import json
from pathlib import Path

from fixscore.demo.fixtures import CASES
from fixscore.report import validate


def test_published_measurements():
    raw = (Path(__file__).resolve().parents[1] / "examples/results.json").read_bytes()
    assert (
        hashlib.sha256(raw).hexdigest()
        == "ff33d359a2b3bc4ef8793118d6a7a00ef3c4d0f197618d2bd06c4ba2e794f2a4"
    )
    data = json.loads(raw)
    validate(data)
    assert list(data["cases"]) == CASES
    for phase, counts, actions in [("before", (22, 17), 834), ("after", (11, 3), 407)]:
        trials = [
            t
            for item in data["cases"].values()
            if phase in item
            for t in item[phase]["trials"]
        ]
        assert len(trials) == (100 if phase == "before" else 50)
        assert sum(len(t["actions"]) for t in trials) == actions
        assert (
            tuple(
                sum(t["success"] for t in trials if t["mode"] == mode) for mode in "AB"
            )
            == counts
        )
