import pytest

from fixscore.demo.fixtures import CASES, busy, prepare
from fixscore.demo.program import invoke
from fixscore.demo.worker import action
from fixscore.oracle import correct, repair


@pytest.mark.parametrize("case", CASES)
def test_broken_then_repaired(tmp_path, case):
    prepare(tmp_path, case)
    with busy(case):
        first = invoke(tmp_path)
        assert "message" in first and len(first["facts"]) >= 2
        assert first == invoke(tmp_path)
        assert action(tmp_path, repair(case))["reply"] == "ok"
        assert correct(invoke(tmp_path))


def test_exit_zero_is_insufficient(tmp_path):
    prepare(tmp_path, "missing-config")
    action(tmp_path, repair("missing-config"))
    (tmp_path / "sales.csv").write_text("date,item,cents\n")
    result = invoke(tmp_path)
    assert "report" in result and not correct(result)
