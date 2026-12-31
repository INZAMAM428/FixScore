"""API contract tests. The fake transport never opens a network socket."""

import io
import json
import os
from unittest.mock import Mock

import pytest

from fixscore.agent import MASK, solve
from fixscore.model import Model


@pytest.fixture
def api(monkeypatch):
    for k in list(os.environ):
        if k.startswith("FIXSCORE_"):
            monkeypatch.delenv(k)
    monkeypatch.setenv("FIXSCORE_MODEL", "local-example")
    return monkeypatch


def response(text):
    return io.BytesIO(
        json.dumps({"choices": [{"message": {"content": text}}]}).encode()
    )


def test_hosted_key_is_sent_only_in_header(api):
    api.setenv("FIXSCORE_BASE_URL", "https://example.invalid/v1")
    with pytest.raises(ValueError):
        Model()
    api.setenv("FIXSCORE_API_KEY", "private-value")
    m = Model()
    m.http.open = Mock(return_value=response('{"choice":"G"}'))
    assert m.choose("plan", "evidence", 7, ["A", "G"]) == "G"
    req = m.http.open.call_args.args[0]
    assert req.get_header("Authorization") == "Bearer private-value"
    assert b"private-value" not in req.data
    assert json.loads(req.data)["seed"] == 7
    assert req.full_url == "https://example.invalid/v1/chat/completions"


def test_insecure_remote_and_remote_grammar_rejected(api):
    api.setenv("FIXSCORE_API_KEY", "unused")
    api.setenv("FIXSCORE_BASE_URL", "http://example.invalid")
    with pytest.raises(ValueError):
        Model()
    api.setenv("FIXSCORE_BASE_URL", "https://example.invalid")
    api.setenv("FIXSCORE_LLAMA_GRAMMAR", "1")
    with pytest.raises(ValueError):
        Model()


def test_constrained_loopback_codes(api):
    api.setenv("FIXSCORE_LLAMA_GRAMMAR", "1")
    m = Model()
    m.http.open = Mock(side_effect=[response("10"), response("21")])
    assert m.choose("edit", "facts", 7, ["01", "10"]) == "10"
    body = json.loads(m.http.open.call_args.args[0].data)
    assert body["grammar"] == 'root ::= "01" | "10"'
    assert "response_format" not in body
    with pytest.raises(ValueError):
        m.choose("edit", "facts", 7, ["01", "10"])


@pytest.mark.parametrize(
    "output",
    ['{"choice":"C"}', '{"choice":', '{"choice":null}', '{"choice":"A","extra":"B"}'],
)
def test_invalid_actions_abort(api, output):
    m = Model()
    m.http.open = Mock(return_value=response(output))
    with pytest.raises(ValueError):
        m.choose("plan", "evidence", 7, ["A", "B"])


def test_free_profile_stops_after_ten_reruns(api):
    m = Model()
    m.http.open = Mock(
        side_effect=[response('{"op":"run","path":"","text":""}') for _ in range(10)]
    )
    box = Mock(initial={"message": "SECRET details", "facts": ["hidden"]})
    box.send.return_value = box.initial
    out = solve(m, box, False, 23, "free")
    assert out["initial"] == MASK and not out["success"]
    assert len(out["actions"]) == box.send.call_count == 10
    for call in m.http.open.call_args_list:
        assert b"SECRET" not in call.args[0].data
        assert b"hidden" not in call.args[0].data
