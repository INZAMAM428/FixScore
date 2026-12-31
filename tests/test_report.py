"""Protocol tests use clearly marked, temporary scripted policies, never published scores."""

import csv
import json
from contextlib import contextmanager
from unittest.mock import Mock

import pytest

from fixscore import bench, report
from fixscore.demo.fixtures import busy, prepare
from fixscore.demo.program import invoke
from fixscore.demo.worker import action


@pytest.fixture
def harness(tmp_path, monkeypatch):
    dirs = []

    @contextmanager
    def fake_box(image, case):
        root = tmp_path / str(len(dirs))
        root.mkdir()
        dirs.append(root)
        prepare(root, case)
        with busy(case):
            box = Mock(initial=invoke(root))
            box.send.side_effect = lambda req: action(root, req)
            yield box

    monkeypatch.setattr(bench, "Box", fake_box)
    monkeypatch.setattr(report, "Box", fake_box)
    model = Mock()
    model.name = "Scripted test only"

    def choose(system, user, seed, choices):
        if "01" in choices:
            return "01"
        if "directory out is missing" in user:
            return "I"
        return (
            next(k for k in "FOPQR" if k in choices)
            if set("FOPQR") & set(choices)
            else choices[-1]
        )

    model.choose.side_effect = choose
    return model


@pytest.fixture
def source(harness, tmp_path):
    return bench.run(
        "test", ["missing-output", "missing-env"], harness, "guided", 42, tmp_path
    )


def test_end_to_end_rewrite_and_replay(source):
    obj = json.loads(source.read_text())
    case = obj["cases"]["missing-output"]
    assert case["before"]["scores"]["label"] == "weak"
    assert case["after"]["scores"]["A"] == 5
    assert case["after"]["scores"]["B"] == 0
    a, b, p = report.discordance(case["after"]["trials"])
    assert (a, b, p) == (5, 0, 0.0625)
    assert {t["seed"] for t in case["before"]["trials"]}.isdisjoint(
        t["seed"] for t in case["after"]["trials"]
    )
    easy = obj["cases"]["missing-env"]
    assert easy["before"]["scores"]["label"] == "too easy to judge"
    assert "rewrite" not in easy
    report.replay(obj, "test")
    html = report.render(source)
    assert "__FIXSCORE_JSON__" not in html.read_text("utf8")
    with source.with_name("scores.csv").open(encoding="utf8", newline="") as f:
        assert len(list(csv.DictReader(f))) == 3


def test_script_data_is_escaped(source):
    obj = json.loads(source.read_text())
    obj["model"] = "</script><script>alert(1)</script>"
    source.write_text(json.dumps(obj))
    assert obj["model"] not in report.render(source).read_text("utf8")


@pytest.mark.parametrize(
    "fault", ["missing", "counts", "leak", "rewrite", "pair", "length", "state"]
)
def test_reject_modified_run(source, fault):
    obj = json.loads(source.read_text())
    item = obj["cases"]["missing-output"]
    side = item["before"]
    row = next(t for t in side["trials"] if t["mode"] == "B")
    if fault == "missing":
        side["trials"].pop()
    if fault == "counts":
        side["scores"]["A"] = 100
    if fault == "leak":
        next(r for r in row["actions"] if r["action"]["op"] == "run")["observation"] = (
            "secret"
        )
    if fault == "rewrite":
        item["rewrite"] = "unsupported claim"
    if fault == "pair":
        row["seed"] += 1
    if fault == "length":
        row["actions"] *= 3
    if fault == "state":
        obj["state"] = "incomplete"
    with pytest.raises(ValueError):
        report.validate(obj)


def test_request_errors_abort_without_scoring(harness, tmp_path):
    harness.choose.side_effect = TimeoutError()
    with pytest.raises(TimeoutError):
        bench.run("test", ["missing-env"], harness, "guided", 42, tmp_path)
    path = next(tmp_path.glob("*/results.json"))
    obj = json.loads(path.read_text())
    assert obj["state"] == "incomplete"
    assert not obj["cases"]["missing-env"]["before"]["trials"]
    with pytest.raises(ValueError):
        report.render(path)
