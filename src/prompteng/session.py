"""One agent's session: prompts before each response, and four checks around it.

The checks come before a response, after it, before an action and after it. Each
tells the verifier which prompts were in force, so that it can hold the agent to them.
"""

from __future__ import annotations

import hashlib
import json
import os
import shlex
import shutil
import sys
import time
from collections.abc import Iterable, Sequence
from contextlib import suppress
from dataclasses import replace
from itertools import chain
from pathlib import Path
from typing import Any
from uuid import uuid4

from . import verifier
from .choose import Chosen, choose
from .config import Config
from .context import Context, fits, follow, from_message
from .library import Prompt, by_id, load
from .message import Said, read
from .verifier import Decision

_STAND_DOWN = 3  # times in a row without an answer before the verifier is left alone until the next message
_AGAIN = 10  # messages after which what applies is given anew: a rewound conversation may have lost it unnoticed
_CLAIM = 60  # seconds that a hook has for giving the agent what waits
_UNUSED = 30 * 24 * 3600  # seconds after which a session's file is cleared away
_FAILED = f"failed {_STAND_DOWN} times in a row and is not asked again until the next message."
STOOD_DOWN = f"Not verified: the verifier {_FAILED}"
_UNHEARD = "Not verified: the agent did not tell its hooks what it answered."
_HERE = (  # one that somebody's own adapter can set, and then what each agent in `agents.py` sets
    "PROMPTENG_SESSION",
    "CLAUDE_CODE_SESSION_ID",
    "CODEX_SESSION_ID",
    "COPILOT_AGENT_SESSION_ID",
    "KIMI_CODE_SESSION_ID",
    "QWEN_CODE_SESSION_ID",
)
STANDS_DOWN = f"The verifier {_FAILED}"


def _state_folder() -> Path:
    base = os.environ.get("XDG_STATE_HOME") or Path.home() / ".local" / "state"
    return Path(base) / "prompteng"


def state_file(name: str, place: str) -> Path:
    """Where a session keeps what it knows of one place."""
    digest = hashlib.sha256(f"{name}\n{place}".encode("utf-8", "replace")).hexdigest()[:32]
    return _state_folder() / f"{digest}.jsonl"


def add_lines(file: Path, *entries: object) -> None:
    """Add JSON lines to a file. Another hook may do so at this moment, and one may have been cut short before."""
    file.parent.mkdir(parents=True, exist_ok=True)
    with file.open("ab+") as opened:
        if opened.tell():
            opened.seek(-1, os.SEEK_END)
            if opened.read(1) != b"\n":
                opened.write(b"\n")
        opened.write("".join(json.dumps(entry) + "\n" for entry in entries).encode())


def read_lines(file: Path) -> list[Any]:
    """The JSON values in a file. A line that was cut short is left out."""
    entries = []
    for line in file.read_text(encoding="utf-8", errors="replace").splitlines():
        with suppress(ValueError):
            entries.append(json.loads(line))
    return entries


def clear_unused() -> None:
    for file in _state_folder().glob("*.jsonl"):
        with suppress(OSError):  # another session clears it at this moment, or the folder is closed to us
            if file.stat().st_mtime < time.time() - _UNUSED:
                file.unlink(missing_ok=True)
    for folder in _state_folder().glob("[0-9a-f]" * 32):  # what an agent was still to be told
        with suppress(OSError):
            if folder.stat().st_mtime < time.time() - _UNUSED:
                shutil.rmtree(folder)


def session_here() -> str:
    """The agent's session that this process runs in, where the agent tells its commands of it."""
    return next(filter(None, map(os.environ.get, _HERE)), "")


def _command(config: Config, name: str) -> tuple[str, str]:
    """How the agent starts this tool for this project, and the option that names its session.

    The agent reads both, so where possible they are the same in every session, and what a model
    has cached of one can serve the next.
    """
    settings = f" --config {shlex.quote(config.given)}" if config.given else ""
    session = f" --session {shlex.quote(name)}" if name else ""
    if name and name == session_here():
        session = " --here"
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


