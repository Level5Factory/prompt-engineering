"""Ask the verifier about one event, and read its decision.

The form of the exchange is in this file and in session.py, in `_entry` and `Session._ask`
with the methods that call it. It follows version 1 of agent-verifier's harness protocol
(docs/PROTOCOL.md there): one JSON event on standard input, one JSON decision on standard output.
"""

from __future__ import annotations

import json
import subprocess
from contextlib import suppress
from dataclasses import dataclass
from pathlib import Path

ACTIONS = ("allow", "warn", "ask", "deny")
NOT_CONFIGURED = "Not verified: no verifier is configured in prompteng.toml."
NOTHING_ASKED = "Not verified: no check is set up for this step."
_NO_CHECK = 4  # the exit code that says the same


@dataclass(frozen=True)
class Decision:
    action: str
    findings: tuple[dict, ...] = ()
    verified: bool = True
    note: str = ""  # why it was not verified
    errors: tuple[dict, ...] = ()  # the checks that could not finish, although another one found something

    def as_dict(self) -> dict:
        return {
            "decision": self.action,
            "verified": self.verified,
            "findings": list(self.findings),
            "note": self.note,
            "errors": list(self.errors),
        }

    def explain(self) -> str:
        """The findings as lines: the rule, why it holds, and the fix. Then the checks that broke."""
        lines = [self.note] if self.note else []
        for finding in self.findings:
            line = f"- {finding.get('rule', 'unnamed rule')}"
            at = [finding.get("where") or finding.get("part"), finding.get("line") and f"line {finding['line']}"]
            if any(at):
                line += f" ({', '.join(str(each) for each in at if each)})"
            if why := finding.get("why") or finding.get("derivation"):
                line += f": {str(why).rstrip('.')}."
            if fix := finding.get("fix"):
                line += f" Fix: {str(fix).rstrip('.')}."
            lines.append(line)
        for each in self.errors:
            why = str(each.get("error", "no reason given")).rstrip(".")
            lines.append(f"- {each.get('check', 'unnamed check')} could not finish: {why}. It might have denied this.")
        return "\n".join(lines) or f"The verifier answered {self.action} and gave no reason."


class Unavailable(Exception):
    """The verifier gave no decision."""

    def __init__(self, why: str, answered: bool = False) -> None:
        super().__init__(why)
        self.answered = answered  # it said so itself, and so is at work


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


def _objects(answer: object, name: str) -> tuple[dict, ...] | None:
    """A list of objects in an answer. None if it has another form."""
    found = answer.get(name, []) if isinstance(answer, dict) else []
    return tuple(found) if isinstance(found, list) and all(isinstance(each, dict) for each in found) else None


def _broken(answer: object) -> tuple[dict, ...]:
    """The checks that could not finish. A report in another form still tells that there is one."""
    said = answer.get("errors") if isinstance(answer, dict) else None
    return _objects(answer, "errors") or ({"error": str(said)[:200]},) if said else ()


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
    held = answer if isinstance(answer, dict) else _held(said.decode(errors="replace"))
    action = held.get("decision") if held else None
    findings, broken = _objects(held, "findings"), _broken(held)
    if action in ("ask", "deny"):
        return Decision(action, findings or (), errors=broken)
    unfinished = ""
    if broken:
        why = str(broken[0].get("error", "it gave no reason"))[:200].rstrip(".")
        unfinished = f"{name} could not finish {broken[0].get('check', 'a check')}: {why}"
    if isinstance(answer, dict) and action is None and not fault:
        why = str(answer.get("why") or "it gave no reason")[:200].rstrip(".")
        if answer.get("outcome") == "nothing" and code in (0, _NO_CHECK):
            if broken:  # there was a check for this step after all
                raise Unavailable(unfinished, answered=True)
            return Decision("allow", verified=False, note=f"{NOTHING_ASKED} {name}: {why}.")
        if answer.get("outcome") == "unchecked":
            raise Unavailable(f"{name} could not judge this step: {why}", answered=True)
    if code != 0:
        last = (errors.decode(errors="replace").strip().splitlines() or ["no message"])[-1]
        raise Unavailable(f"{name} stopped with exit code {code}: {last[:200]}")
    if fault:
        raise Unavailable(fault)
    if action not in ACTIONS:
        raise Unavailable(f"{name} gave no decision of {', '.join(ACTIONS)} in JSON")
    if findings is None:
        raise Unavailable(f"{name} gave findings that are not a list of objects")
    if action == "allow" and broken:
        raise Unavailable(unfinished, answered=True)
    if action == "allow" and answer.get("ran") == 0:  # its settings kept every check from this step
        return Decision("allow", verified=False, note=f"{NOTHING_ASKED} {name}: none of its checks is for it.")
    return Decision(action, findings, errors=broken)
