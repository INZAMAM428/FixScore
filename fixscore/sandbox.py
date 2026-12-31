"""An ephemeral, networkless container per attempt. No host paths are mounted."""

import json
import queue
import subprocess
import threading
import uuid
from pathlib import Path


def build():
    result = subprocess.run(
        [
            "docker",
            "build",
            "--quiet",
            "--network=none",
            str(Path(__file__).parent / "demo"),
        ],
        check=False,
        capture_output=True,
        text=True,
        timeout=300,
    )
    if result.returncode:
        raise RuntimeError("Docker build failed: " + result.stderr[-600:])
    return result.stdout.strip().splitlines()[-1]


def command(name, image):
    return [
        "docker",
        "run",
        "--rm",
        "-i",
        "--name",
        name,
        "--network=none",
        "--read-only",
        "--tmpfs",
        "/work:rw,noexec,nosuid,nodev,size=1m,uid=10001,gid=10001,mode=0700",
        "--cap-drop=ALL",
        "--security-opt=no-new-privileges",
        "--pids-limit=24",
        "--memory=128m",
        "--cpus=1",
        "--user=10001:10001",
        image,
    ]


class Box:
    def __init__(self, image, case):
        self.image = image
        self.case = case
        self.name = "fixscore-" + uuid.uuid4().hex
        self.inbox = queue.Queue()

    def __enter__(self):
        self.proc = subprocess.Popen(
            command(self.name, self.image),
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            text=True,
            encoding="utf8",
        )

        def listen():
            for line in self.proc.stdout:
                self.inbox.put(line)
            self.inbox.put(None)

        threading.Thread(target=listen, daemon=True).start()
        try:
            self.initial = self.send({"case": self.case})
            if not self.initial.get("facts"):
                raise RuntimeError("Fault injection did not produce a diagnostic")
            return self
        except BaseException:
            self.__exit__()
            raise

    def send(self, request):
        self.proc.stdin.write(json.dumps(request, allow_nan=False) + "\n")
        self.proc.stdin.flush()
        try:
            response = self.inbox.get(timeout=30)
        except queue.Empty:
            raise RuntimeError("Container response timed out") from None
        if not response:
            raise RuntimeError("Container stopped unexpectedly")
        return json.loads(response)

    def __exit__(self, *args):
        try:
            self.proc.stdin.close()
            if self.proc.wait(timeout=8) and (not args or args[0] is None):
                raise RuntimeError("Container exited abnormally")
        except (BrokenPipeError, subprocess.TimeoutExpired):
            subprocess.run(
                ["docker", "rm", "-f", self.name],
                check=False,
                capture_output=True,
                timeout=20,
            )
            self.proc.wait(timeout=10)
        finally:
            self.proc.stdout.close()
