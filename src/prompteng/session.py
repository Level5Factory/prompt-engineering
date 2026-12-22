"""One agent's session: prompts before each response, and four checks around it.

The checks come before a response, after it, before an action and after it. Each
tells the verifier which prompts were in force, so that it can hold the agent to them.
"""

from __future__ import annotations

import hashlib
import json
import os
import shlex
import sys
import time
from collections.abc import Iterable
from dataclasses import replace
from pathlib import Path

from . import verifier
from .choose import Chosen, choose
from .config import Config, ConfigError
from .context import Context, fits, from_message
from .library import Prompt, load
from .verifier import Decision

_STAND_DOWN = 3  # failures in a row before the verifier is left alone for the session
_UNUSED = 30 * 24 * 3600  # seconds after which a session's file is cleared away
STOOD_DOWN = f"Not verified: the verifier failed {_STAND_DOWN} times in a row and is not asked again in this session."


def _state_folder() -> Path:
    base = os.environ.get("XDG_STATE_HOME") or Path.home() / ".local" / "state"
    return Path(base) / "prompteng"


def state_file(name: str, place: str) -> Path:
    """Where a session keeps what it knows of one place."""
    digest = hashlib.sha256(f"{name}\n{place}".encode("utf-8", "replace")).hexdigest()[:32]
    return _state_folder() / f"{digest}.jsonl"


def clear_unused() -> None:
    for file in _state_folder().glob("*.jsonl"):
        if file.stat().st_mtime < time.time() - _UNUSED:
            file.unlink(missing_ok=True)


def _command(config: Config, name: str) -> tuple[str, str]:
    """How the agent starts this tool for this project, and the option that names its session."""
    settings = f" --config {shlex.quote(config.given)}" if config.given else ""
    session = f" --session {shlex.quote(name)}" if name else ""
    start, program = Path(sys.argv[0]), "prompteng"
    if (start / "__main__.py").is_file():  # started from a copy of the repository, as `python3 .../src`
        program = f"python3 {shlex.quote(str(start.resolve()))}"
    elif os.environ.get("UV") and start.is_file() and start.stem == "prompteng":  # by `uvx`, which installs nothing
        program = shlex.quote(str(start.absolute()))
    return f"{program}{settings}", session


def _entry(prompt: Prompt) -> dict:
    """A prompt as the verifier is told of it."""
    return {
        "id": prompt.id,
        "title": prompt.title,
        "source": prompt.source,
        "lines": list(prompt.lines),
        "digest": prompt.digest,
        "text": prompt.body,
        **prompt.purpose,
    }


