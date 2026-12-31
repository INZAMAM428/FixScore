"""Command line for isolated diagnostic experiments."""

import argparse
import json
import subprocess
from pathlib import Path

from .bench import run, verify
from .demo.fixtures import CASES
from .model import Model
from .report import render, replay
from .sandbox import build


def execute():
    p = argparse.ArgumentParser(prog="fixscore", description=__doc__)
    sub = p.add_subparsers(dest="command", required=True)
    sub.add_parser("verify", help="Validate every fault and known repair in Docker")
    test = sub.add_parser("run", help="Run paired experiments with a model")
    test.add_argument("--cases", nargs="+", choices=CASES, default=CASES)
    test.add_argument("--profile", choices=["guided", "free"], default="guided")
    test.add_argument("--seed", type=int, default=42)
    test.add_argument("--out", type=Path, default=Path("runs"))
    for name, description in [
        ("report", "Rebuild HTML and CSV from a completed run"),
        ("replay", "Verify all recorded actions in Docker without a model"),
    ]:
        sub.add_parser(name, help=description).add_argument("results", type=Path)
    opts = p.parse_args()
    if opts.command == "report":
        print(render(opts.results))
        return
    if opts.command == "replay":
        replay(json.loads(opts.results.read_text("utf8")), build())
        return
    if opts.command == "verify":
        image = build()
        for case in CASES:
            print(case, verify(image, case)["message"], "→ verified")
        return
    if len(set(opts.cases)) != len(opts.cases) or not 0 <= opts.seed <= 2**30:
        p.error("Use distinct cases and a seed from 0 through 1073741824.")
    model = Model()
    path = run(build(), opts.cases, model, opts.profile, opts.seed, opts.out)
    print("Saved", path)
    print("Report", render(path))


def main():
    try:
        execute()
    except KeyboardInterrupt:
        raise SystemExit("Stopped. Partial runs are unscored.") from None
    except FileNotFoundError as exc:
        if exc.filename == "docker":
            raise SystemExit(
                "Docker is required for verification and trials. Start Docker with Linux containers."
            ) from None
        raise SystemExit(f"Missing file: {exc.filename}") from None
    except (
        OSError,
        RuntimeError,
        ValueError,
        KeyError,
        TypeError,
        IndexError,
        subprocess.SubprocessError,
    ) as exc:
        raise SystemExit(f"FixScore stopped ({type(exc).__name__}): {exc}") from None


if __name__ == "__main__":
    main()
