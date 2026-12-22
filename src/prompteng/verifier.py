"""Ask the verifier about one event, and read its decision.

The form of the exchange is in this file and in `Session._ask`, and nowhere else. It
follows the harness protocol in agent-verifier's architecture (docs/ARCHITECTURE.md,
section 6): one JSON event on standard input, one JSON decision on standard output.
That document names the decisions and the moments. The field names are this project's
proposal until the protocol is written (agent-verifier #6).
"""

from __future__ import annotations

import json
import subprocess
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


def ask(command: tuple[str, ...], event: dict, *, timeout: float, cwd: Path) -> Decision:
    name = command[0]
    try:
        done = subprocess.run(
            command,
            input=json.dumps(event),  # in ASCII, so that no text can fail to be encoded
            capture_output=True,
            encoding="utf-8",
            timeout=timeout,
            cwd=cwd,
            check=False,
        )
    except subprocess.TimeoutExpired:
        raise Unavailable(f"{name} gave no answer within {timeout:g} s") from None
    except (OSError, UnicodeError) as error:
        raise Unavailable(f"{name} could not be run: {error}") from error
    try:
        answer = json.loads(done.stdout)
    except ValueError:
        answer = None
    action = answer.get("decision") if isinstance(answer, dict) else None
    findings = answer.get("findings", []) if isinstance(answer, dict) else []
    if not isinstance(findings, list) or not all(isinstance(finding, dict) for finding in findings):
        findings = None
    # A step that the verifier holds back stays held, whatever else is wrong with its answer.
    if action in ("ask", "deny"):
        return Decision(action, tuple(findings or ()))
    if done.returncode != 0:
        last = (done.stderr.strip().splitlines() or ["no message"])[-1]
        raise Unavailable(f"{name} stopped with exit code {done.returncode}: {last[:200]}")
    if action not in ACTIONS:
        raise Unavailable(f"{name} gave no decision of {', '.join(ACTIONS)} in JSON")
    if findings is None:
        raise Unavailable(f"{name} gave findings that are not a list of objects")
    return Decision(action, tuple(findings))
