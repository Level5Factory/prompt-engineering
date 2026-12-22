"""Ask the verifier about one event, and read its decision.

The form of the exchange is in this file and in session.py, in `_entry` and `Session._ask`
with the methods that call it. It follows the harness protocol in agent-verifier's architecture (docs/ARCHITECTURE.md,
section 6): one JSON event on standard input, one JSON decision on standard output.
That document names the decisions and the moments. The field names are this project's
proposal until the protocol is written (agent-verifier #6).
"""

from __future__ import annotations

import json
import subprocess
from contextlib import suppress
from dataclasses import dataclass
from pathlib import Path

ACTIONS = ("allow", "warn", "ask", "deny")
NOT_CONFIGURED = "Not verified: no verifier is configured in prompteng.toml."


@dataclass(frozen=True)
class Decision:
    action: str
    findings: tuple[dict, ...] = ()
    verified: bool = True
    note: str = ""  # why it was not verified

    def as_dict(self) -> dict:
        return {
            "decision": self.action,
            "verified": self.verified,
            "findings": list(self.findings),
            "note": self.note,
        }

    def explain(self) -> str:
        """The findings as lines: the rule, why it holds, and the fix."""
        lines = [self.note] if self.note else []
        for finding in self.findings:
            line = f"- {finding.get('rule', 'unnamed rule')}"
            if where := finding.get("where") or finding.get("part"):
                line += f" ({where})"
            if why := finding.get("why") or finding.get("derivation"):
                line += f": {str(why).rstrip('.')}."
            if fix := finding.get("fix"):
                line += f" Fix: {str(fix).rstrip('.')}."
            lines.append(line)
        return "\n".join(lines) or f"The verifier answered {self.action} and gave no reason."


class Unavailable(Exception):
    """The verifier gave no usable answer."""


def _held(text: str) -> dict | None:
    """The strictest answer that holds a step back, among other text such as the lines of a log."""
    held = None
    at = text.find("{")
    while at >= 0:
        end = at + 1
        with suppress(ValueError):
            value, end = json.JSONDecoder().raw_decode(text, at)
            if value.get("decision") == "deny":
                return value
            if value.get("decision") == "ask":
                held = held or value
        at = text.find("{", end)
    return held


def ask(command: tuple[str, ...], event: dict, *, timeout: float, cwd: Path) -> Decision:
    name, fault = command[0], ""
    question = json.dumps(event).encode()  # in ASCII, so that no text can fail to be encoded
    try:
        done = subprocess.run(command, input=question, capture_output=True, timeout=timeout, cwd=cwd, check=False)
        said, code, errors = done.stdout, done.returncode, done.stderr
    except subprocess.TimeoutExpired as late:
        said, code, errors = late.stdout or b"", 0, b""
        fault = f"{name} gave no answer within {timeout:g} s"
    except OSError as error:
        raise Unavailable(f"{name} could not be run: {error}") from error
    try:
        answer = json.loads(said.decode())
    except ValueError:
        answer = None
        fault = fault or f"{name} gave no decision of {', '.join(ACTIONS)} in JSON"
    # A step that the verifier holds back stays held, whatever else is wrong with its answer.
    held = _held(said.decode(errors="replace")) if answer is None else answer
    action = held.get("decision") if isinstance(held, dict) else None
    findings = held.get("findings", []) if isinstance(held, dict) else []
    if not isinstance(findings, list) or not all(isinstance(finding, dict) for finding in findings):
        findings = None
    if action in ("ask", "deny"):
        return Decision(action, tuple(findings or ()))
    if code != 0:
        last = (errors.decode(errors="replace").strip().splitlines() or ["no message"])[-1]
        raise Unavailable(f"{name} stopped with exit code {code}: {last[:200]}")
    if fault:
        raise Unavailable(fault)
    if action not in ACTIONS:
        raise Unavailable(f"{name} gave no decision of {', '.join(ACTIONS)} in JSON")
    if findings is None:
        raise Unavailable(f"{name} gave findings that are not a list of objects")
    return Decision(action, tuple(findings))
