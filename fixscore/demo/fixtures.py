"""Synthetic inputs. All fault injection happens inside the container."""

import json
import socket
from contextlib import contextmanager

from .program import CONFIG

SALES = "date,item,cents\n2026-02-14,Café,1250\n2026-02-15,Tea,375\n"
CASES = [
    "missing-config",
    "typo",
    "text-number",
    "busy-port",
    "missing-input",
    "missing-env",
    "wrong-date",
    "encoding",
    "missing-output",
    "version",
]


@contextmanager
def busy(case):
    with socket.socket() as blocker:
        if case == "busy-port":
            blocker.bind(("127.0.0.1", 8460))
            blocker.listen(1)
        yield


def prepare(root, case):
    if case not in CASES:
        raise ValueError("Unknown fixture")
    config = CONFIG.copy()
    if case == "typo":
        config["prot"] = config.pop("port")
    if case == "text-number":
        config["port"] = "8460"
    if case == "missing-input":
        config["input"] = "input.csv"
    if case == "wrong-date":
        config["date_format"] = "%d/%m/%Y"
    if case == "version":
        config["version"] = 2
    if case != "missing-config":
        (root / "config.json").write_text(json.dumps(config), "utf8")
    (root / "config.example.json").write_text(json.dumps(CONFIG), "utf8")
    (root / "sales.csv").write_bytes(
        SALES.encode("latin-1" if case == "encoding" else "utf8")
    )
    (root / ".env").write_text(
        "" if case == "missing-env" else "CURRENCY=USD\n", "utf8"
    )
    if case != "missing-output":
        (root / "out").mkdir()
