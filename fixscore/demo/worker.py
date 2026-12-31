"""Private line protocol. Only the host harness communicates with this worker."""

import json
import sys
from pathlib import Path

from .fixtures import busy, prepare
from .program import invoke

FILES = ("config.json", "config.example.json", ".env", "sales.csv", "input.csv")
LIMIT = 4096


def action(root, request):
    op = request.get("op")
    path = request.get("path")
    if op == "run":
        return invoke(root)
    if op == "list":
        return {
            "reply": sorted(
                f.name for f in root.iterdir() if f.name in FILES or f.name == "out"
            )
        }
    if op == "mkdir" and path == "out":
        (root / "out").mkdir(exist_ok=True)
        return {"reply": "ok"}
    if path not in FILES or op not in ("read", "write"):
        return {"reply": "denied"}
    file = root / path
    if file.is_symlink():
        return {"reply": "denied"}
    if op == "read":
        if not file.is_file():
            return {"reply": "missing"}
        data = file.read_bytes()
        try:
            return {"reply": data.decode("utf8")}
        except UnicodeDecodeError:
            return {"reply": data.decode("latin-1"), "view": "latin-1"}
    text = request.get("text")
    if not isinstance(text, str) or len(text.encode("utf8")) > LIMIT:
        return {"reply": "invalid text"}
    file.write_bytes(text.encode("utf8"))
    return {"reply": "ok"}


def main():
    root = Path("/work")
    case = json.loads(input())["case"]
    prepare(root, case)
    with busy(case):
        print(json.dumps(invoke(root)), flush=True)
        for line in sys.stdin:
            try:
                reply = action(root, json.loads(line))
            except (ValueError, OSError, RecursionError):
                reply = {"reply": "invalid action"}
            print(json.dumps(reply), flush=True)


if __name__ == "__main__":
    main()
