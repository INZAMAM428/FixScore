"""Chat Completions client. Credentials live on the host only."""

import json
import os
import urllib.parse
import urllib.request


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


class Model:
    def __init__(self):
        self.name = os.getenv("FIXSCORE_MODEL")
        base = os.getenv("FIXSCORE_BASE_URL", "http://127.0.0.1:8091/v1").rstrip("/")
        parts = urllib.parse.urlsplit(base)
        self.key = os.getenv("FIXSCORE_API_KEY")
        local = parts.hostname in ("localhost", "127.0.0.1", "::1")
        if parts.scheme != "https" and not (local and parts.scheme == "http"):
            raise ValueError("Use HTTPS or a loopback model endpoint.")
        if not self.name or (not local and not self.key):
            raise ValueError(
                "Set FIXSCORE_MODEL and, for remote use, FIXSCORE_API_KEY."
            )
        self.grammar = os.getenv("FIXSCORE_LLAMA_GRAMMAR") == "1"
        if self.grammar and not local:
            raise ValueError("llama.cpp grammar mode is for loopback servers only")
        self.url = base + "/chat/completions"
        self.http = urllib.request.build_opener(NoRedirect)

    def ask(self, system, user, seed, fields, limit):
        schema = {
            "type": "object",
            "properties": fields,
            "required": list(fields),
            "additionalProperties": False,
        }
        body = {
            "model": self.name,
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
            "response_format": {
                "type": "json_schema",
                "json_schema": {"name": "reply", "strict": True, "schema": schema},
            },
            "seed": seed,
            "temperature": 0.6,
            "max_tokens": limit,
            "stream": False,
        }
        if self.grammar and list(fields) == ["choice"]:
            options = fields["choice"]["enum"]
            body.pop("response_format")
            body["grammar"] = "root ::= " + " | ".join(json.dumps(o) for o in options)
            body["max_tokens"] = 5
            body["messages"][0]["content"] += " Reply with the choice code alone."
        headers = {"Content-Type": "application/json"}
        if self.key:
            headers["Authorization"] = "Bearer " + self.key
        req = urllib.request.Request(self.url, json.dumps(body).encode(), headers)
        with self.http.open(req, timeout=90) as response:
            result = json.load(response)
        content = result["choices"][0]["message"]["content"]
        data = {"choice": content} if "grammar" in body else json.loads(content)
        if (
            not isinstance(data, dict)
            or set(data) != set(fields)
            or any(
                not isinstance(v, str)
                or ("enum" in fields[k] and v not in fields[k]["enum"])
                for k, v in data.items()
            )
        ):
            raise ValueError("Model did not satisfy the action schema")
        return data

    def choose(self, system, user, seed, choices):
        return self.ask(
            system, user, seed, {"choice": {"type": "string", "enum": choices}}, 32
        )["choice"]