class Session:
    """Without a name nothing is kept between processes, which suits a long-lived one.

    A prompt stays in force for the whole session, because the agent still has it in front
    of it: "yes, go ahead" must not lift the rule that made the agent ask. Only one that is for
    a context ends with that context. For the same reason a prompt is given once, until the
    agent's own memory of it is compacted.

    What is kept is a file of JSON lines that is only ever added to, so that hooks running
    side by side cannot undo each other.
    """

    def __init__(self, config: Config, name: str = "", how: str = "") -> None:
        self.config = config
        self.name = name
        program, session = _command(config, name)
        self.how = how or f"run `{program} show ID{session}`"
        self.how_context = f"run `{program} show -c NAME=VALUE{session}`"
        self.context: Context = {}
        self._given: dict[tuple[str, str], dict] = {}
        self._seen: set[tuple[str, str]] = set()  # those that the agent still has in front of it
        self.failures = 0
        # One session can hold several projects, each with its own prompts and verifier.
        self._file = state_file(name, str(config.root)) if name else None
        if self._file and self._file.is_file():
            for line in self._file.read_text(encoding="utf-8").splitlines():
                try:
                    entry = json.loads(line)
                except ValueError:
                    continue  # a line cut short
                if "failures" in entry:
                    self.failures = entry["failures"]
                elif "context" in entry:
                    self.context = {each: tuple(values) for each, values in entry["context"].items()}
                elif "compacted" in entry:
                    self._seen.clear()
                else:
                    self._add(entry)

    def _add(self, entry: dict) -> None:
        key = entry["id"], entry["digest"]
        self._given[key] = entry
        self._seen.add(key)

    @property
    def in_force(self) -> list[dict]:
        return self._applying(self.context)

    def _applying(self, context: Context) -> list[dict]:
        def where(entry: dict) -> tuple:
            return tuple((name, tuple(values)) for name, values in entry.get("for", {}).items())

        return [entry for entry in self._given.values() if fits(where(entry), context) is not False]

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
        new = [_entry(prompt) for prompt in prompts if prompt.key not in self._seen]
        for entry in new:
            self._add(entry)
        self._keep(*new)

    def compacted(self) -> None:
        """The agent has only a summary of what it was given, so give it again when it applies."""
        self._seen.clear()
        self._keep({"compacted": True})

    def restart(self) -> None:
        """Give a verifier that stood down another chance, and clear away what is long unused."""
        self.failures = 0
        self._keep({"failures": 0})
        clear_unused()

    def forget(self) -> None:
        """Begin anew: the agent no longer has any prompt in front of it."""
        self.context, self.failures = {}, 0
        self._given.clear()
        self._seen.clear()
        if self._file:
            self._file.unlink(missing_ok=True)

    def choose(
        self,
        message: str,
        *,
        use: Iterable[str] | None = None,
        budget: int | None = None,
        context: Context | None = None,
    ) -> Chosen:
        """The prompts for a message, within the project's settings and, if given, a smaller budget.

        `context` is what changes in it, beside what the message says at its top. The rest stays,
        so that a new stage keeps the role.
        """
        config = self.config
        context = self.context | from_message(message, config.contexts) | (context or {})
        prompts = load(*config.libraries)
        named = {name for prompt in prompts for name, _ in prompt.where}
        if missing := sorted(named - config.contexts.keys()):
            raise ConfigError(f"[context] in prompteng.toml does not name {', '.join(missing)}, which prompts are for")
        until_now = {entry["id"]: entry["digest"] for entry in self.in_force}
        now = {entry["id"] for entry in self._applying(context)}
        chosen = choose(
            prompts,
            message,
            budget=config.budget if budget is None else min(budget, config.budget),
            limit=config.limit,
            use=use,
            how=self.how,
            project=config.project,
            context=context,
            given={key: key in until_now.items() for key in self._seen},
            ended=[name for name in until_now if name not in now],
        )
        # What is not recognised is said once, and not with every message after it.
        return chosen if context != self.context else replace(chosen, missed="")

    def check_message(self, message: str, chosen: Chosen) -> Decision:
        """Check a message with its prompts, which are not in force before the agent is given them."""
        new = [_entry(choice.prompt) for choice in chosen.used if choice.prompt.key not in self._given]
        return self._ask("message", new, chosen.context, role="user", text=message)

    def accept(self, chosen: Chosen) -> None:
        """The agent gets these prompts, and works in their context from now on."""
        if chosen.context != self.context:
            self.context = chosen.context
            self._keep({"context": self.context})
        self.give(choice.prompt for choice in chosen.used)

    def before_response(
        self, message: str, *, use: Iterable[str] | None = None, context: Context | None = None
    ) -> tuple[Chosen, Decision]:
        """Choose the prompts for a message, check both, and put the prompts in force."""
        chosen = self.choose(message, use=use, context=context)
        decision = self.check_message(message, chosen)
        if decision.action != "deny":  # else the agent never sees them
            self.accept(chosen)
        return chosen, decision

    def after_response(self, text: str) -> Decision:
        return self._ask("turn-end", role="agent", text=text)

    def before_action(self, tool: str, arguments: object) -> Decision:
        return self._ask("before-tool", tool={"name": tool, "input": arguments})

    def after_action(self, tool: str, arguments: object, output: object, failed: bool = False) -> Decision:
        return self._ask("after-tool", tool={"name": tool, "input": arguments, "output": output, "failed": failed})

    def _ask(
        self, event: str, new: Iterable[dict] = (), context: Context | None = None, /, **details: object
    ) -> Decision:
        config = self.config
        context = self.context if context is None else context
        if not config.verifier:
            return Decision("allow", verified=False, note=verifier.NOT_CONFIGURED)
        if config.unavailable == "allow" and self.failures >= _STAND_DOWN:
            return Decision("allow", verified=False, note=STOOD_DOWN)
        question = {
            "event": event,
            **details,
            "time_ns": time.time_ns(),
            "session": self.name,
            "context": context,
            "prompts": [*self._applying(context), *new],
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
