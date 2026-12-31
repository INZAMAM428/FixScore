"""Verify trial records and build a portable HTML report plus CSV summaries."""

import csv
import json
import math
from pathlib import Path

from .agent import LIMIT, MASK, Episode
from .bench import N, scores, verify
from .demo.fixtures import CASES
from .sandbox import Box


def validate(data):
    if data.get("state") != "complete" or not data.get("cases"):
        raise ValueError("An incomplete experiment cannot be scored.")
    for case, item in data["cases"].items():
        if case not in CASES:
            raise ValueError("Unknown benchmark case")
        diagnostic = item["diagnostic"]
        for phase in ["before", "after"]:
            if phase == "after":
                needs_retest = item["before"]["scores"]["label"] == "weak"
                if ("after" in item) != needs_retest or (
                    "rewrite" in item
                ) != needs_retest:
                    raise ValueError("Unexpected or missing rewrite experiment")
                if not needs_retest:
                    continue
                facts = diagnostic["facts"]
                if item["rewrite"] not in {
                    a + " " + b for a in facts for b in facts if a != b
                }:
                    raise ValueError("Unsupported rewrite")
            side = item[phase]
            trials = side["trials"]
            if len(trials) != N * 2 or scores(trials) != side["scores"]:
                raise ValueError("Summary differs from recorded trials")
            seeds = {}
            for t in trials:
                if t["seed"] != seeds.setdefault(t["pair"], t["seed"]):
                    raise ValueError("Pair seed mismatch")
                visible = (
                    diagnostic["message"] if phase == "before" else item["rewrite"]
                )
                if t["initial"] != (visible if t["mode"] == "A" else MASK):
                    raise ValueError("Incorrect initial observation")
                actions = t["actions"]
                if type(t["success"]) is not bool or not 1 <= len(actions) <= LIMIT:
                    raise ValueError("Invalid action trace")
                for i, record in enumerate(actions):
                    op = record["action"]["op"]
                    if op not in ("read", "list", "write", "mkdir", "run"):
                        raise ValueError("Unknown operation")
                    obs = record["observation"]
                    if (
                        op == "run"
                        and t["mode"] == "B"
                        and obs not in (MASK, "verified")
                    ):
                        raise ValueError("Hidden rerun leaked a diagnostic")
                    if (op == "run" and obs == "verified") != (
                        i == len(actions) - 1 and t["success"]
                    ):
                        raise ValueError("Success must end with a verified rerun")


def replay(data, image):
    """Replay the exact actions with a fresh networkless container per trial."""
    validate(data)
    for case, item in data["cases"].items():
        if verify(image, case) != item["diagnostic"]:
            raise ValueError(f"{case}: initial evidence changed")
        for phase in ["before", "after"]:
            if phase not in item:
                continue
            for t in item[phase]["trials"]:
                with Box(image, case) as box:
                    ep = Episode(
                        box,
                        t["mode"] == "A",
                        item.get("rewrite") if phase == "after" else None,
                    )
                    for step in t["actions"]:
                        ep.act(step["action"])
                    if (
                        ep.initial != t["initial"]
                        or ep.log != t["actions"]
                        or ep.success != t["success"]
                    ):
                        raise ValueError(
                            f"{case} {phase} {t['mode']}{t['pair']}: replay differs"
                        )
        print("Verified all recorded actions for", case, flush=True)


def discordance(trials):
    wins = {
        mode: {t["pair"] for t in trials if t["mode"] == mode and t["success"]}
        for mode in "AB"
    }
    a, b = len(wins["A"] - wins["B"]), len(wins["B"] - wins["A"])
    # Exact two-sided sign test conditional on discordant pairs.
    p = min(
        1, 2 * sum(math.comb(a + b, i) for i in range(min(a, b) + 1)) / 2 ** (a + b)
    )
    return a, b, p


def render(source):
    source = Path(source)
    data = json.loads(source.read_text(encoding="utf8"))
    validate(data)
    dest = source.parent
    with (dest / "scores.csv").open("w", encoding="utf8", newline="") as f:
        writer = csv.writer(f, lineterminator="\n")
        writer.writerow(
            [
                "case",
                "phase",
                "message",
                "A",
                "B",
                "trials_per_mode",
                "gain_pp",
                "label",
                "A_only",
                "B_only",
                "paired_p",
            ]
        )
        for case, item in data["cases"].items():
            for phase in ["before", "after"]:
                if phase not in item:
                    continue
                side = item[phase]
                s = side["scores"]
                msg = (
                    item["diagnostic"]["message"]
                    if phase == "before"
                    else item["rewrite"]
                )
                if msg.lstrip().startswith(("=", "+", "-", "@")):
                    msg = "'" + msg
                a, b, p = discordance(side["trials"])
                writer.writerow(
                    [
                        case,
                        phase,
                        msg,
                        s["A"],
                        s["B"],
                        s["n"],
                        s["gain_pp"],
                        s["label"],
                        a,
                        b,
                        p,
                    ]
                )
                side["paired"] = {"a": a, "b": b, "p": p}
    template = Path(__file__).with_name("template.html").read_text("utf8")
    payload = json.dumps(data, separators=(",", ":")).replace("<", "\\u003c")
    path = dest / "report.html"
    path.write_text(template.replace("__FIXSCORE_JSON__", payload), encoding="utf8")
    return path
