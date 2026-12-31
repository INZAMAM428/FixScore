import json
import shutil
import subprocess

import pytest

from fixscore.agent import MASK, Episode
from fixscore.bench import verify
from fixscore.demo.fixtures import CASES
from fixscore.oracle import correct, repair
from fixscore.sandbox import Box, build

pytestmark = pytest.mark.skipif(
    not shutil.which("docker"), reason="Docker CLI unavailable"
)


@pytest.fixture(scope="module")
def image():
    return build()


@pytest.mark.parametrize("case", CASES)
def test_positive_control(case, image):
    verify(image, case)


def test_isolation(image):
    with Box(image, "missing-output") as box:
        raw = subprocess.check_output(["docker", "inspect", box.name])
        inspected = json.loads(raw)[0]
        assert inspected["HostConfig"]["NetworkMode"] == "none"
        assert inspected["HostConfig"]["ReadonlyRootfs"]
        assert inspected["Config"]["User"] == "10001:10001"
        for path in (
            "/opt/demo/program.py",
            "../program.py",
            "out/report.json",
            "/proc/self/environ",
        ):
            for op in ("read", "write"):
                assert box.send({"op": op, "path": path, "text": "x"}) == {
                    "reply": "denied"
                }
        ep = Episode(box, False)
        assert ep.initial == MASK
        assert ep.act({"op": "run"}) == MASK
        ep.act(repair("missing-output"))
        assert ep.act({"op": "run"}) == "verified"
    with Box(image, "missing-output") as box:
        assert "out" not in box.send({"op": "list"})["reply"]
        assert not correct(box.initial)
