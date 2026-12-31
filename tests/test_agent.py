import json
from contextlib import contextmanager
from unittest.mock import Mock

import pytest

from fixscore.agent import MASK, Episode, solve
from fixscore.bench import experiment, rewrite, scores
from fixscore.demo.fixtures import CASES, busy, prepare
from fixscore.demo.program import invoke
from fixscore.demo.worker import action
from fixscore.oracle import repair
from fixscore.sandbox import command


class TestBox:
    __test__ = False

    def __init__(self, root):
        self.root = root
        self.initial = invoke(root)

    def send(self, request):
        return action(self.root, request)


@pytest.mark.parametrize("case", CASES)
def test_same_operations_and_limit(tmp_path, case):
    prepare(tmp_path, case)
    with busy(case):
        box = TestBox(tmp_path)
        ep = Episode(box, False, "private text")
        assert ep.initial == MASK
        for _ in range(10):
            assert ep.act({"op": "run"}) == MASK
        with pytest.raises(RuntimeError):
            ep.act(repair(case))
        assert box.initial["message"] not in json.dumps(ep.log)
        assert "private text" not in json.dumps(ep.log)
        assert Episode(box, True).initial == box.initial["message"]
        ep = Episode(box, True, "new diagnostic")
        assert ep.initial == ep.act({"op": "run"}) == "new diagnostic"
        ep.act(repair(case))
        assert ep.act({"op": "run"}) == "verified"


@pytest.mark.parametrize(
    ("case", "choice"), list(zip(CASES, "ABCDEFGHIJ", strict=True))
)
def test_guided_fixes_still_use_only_workspace_actions(tmp_path, case, choice):
    prepare(tmp_path, case)
    with busy(case):
        model = Mock()
        model.choose.return_value = choice
        result = solve(model, TestBox(tmp_path), False, 42, "guided")
        assert result["success"]
        assert len(result["actions"]) <= 4
        assert result["actions"][-1]["action"] == {"op": "run"}
        assert MASK in model.choose.call_args.args[1]


def test_free_fixer_cannot_read_implementation_or_get_hidden_diagnostics(tmp_path):
    prepare(tmp_path, "missing-env")
    model = Mock()
    model.ask.side_effect = [
        {"op": "read", "path": "../program.py"},
        {"op": "run"},
        repair("missing-env"),
        {"op": "run"},
    ]
    result = solve(model, TestBox(tmp_path), False, 100, "free")
    assert result["success"]
    assert result["actions"][0]["observation"] == {"reply": "denied"}
    assert result["actions"][1]["observation"] == MASK
    for call in model.ask.call_args_list:
        assert "Environment incomplete." not in str(call)
        assert "missing-env" not in str(call)


def test_changed_diagnostic_never_reuses_stale_hint(tmp_path):
    prepare(tmp_path, "missing-env")
    ep = Episode(TestBox(tmp_path), True, "set currency")
    ep.act({"op": "write", "path": "config.json", "text": "{"})
    assert ep.act({"op": "run"}) == "Invalid configuration."


def test_bad_output_and_stale_report_are_rejected(tmp_path):
    prepare(tmp_path, "missing-env")
    ep = Episode(TestBox(tmp_path), True)
    ep.act({"op": "write", "path": ".env", "text": "CURRENCY=JPY"})
    assert ep.act({"op": "run"}) == MASK
    assert not ep.success
    assert (tmp_path / "out/report.json").is_file()
    ep.act({"op": "write", "path": ".env", "text": ""})
    assert ep.act({"op": "run"}) == "Environment incomplete."
    assert not (tmp_path / "out/report.json").exists()


@pytest.mark.parametrize(
    "path",
    [
        "../config.json",
        "/opt/demo/fixtures.py",
        "out/report.json",
        "/proc/self/cmdline",
        "program.py",
        "config.json/..",
        "./sales.csv",
    ],
)
def test_file_boundary(tmp_path, path):
    for op in ["read", "write", "mkdir"]:
        assert action(tmp_path, {"op": op, "path": path, "text": "bad"}) == {
            "reply": "denied"
        }


def test_container_flags():
    cmd = command("test", "image")
    assert {
        "--read-only",
        "--network=none",
        "--cap-drop=ALL",
        "--user=10001:10001",
    } <= set(cmd)
    assert not {"--privileged", "-v", "--mount", "-e"} & set(cmd)


def test_rewriter_uses_only_known_facts():
    model = Mock()
    model.choose.return_value = "20"
    evidence = {"message": "x", "facts": ["foo", "bar", "baz"]}
    assert rewrite(model, evidence, 1) == "baz foo"
    assert json.loads(model.choose.call_args.args[1]) == {
        "0": "foo",
        "1": "bar",
        "2": "baz",
    }
    model.choose.return_value = "invented"
    with pytest.raises(ValueError):
        rewrite(model, evidence, 2)


@pytest.mark.parametrize(
    ("a", "b", "gain", "label"),
    [
        (5, 0, 100, "helpful"),
        (0, 3, -60, "weak"),
        (2, 1, 20, "weak"),
        (0, 4, -80, "too easy to judge"),
    ],
)
def test_scores_and_incomplete_pair(a, b, gain, label):
    rows = [
        {"mode": mode, "pair": i, "success": i <= n}
        for mode, n in [("A", a), ("B", b)]
        for i in range(1, 6)
    ]
    assert scores(rows) == {"A": a, "B": b, "n": 5, "gain_pp": gain, "label": label}
    with pytest.raises(ValueError):
        scores(rows[:-1])


def test_pairs_are_fresh_randomized_and_seed_matched(tmp_path, monkeypatch):
    seen = []

    @contextmanager
    def box(image, case):
        root = tmp_path / str(len(seen))
        root.mkdir()
        seen.append(root)
        prepare(root, case)
        yield TestBox(root)

    monkeypatch.setattr("fixscore.bench.Box", box)
    with box("test", "missing-env") as control:
        d = control.initial
    m = Mock()
    m.choose.return_value = "F"
    trials = []
    s = experiment("img", "missing-env", d, m, 42, "guided", records=trials)
    assert len(seen) == 11 and s["B"] == s["A"] == 5
    assert {t["mode"] for t in trials[::2]} == {"A", "B"}
    for a, b in zip(trials[::2], trials[1::2], strict=True):
        assert a["pair"] == b["pair"] and a["seed"] == b["seed"]
        assert a["mode"] != b["mode"]
