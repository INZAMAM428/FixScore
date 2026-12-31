"""Command line for isolated diagnostic experiments."""

import argparse
from pathlib import Path

from .bench import run, verify
from .demo.fixtures import CASES
from .model import Model
from .sandbox import build


def main():
    p = argparse.ArgumentParser(prog="fixscore", description=__doc__)
    sub = p.add_subparsers(dest="command", required=True)
    sub.add_parser("verify", help="Validate every fault and known repair in Docker")
    test = sub.add_parser("run", help="Run paired experiments with a model")
    test.add_argument("--cases", nargs="+", choices=CASES, default=CASES)
    test.add_argument("--profile", choices=["guided", "free"], default="guided")
    test.add_argument("--seed", type=int, default=42)
    test.add_argument("--out", type=Path, default=Path("runs"))
    opts = p.parse_args()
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


if __name__ == "__main__":
    main()
