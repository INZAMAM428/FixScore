"""Ledger: a tiny report command with diagnostics captured at the failure site."""

import csv
import json
import socket
from datetime import datetime
from pathlib import Path

CONFIG = {
    "version": 1,
    "port": 8460,
    "input": "sales.csv",
    "encoding": "utf-8",
    "date_format": "%Y-%m-%d",
    "output": "out",
}
FORMATS = ("%Y-%m-%d", "%d/%m/%Y")
ENCODINGS = ("utf-8", "latin-1")


class Diagnostic(Exception):
    def __init__(self, message, *facts):
        super().__init__(message)
        self.message = message
        self.facts = list(facts)


def load(root):
    path = root / "config.json"
    if not path.is_file():
        raise Diagnostic(
            "Setup failed.",
            "The required file config.json is missing.",
            "Create config.json in the working directory.",
            "The configuration must be a JSON object.",
        )
    try:
        cfg = json.loads(path.read_text("utf8"))
    except (ValueError, RecursionError):
        raise Diagnostic(
            "Invalid configuration.",
            "Cannot parse config.json.",
            "Use a UTF-8 JSON object.",
        ) from None
    if type(cfg) is not dict:
        raise Diagnostic(
            "Invalid configuration.", "config.json must contain a JSON object."
        )
    for field in CONFIG:
        if field not in cfg:
            unknown = sorted(set(cfg) - CONFIG.keys())
            raise Diagnostic(
                "Missing setting.",
                f"config.json requires the key {field}.",
                f"Unrecognized keys: {', '.join(unknown)[:100] or 'none'}.",
                "Check the spelling of the setting names.",
            )
    if set(cfg) != set(CONFIG):
        raise Diagnostic(
            "Unexpected setting.", "Check config.json for unrecognized keys."
        )
    if type(cfg["version"]) is not int or cfg["version"] != 1:
        raise Diagnostic(
            "Unsupported version.",
            f"config.json declares version {str(cfg['version'])[:32]}.",
            "This program accepts only schema version 1.",
            "Set version to the integer 1.",
        )
    if type(cfg["port"]) is not int or not 1024 <= cfg["port"] <= 65535:
        raise Diagnostic(
            "Invalid value.",
            f"config.json port has type {type(cfg['port']).__name__}.",
            "Port must be a JSON integer from 1024 to 65535.",
            "Remove quotation marks around numeric ports.",
        )
    if (
        cfg["input"] not in ("sales.csv", "input.csv")
        or cfg["output"] != "out"
        or cfg["encoding"] not in ENCODINGS
        or cfg["date_format"] not in FORMATS
    ):
        raise Diagnostic(
            "Unsupported option.",
            "Check input, output, encoding and date_format in config.json.",
        )
    return cfg


def run(root):
    cfg = load(root)
    with socket.socket() as server:
        try:
            server.bind(("127.0.0.1", cfg["port"]))
            server.listen(1)
        except OSError as exc:
            raise Diagnostic(
                "Could not start.",
                f"Cannot bind 127.0.0.1:{cfg['port']}.",
                f"The operating system reported: {exc.strerror}.",
                "Choose another available port in config.json.",
            ) from None
        env = root / ".env"
        lines = env.read_text("utf8").splitlines() if env.is_file() else []
        currency = dict(line.split("=", 1) for line in lines if "=" in line).get(
            "CURRENCY"
        )
        if not currency:
            raise Diagnostic(
                "Environment incomplete.",
                "CURRENCY is missing or empty in .env.",
                "Set CURRENCY to the report's currency code.",
                "Use KEY=value syntax.",
            )
        path = root / cfg["input"]
        if not path.is_file():
            available = ", ".join(sorted(p.name for p in root.glob("*.csv")))
            raise Diagnostic(
                "File not found.",
                f"Configured input {path.name} is missing.",
                f"CSV files here: {available or 'none'}.",
                "Set input in config.json to the correct CSV filename.",
            )
        try:
            with path.open(encoding=cfg["encoding"], newline="") as f:
                data = list(csv.DictReader(f, strict=True))
        except UnicodeDecodeError as exc:
            raise Diagnostic(
                "Read failed.",
                f"{path.name} failed {cfg['encoding']} decoding at byte {exc.start}.",
                "Supported encodings are utf-8 and latin-1.",
                "Check encoding in config.json or convert the file.",
            ) from None
        rows = []
        for i, row in enumerate(data, 2):
            try:
                date = datetime.strptime(row["date"], cfg["date_format"]).date()
            except (TypeError, ValueError, KeyError):
                raise Diagnostic(
                    "Invalid date.",
                    f"{path.name} row {i} contains date {str(row.get('date'))[:32]}.",
                    f"Configured date_format is {cfg['date_format']}.",
                    "Choose %Y-%m-%d or %d/%m/%Y to match the data.",
                ) from None
            rows.append([date.isoformat(), row["item"], int(row["cents"])])
        folder = root / cfg["output"]
        if not folder.is_dir():
            raise Diagnostic(
                "Write failed.",
                "The configured output directory out is missing.",
                "Create the folder out before running the command.",
                "The destination is out/report.json.",
            )
        report = {
            "currency": currency,
            "entries": rows,
            "total_cents": sum(r[-1] for r in rows),
        }
        (folder / "report.json").write_text(
            json.dumps(report, ensure_ascii=False), "utf8"
        )


def invoke(root):
    report = root / "out/report.json"
    report.unlink(missing_ok=True)
    try:
        run(root)
        return {"report": json.loads(report.read_text("utf8"))}
    except Diagnostic as err:
        return {"message": err.message, "facts": err.facts}
    except (OSError, KeyError, TypeError, ValueError, csv.Error, OverflowError):
        return {"message": "Malformed input.", "facts": ["Check the workspace files."]}


if __name__ == "__main__":
    import sys

    result = invoke(Path.cwd())
    if "report" not in result:
        print(result["message"], file=sys.stderr)
        sys.exit(1)
    print("Wrote out/report.json")
