"""One agent's session: prompts before each response, and four checks around it.

The checks come before a response, after it, before an action and after it. Each
tells the verifier which prompts were in force, so that it can hold the agent to them.
"""

from __future__ import annotations

import hashlib
import json
import os
import shlex
import time
from collections.abc import Iterable
from pathlib import Path

from . import verifier
from .choose import Chosen, choose
from .config import Config
from .library import Prompt, load
from .verifier import Decision

_STAND_DOWN = 3  # failures in a row before the verifier is left alone for the session
_UNUSED = 30 * 24 * 3600  # seconds after which a session's file is cleared away
STOOD_DOWN = f"Not verified: the verifier failed {_STAND_DOWN} times in a row and is not asked again in this session."


def _state_folder() -> Path:
    base = os.environ.get("XDG_STATE_HOME") or Path.home() / ".local" / "state"
    return Path(base) / "prompteng"


def _how(config: Config, name: str) -> str:
    """How the agent reads a prompt by its id, so that the verifier hears of it too."""
    settings = f" --config {shlex.quote(config.given)}" if config.given else ""
    session = f" --session {shlex.quote(name)}" if name else ""
    return f"run `prompteng{settings} show ID{session}`"


class Session:
    """Without a name nothing is kept between processes, which suits a long-lived one.

    A prompt stays in force for the whole session, because the agent still has it in front
    of it: "yes, go ahead" must not lift the rule that made the agent ask.

    What is kept is a file of JSON lines that is only ever added to, so that hooks running
    side by side cannot undo each other.
    """

    def __init__(self, config: Config, name: str = "", how: str = "") -> None:
        self.config = config
        self.name = name
        self.how = how or _how(config, name)
        self.in_force: list[dict] = []
        self.failures = 0
        digest = hashlib.sha256(name.encode("utf-8", "replace")).hexdigest()[:32]
        self._file = _state_folder() / f"{digest}.jsonl" if name else None
        if self._file and self._file.is_file():
            for line in self._file.read_text(encoding="utf-8").splitlines():
                try:
                    entry = json.loads(line)
                except ValueError:
                    continue  # a line cut short
                if "failures" in entry:
                    self.failures = entry["failures"]
                else:
                    self.in_force.append(entry)

    def _keep(self, *entries: dict) -> None:
        if self._file and entries:
            self._file.parent.mkdir(parents=True, exist_ok=True)
            with self._file.open("a", encoding="utf-8") as file:
                file.write("".join(json.dumps(entry) + "\n" for entry in entries))

    def _count(self, failures: int) -> None:
        if failures != self.failures:
            self.failures = failures
            self._keep({"failures": failures})

    def give(self, prompts: Iterable[Prompt]) -> None:
        """Put prompts in force: the agent has been given them."""
        new = self._new(prompts)
        self.in_force += new
        self._keep(*new)

    def _new(self, prompts: Iterable[Prompt]) -> list[dict]:
        known = {(entry["id"], entry["digest"]) for entry in self.in_force}
        return [
            {
                "id": prompt.id,
                "title": prompt.title,
                "source": prompt.source,
                "lines": list(prompt.lines),
                "digest": prompt.digest,
                "text": prompt.body,
            }
            for prompt in prompts
            if (prompt.id, prompt.digest) not in known
        ]

    def restart(self) -> None:
        """Give a verifier that stood down another chance, and clear away what is long unused."""
        self.failures = 0
        self._keep({"failures": 0})
        for file in _state_folder().glob("*.jsonl"):
            if file.stat().st_mtime < time.time() - _UNUSED:
                file.unlink(missing_ok=True)

    def forget(self) -> None:
        """Begin anew: the agent no longer has any prompt in front of it."""
        self.in_force, self.failures = [], 0
        if self._file:
            self._file.unlink(missing_ok=True)

    def before_response(
        self, message: str, *, use: Iterable[str] | None = None, budget: int | None = None
    ) -> tuple[Chosen, Decision]:
        """Choose the prompts for a message, put them in force, and check both."""
        config = self.config
        chosen = choose(
            load(config.library),
            message,
            budget=budget or config.budget,
            limit=config.limit,
            use=use,
            how=self.how,
        )
        prompts = [choice.prompt for choice in chosen.used]
        decision = self._ask("message", self._new(prompts), role="user", text=message)
        if decision.action != "deny":  # else the agent never sees them
            self.give(prompts)
        return chosen, decision

    def after_response(self, text: str) -> Decision:
        return self._ask("turn-end", role="agent", text=text)

    def before_action(self, tool: str, arguments: object) -> Decision:
        return self._ask("before-tool", tool={"name": tool, "input": arguments})

    def after_action(self, tool: str, arguments: object, output: object, failed: bool = False) -> Decision:
        return self._ask("after-tool", tool={"name": tool, "input": arguments, "output": output, "failed": failed})

    def _ask(self, event: str, new: Iterable[dict] = (), /, **details: object) -> Decision:
        config = self.config
        if not config.verifier:
            return Decision("allow", verified=False, note=verifier.NOT_CONFIGURED)
        if config.unavailable == "allow" and self.failures >= _STAND_DOWN:
            return Decision("allow", verified=False, note=STOOD_DOWN)
        question = {
            "event": event,
            **details,
            "time_ns": time.time_ns(),
            "session": self.name,
            "prompts": [*self.in_force, *new],
        }
        try:
            decision = verifier.ask(config.verifier, question, timeout=config.timeout, cwd=config.root)
        except verifier.Unavailable as error:
            self._count(self.failures + 1)
            note = f"Not verified: {error}."
            if config.unavailable == "allow" and self.failures >= _STAND_DOWN:
                note += f" After {_STAND_DOWN} failures in a row it is not asked again in this session."
            return Decision(config.unavailable, verified=False, note=note)
        self._count(0)
        return decision