def _same(entry: dict, prompt: Prompt) -> bool:
    """Whether the agent was given this prompt as it is now, in its text and in what it is for."""
    now = _entry(prompt)
    return all(entry.get(name) == now.get(name) for name in ("digest", "for", "kind", "rule"))


class Session:
    """Without a name nothing is kept between processes, and with `keep=False`, which suits a long-lived one.

    A prompt stays in force for the whole session, because the agent still has it in front
    of it: "yes, go ahead" must not lift the rule that made the agent ask. Only one that is for
    a context ends with that context, and one that was asked for in spite of it with the next.
    For the same reason a prompt is given once, until the agent's own memory of it is compacted,
    and anew after some messages, in case it was lost.

    What is kept is a file of JSON lines that is only ever added to, so that hooks running
    side by side cannot undo each other.
    """

    def __init__(self, config: Config, name: str = "", how: str = "", keep: bool = True) -> None:
        self.config = config
        self.name = name
        program, session = _command(config, name)
        self.how = how or f"run `{program} show ID{session}`"
        self.how_context = f"run `{program} show -c NAME=VALUE{session}`"
        self.context: Context = {}
        self._given: dict[tuple[str, str], dict] = {}  # those in force, by id and text: an id can pass to another text
        self._last: dict[str, dict] = {}  # what the agent still has in front of it under each id
        # What came with the last message, if that may be lost: texts, ids that it put in or out of force,
        # and whether it changed the context.
        self._unsure: set[str] = set()
        self._unsaid: set[str] = set()
        # Those of these ids that are in force and that the last message did not name. They stay unsaid when it arrives.
        self._quiet: set[str] = set()
        self._moved = False
        self._messages = 0  # since what applies was last given anew
        self._begun = False  # whether there was a message at all
        self.waiting: list[str] | None = None  # what messages brought in, while the agent does not have it
        self._waited: list[str] = []  # what did so until the last message, if that one may be lost
        self.failures = 0
        self._said: set[str] = set()  # what a person is told once
        # One session can hold several projects, each with its own prompts and verifier.
        self._file = state_file(name, str(config.root)) if name and keep else None
        if self._file and self._file.is_file():
            for entry in read_lines(self._file):
                if "failures" in entry:
                    self.failures = entry["failures"]
                elif "failed" in entry:
                    self.failures += 1
                elif "said" in entry:
                    self._said.add(entry["said"])
                elif "began" in entry:
                    self._said.clear()
                elif "context" in entry:
                    self._enter(self.context | {each: tuple(values) for each, values in entry["context"].items()})
                elif "compacted" in entry:
                    self._forget_texts()
                elif "messages" in entry:
                    self._messages, self._begun = entry["messages"], True
                    # The file can be of an earlier version, which did not know all of these.
                    self._unsure, self._unsaid = set(entry.get("unsure", ())), set(entry.get("unsaid", ()))
                    self._quiet = set(entry.get("quiet", ()))
                    self._moved, self.waiting = entry.get("moved", False), None
                    self._waited = entry.get("waited", [])
                elif "waiting" in entry:
                    self.waiting = entry["waiting"]
                elif "arrived" in entry:
                    self._settle()
                elif "lost" in entry:
                    self._drop_unsure()
                elif "digest" in entry:
                    self._add(entry)

    def _add(self, entry: dict) -> None:
        self._given[entry["id"], entry["digest"]] = self._last[entry["id"]] = entry

    @property
    def in_force(self) -> list[dict]:
        return list(self._given.values())

    def _applying(self, context: Context) -> list[dict]:
        """What stays in force in a context. In the same one that is all, also what was asked for in spite of it."""

        def where(entry: dict) -> tuple:
            return tuple((name, tuple(values)) for name, values in entry.get("for", {}).items())

        return [entry for entry in self.in_force if context == self.context or fits(where(entry), context) is not False]

    def _enter(self, context: Context) -> None:
        """Work in another context. What ends with the old one is in force again only once the agent is told so."""
        self._given = {(entry["id"], entry["digest"]): entry for entry in self._applying(context)}
        self.context = context

    def _keep(self, *entries: dict) -> None:
        if self._file and entries:
            add_lines(self._file, *entries)

    def _try_to_keep(self, entry: dict) -> None:
        """For what is kept around a check: a full disk must not take the decision with it.

        The person is told of it with the next message, whose prompts have to be kept.
        """
        with suppress(OSError):
            self._keep(entry)

    def _count(self, failed: bool) -> None:
        # A step and not the sum, as another hook may have had an answer since this one read the file.
        if failed:
            self.failures += 1
            self._try_to_keep({"failed": True})
        elif self.failures:
            self.failures = 0
            self._try_to_keep({"failures": 0})

    def _has(self, prompt: Prompt) -> bool:
        """Whether the agent still has this prompt in front of it, as far as that can be known."""
        if self._messages >= _AGAIN or prompt.id in self._unsure:
            return False
        return prompt.id in self._last and _same(self._last[prompt.id], prompt)

    def _settle(self) -> None:
        self._unsure.clear()
        self._unsaid = set(self._quiet)
        self._moved, self._waited = False, []

    def _drop_unsure(self) -> None:
        for name in self._unsure:
            self._last.pop(name, None)
        self._unsure.clear()

    def _forget_texts(self) -> None:
        self._last.clear()
        self._unsure.clear()
        self._messages = 0

    def give(self, prompts: Iterable[Prompt]) -> None:
        """Put prompts in force: the agent has been given them, now or before."""
        new = [
            _entry(prompt)
            for prompt in prompts
            if self._given.get((prompt.id, prompt.digest)) != _entry(prompt) or not self._has(prompt)
        ]
        for entry in new:
            self._add(entry)
        self._keep(*new)

    def compacted(self) -> None:
        """The agent has only a summary of what it was given, so give it again when it applies."""
        self._forget_texts()
        self._keep({"compacted": True})

    def arrived(self) -> None:
        """The agent works on, so what was given for its last message has reached it. What still waits has not."""
        if self.waiting is None and (self._unsure or self._unsaid - self._quiet or self._moved or self._waited):
            self._settle()
            self._try_to_keep({"arrived": True})

    def restart(self, anew: bool = True) -> None:
        """Give a verifier that stood down another chance.

        Without `anew` the session only goes on after a compaction, and the person still knows what they were told.
        """
        self.failures = 0
        self._keep({"failures": 0})
        if anew:
            self._said.clear()
            self._keep({"began": True})

    def first(self, what: str) -> bool:
        """Whether this is still to be said, since the session began or was taken up again."""
        if what in self._said:
            return False
        self._said.add(what)
        self._try_to_keep({"said": what})
        return True

    def forget(self) -> None:
        """Begin anew: the agent no longer has any prompt in front of it."""
        self.context, self.failures, self._begun, self.waiting = {}, 0, False, None
        self._given.clear()
        self._forget_texts()
        self._quiet.clear()
        self._settle()
        if self._file:
            self._file.unlink(missing_ok=True)

    def heard(self, message: str) -> Said:
        """The words of a message that count, as the project's settings say."""
        return read(message, self.config.words, self.config.speakers)

    def choose(
        self,
        message: str,
        *,
        use: Iterable[str] | None = None,
        budget: int | None = None,
        context: Context | None = None,
        earlier: Iterable[str] = (),
    ) -> Chosen:
        """The prompts for a message, within the project's settings and, if given, a smaller budget.

        `context` is what changes in it, beside what the message says at its top. The rest stays,
        so that a new stage keeps the role, but for what the settings put within something that changes.
        `earlier` names prompts that the words of an earlier message brought in.
        """
        config, said = self.config, self.heard(message)
        changes: Context = {}
        for top in said.tops:
            changes |= from_message(top, config.contexts)
        changes |= context or {}
        context = follow(self.context, changes, config.within)
        prompts = load(*config.libraries)
        named = {name for prompt in prompts for name, _ in prompt.where}
        # What the last message changed is said again if it may be lost, whether it put a prompt in or out of force.
        until_now = [entry["id"] for entry in self.in_force if entry["id"] not in self._unsaid]
        now = {entry["id"] for entry in self._applying(context)}
        chosen = choose(
            prompts,
            said.words,
            budget=config.budget if budget is None else min(budget, config.budget),
            limit=config.limit,
            use=use,
            earlier=earlier,
            how=self.how,
            project=config.project,
            context=context,
            given={prompt.id: prompt.id in until_now for prompt in prompts if self._has(prompt)},
            ended=[name for name in (*until_now, *sorted(self._unsaid)) if name not in now],
            check=self._moved or context != self.context,  # said once, and not with every message after it
        )
        given = {choice.prompt.id for choice in (*chosen.used, *chosen.before)}
        ended = tuple(name for name in dict.fromkeys(chosen.ended) if name not in given)
        # A shared library can have more contexts than this project. Their prompts still come by a phrase or `always`.
        # That is said with the first message, and not with every one after it.
        unnamed = "" if self._begun else ", ".join(sorted(named - config.contexts.keys()))
        return replace(chosen, ended=ended, unnamed=unnamed)

    def check_message(self, message: str, chosen: Chosen) -> Decision:
        """Check a message with its prompts, which are not in force before the agent is given them."""
        prompts = {(entry["id"], entry["digest"]): entry for entry in self._applying(chosen.context)}
        prompts |= {
            (each.prompt.id, each.prompt.digest): _entry(each.prompt) for each in (*chosen.used, *chosen.before)
        }
        # One that was left alone gets another try with each message, so that a passing fault does not end all checks.
        self.failures = min(self.failures, _STAND_DOWN - 1)
        return self._ask("message", list(prompts.values()), chosen.context, role="user", text=message)

    def accept(self, chosen: Chosen, sure: bool = True, message: bool = True) -> None:
        """The agent gets these prompts, and works in their context from now on.

        Without `sure` they count as given only once it has `arrived`, and come again with the next message if not.
        The context changes all the same, as the message may also have been interrupted after the agent had it, and
        the person did say it. So the next message says again what that put in or out of force. A prompt that only the
        words of a lost message brought in stays in force, so the verifier is at most too strict.
        Without `message` they come between two messages.
        """
        until_now, waited = {entry["id"] for entry in self.in_force}, self._owed()
        if self._messages >= _AGAIN:
            self.compacted()
        elif self._unsure:
            self._drop_unsure()
            self._keep({"lost": True})
        # Only what changed is kept, so that two changes at the same moment do not undo each other.
        if new := {name: values for name, values in chosen.context.items() if self.context.get(name) != values}:
            self._enter(chosen.context)
            self._keep({"context": new})
        self.give(choice.prompt for choice in (*chosen.used, *chosen.before))
        self._messages, self._begun, self.waiting = self._messages + message, True, None
        in_force = {entry["id"] for entry in self.in_force}
        self._unsaid |= until_now ^ in_force
        self._quiet = self._unsaid & in_force - {choice.prompt.id for choice in (*chosen.used, *chosen.before)}
        if sure:
            self._settle()
        else:
            self._unsure = {choice.prompt.id for choice in chosen.used}
            self._moved |= bool(new)
            self._waited = waited
        state = {"unsure": sorted(self._unsure), "unsaid": sorted(self._unsaid), "quiet": sorted(self._quiet)}
        self._keep({"messages": self._messages, **state, "moved": self._moved, "waited": self._waited})

    def hold(self, chosen: Chosen, message: bool = True) -> None:
        """Keep what a message brought in until the agent works in this project, and tell it nothing yet.

        The context changes at once. What that puts in or out of force is said together with the prompts.
        """
        earlier = self._owed()
        self.accept(replace(chosen, used=(), before=()), sure=False, message=message)
        # What applies here by itself needs no waiting. It comes in any case, if it still applies then.
        found = [choice for choice in (*chosen.used, *chosen.before, *chosen.left_out) if not choice.must]
        self._wait([choice.prompt.id for choice in found], chosen.phrased, earlier)

    def _wait(self, *names: Iterable[str]) -> None:
        self.waiting = list(dict.fromkeys(chain(*names)))
        self._keep({"waiting": self.waiting})

    def _owed(self) -> list[str]:
        """What earlier messages brought in and the agent does not have, as far as that can be known."""
        return list(dict.fromkeys([*self._waited, *(self.waiting or ())]))

    def claims(self) -> bool:
        """Whether it is this hook that gives what waits. Tools can end at the same moment, each with a hook."""
        if not self._file:
            return True
        token = uuid4().hex
        self._keep({"claim": token, "at": time.time()})
        entries = [entry for entry in read_lines(self._file) if isinstance(entry, dict)]
        last = max((index for index, entry in enumerate(entries) if "waiting" in entry), default=0)
        # A hook that was stopped after its claim must not keep the prompts from the agent for good. So the first claim
        # after its time has passed holds, and one that came too early changes nothing for those after it.
        holds, since = "", 0.0
        for entry in entries[last:]:
            if "claim" in entry and (not holds or abs(entry["at"] - since) > _CLAIM):
                holds, since = entry["claim"], entry["at"]
        return holds == token

    def catch_up(self, budget: int | None = None, context: Context | None = None) -> Chosen:
        """What the agent needs now that it works here: what the last messages brought in, and what applies anyway."""
        return self.choose("", budget=budget, context=context, earlier=self._owed())

    def for_message(self, message: str, budget: int) -> Chosen:
        """The prompts for a message to this project: its own, and then what earlier ones brought in and still waits."""
        return self.choose(message, budget=budget, earlier=self._owed())

    def before_response(
        self,
        message: str,
        *,
        use: Sequence[str] | None = None,
        context: Context | None = None,
        start: bool = False,
    ) -> tuple[Chosen, Decision]:
        """Choose the prompts for a message, check both, and put the prompts in force.

        With `start` the session begins anew, but not for a message that is refused because of a slip.
        """
        if start:
            by_id(load(*self.config.libraries), use or ())
            self.forget()
        waiting = self.waiting
        chosen = self.choose(message, use=use, context=context, earlier=waiting or ())
        decision = self.check_message(message, chosen)
        if decision.action != "deny":  # else the agent never sees them
            self.accept(chosen)
            if use is not None and waiting:  # the agent asked for others by name
                given = {choice.prompt.id for choice in chosen.used}
                self._wait(name for name in waiting if name not in given)
        return chosen, decision

    def after_response(self, text: str | None) -> Decision:
        """Check a response. One that nobody can tell is not verified, and never passes as an empty one."""
        if text is None and self.config.verifier:
            return Decision(self.config.unavailable, verified=False, note=_UNHEARD)
        return self._ask("turn-end", role="agent", text=text or "")

    def before_action(self, tool: str, arguments: object) -> Decision:
        return self._ask("before-tool", tool={"name": tool, "input": arguments})

    def after_action(self, tool: str, arguments: object, output: object, failed: bool = False) -> Decision:
        return self._ask("after-tool", tool={"name": tool, "input": arguments, "output": output, "failed": failed})

    def _ask(
        self, event: str, prompts: list[dict] | None = None, context: Context | None = None, /, **details: object
    ) -> Decision:
        config = self.config
        if not config.verifier:
            return Decision("allow", verified=False, note=verifier.NOT_CONFIGURED)
        if config.unavailable == "allow" and self.failures >= _STAND_DOWN:
            return Decision("allow", verified=False, note=STOOD_DOWN)
        question = {
            "version": 1,
            "event": event,
            **details,
            "time_ns": time.time_ns(),
            "session": self.name,
            "context": self.context if context is None else context,
            "prompts": self.in_force if prompts is None else prompts,
        }
        try:
            decision = verifier.ask(config.verifier, question, timeout=config.timeout, cwd=config.root, keep=config.keep)
        except verifier.Unavailable as error:
            # One that says why it cannot judge this step is at work, and may have to hold the next one back.
            self._count(failed=not error.answered)
            note = f"Not verified: {error}."
            if config.unavailable == "allow" and self.failures >= _STAND_DOWN:
                note += f" {STANDS_DOWN}"
            return Decision(config.unavailable, verified=False, note=note)
        self._count(failed=False)
        if decision.errors and decision.action != "deny" and config.unavailable == "deny":
            return replace(decision, action="deny", note="A check could not finish, so the settings hold this step back.")
        return decision
