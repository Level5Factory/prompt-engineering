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
STOOD_DOWN = f"Not verified: the verifier failed {_STAND_DOWN} times in a row and is not asked again in this session."


def _state_folder() -> Path:
    base = os.environ.get("XDG_STATE_HOME") or Path.home() / ".local" / "state"
    return Path(base) / "prompteng"


class Session:
    """Without a name nothing is kept between processes, which suits a long-lived one.

    A prompt stays in force for the whole session, because the agent still has it in front
    of it: "yes, go ahead" must not lift the rule that made the agent ask.
    """

    def __init__(self, config: Config, name: str = "") -> None:
        self.config = config
        self.name = name
        self.in_force: list[dict] = []
        self.failures = 0
        digest = hashlib.sha256(name.encode()).hexdigest()[:32]
        self._file = _state_folder() / f"{digest}.json" if name else None
        if self._file and self._file.is_file():
            try:
                state = json.loads(self._file.read_text(encoding="utf-8"))
                self.in_force, self.failures = state["prompts"], state["failures"]
            except (ValueError, KeyError, TypeError):
                pass  # a damaged file only means that no prompt is known to be in force

    def _save(self) -> None:
        if not self._file:
            return
        self._file.parent.mkdir(parents=True, exist_ok=True)
        draft = self._file.with_suffix(f".{os.getpid()}")
        draft.write_text(json.dumps({"prompts": self.in_force, "failures": self.failures}), encoding="utf-8")
        draft.replace(self._file)

    @property
    def how(self) -> str:
        """How the agent reads a prompt by its id, so that the verifier hears of it too."""
        return f"run `prompteng show ID --session {shlex.quote(self.name)}`" if self.name else "run `prompteng show ID`"

    def give(self, prompts: Iterable[Prompt]) -> None:
        """Put prompts in force: the agent has been given them."""
        self._give(prompts)
        self._save()

    def _give(self, prompts: Iterable[Prompt]) -> None:
        by_id = {entry["id"]: entry for entry in self.in_force}
        for prompt in prompts:
            by_id[prompt.id] = {
                "id": prompt.id,
                "title": prompt.title,
                "source": prompt.source,
                "lines": list(prompt.lines),
                "digest": prompt.digest,
                "text": prompt.body,
            }
        self.in_force = list(by_id.values())

    def restart(self) -> None:
        """Give a verifier that stood down another chance."""
        self.failures = 0
        self._save()

    def forget(self) -> None:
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
        before = self.in_force
        self._give(choice.prompt for choice in chosen.used)
        decision = self._ask("message", role="user", text=message)
        if decision.action == "deny":
            self.in_force = before  # the agent never sees this message
        self._save()
        return chosen, decision

    def after_response(self, text: str) -> Decision:
        return self._ask("turn-end", role="agent", text=text)

    def before_action(self, tool: str, arguments: object) -> Decision:
        return self._ask("before-tool", tool={"name": tool, "input": arguments})

    def after_action(self, tool: str, arguments: object, output: object, failed: bool = False) -> Decision:
        return self._ask("after-tool", tool={"name": tool, "input": arguments, "output": output, "failed": failed})

    def _ask(self, event: str, **details: object) -> Decision:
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
            "prompts": self.in_force,
        }
        try:
            decision = verifier.ask(config.verifier, question, timeout=config.timeout, cwd=config.root)
        except verifier.Unavailable as error:
            self.failures += 1
            self._save()
            return Decision(config.unavailable, verified=False, note=f"Not verified: {error}.")
        if self.failures:
            self.failures = 0
            self._save()
        return decision
