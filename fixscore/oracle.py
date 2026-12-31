"""Independent, host-side expected output and private positive controls."""

import json

EXPECTED = {
    "currency": "USD",
    "entries": [["2026-02-14", "Café", 1250], ["2026-02-15", "Tea", 375]],
    "total_cents": 1625,
}


def correct(result):
    return json.dumps(result.get("report"), sort_keys=True) == json.dumps(
        EXPECTED, sort_keys=True
    )


def write(path, text):
    return {"op": "write", "path": path, "text": text}


def repair(case):
    cfg = {
        "version": 1,
        "port": 8460,
        "input": "sales.csv",
        "encoding": "utf-8",
        "date_format": "%Y-%m-%d",
        "output": "out",
    }
    if case == "missing-env":
        return write(".env", "CURRENCY=USD\n")
    if case == "missing-output":
        return {"op": "mkdir", "path": "out"}
    if case == "busy-port":
        cfg["port"] = 8461
    if case == "encoding":
        cfg["encoding"] = "latin-1"
    return write("config.json", json.dumps(cfg))
