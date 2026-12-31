"""Matched seeds, randomized arm order and independent masked retests."""

import json
import random
import uuid
from datetime import datetime, timezone
from pathlib import Path

from .agent import solve
from .oracle import correct, repair
from .sandbox import Box

N = 5


def verify(image, case):
    with Box(image, case) as box:
        if box.send(repair(case)).get("reply") != "ok" or not correct(
            box.send({"op": "run"})
        ):
            raise RuntimeError(f"Positive control failed for {case}")
        return box.initial


def rewrite(model, diagnostic, seed):
    facts = diagnostic["facts"]
    # Extractive generation: only select and order sentences from this failure.
    options = {str(i): s for i, s in enumerate(facts)}
    choices = [a + b for a in options for b in options if a != b]
    result = model.choose(
        "Edit a diagnostic for a developer. Choose two distinct sentence IDs, most useful first. Include the specific cause and an actionable next step. Return their two digits in order.",
        json.dumps(options),
        seed,
        choices,
    )
    if result not in choices:
        raise ValueError("Rewrite was not grounded")
    return " ".join(options[k] for k in result)


def scores(trials):
    counts = {k: sum(t["success"] for t in trials if t["mode"] == k) for k in "AB"}
    for k in counts:
        if sorted(t["pair"] for t in trials if t["mode"] == k) != list(range(1, N + 1)):
            raise ValueError("Incomplete experiment")
    diff = counts["A"] - counts["B"]
    label = (
        "too easy to judge" if counts["B"] >= 4 else "weak" if diff <= 1 else "helpful"
    )
    return {**counts, "n": N, "gain_pp": 100 * diff // N, "label": label}


def experiment(
    image,
    case,
    diagnostic,
    model,
    seed,
    profile,
    revised=None,
    checkpoint=lambda: None,
    records=None,
):
    trials = [] if records is None else records
    rng = random.Random(seed)
    for pair in range(1, N + 1):
        order = ["A", "B"]
        rng.shuffle(order)
        trial_seed = rng.randrange(1, 2**30)
        for mode in order:
            with Box(image, case) as box:
                if box.initial != diagnostic:
                    raise RuntimeError("Unstable initial failure")
                result = solve(model, box, mode == "A", trial_seed, profile, revised)
            trials.append({"mode": mode, "pair": pair, "seed": trial_seed, **result})
            checkpoint()
    return scores(trials)


def run(image, cases, model, profile, seed, folder):
    folder = Path(folder) / uuid.uuid4().hex
    folder.mkdir(parents=True)
    path = folder / "results.json"
    data = {
        "state": "running",
        "model": model.name,
        "profile": profile,
        "seed": seed,
        "image": image,
        "started": datetime.now(timezone.utc).isoformat(),
        "cases": {},
    }

    def checkpoint():
        tmp = path.with_suffix(".tmp")
        tmp.write_text(
            json.dumps(data, ensure_ascii=True, separators=(",", ":")) + "\n",
            encoding="utf8",
        )
        tmp.replace(path)

    print(path, flush=True)
    try:
        checks = {case: verify(image, case) for case in cases}
        for i, case in enumerate(cases):
            evidence = checks[case]
            item = data["cases"][case] = {
                "diagnostic": evidence,
                "before": {"trials": []},
            }
            for phase in ["before", "after"]:
                changed = phase == "after"
                phase_seed = seed + i * 1000 + int(changed) * 100
                if changed:
                    if item["before"]["scores"]["label"] != "weak":
                        break
                    item["rewrite"] = rewrite(model, evidence, phase_seed)
                    item["after"] = {"trials": []}
                side = item[phase]
                side["scores"] = experiment(
                    image,
                    case,
                    evidence,
                    model,
                    phase_seed,
                    profile,
                    item.get("rewrite"),
                    checkpoint,
                    side["trials"],
                )
                print(case, phase, side["scores"], flush=True)
                checkpoint()
        data["state"] = "complete"
    except BaseException:
        data["state"] = "incomplete"
        raise
    finally:
        checkpoint()
    return path
