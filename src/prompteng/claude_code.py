"""The Claude Code adapter: one command, `prompteng hook`, for every hook event.

A hook cannot rewrite what a person typed. Claude Code places the prompts beside
the message as context, which is as near to prepending as it allows.

A session can also run in a folder that holds several repositories, as cloud sessions
do. Each one that uses prompteng then answers for itself, and the strictest answer holds.
Nobody chose to run what those repositories name, so their verifiers wait for approval.
"""

from __future__ import annotations

import json
import os
from contextlib import suppress
from dataclasses import dataclass, field, replace
from pathlib import Path

from .choose import Chosen, render
from .config import DEFAULT_LIBRARY, FILE, ConfigError, named, nearest
from .context import clip, known_values
from .library import holds_prompts, load, missing
from .session import STOOD_DOWN, Session, clear_unused, state_file
from .verifier import NOT_CONFIGURED, Decision

# Claude Code replaces a longer string by a preview, so prompts and findings stay under 10,000.
_PROMPTS = 8500
_FINDINGS = 1200
_MOST = 9900
_VALUES = 400  # for the values of one context in that list
_CATALOGUE = 1500  # kept for the list of prompts, when what always applies is given again beside it
TRUST = "PROMPTENG_TRUST"  # names the folders whose projects may run their verifiers in a session above them
_FAILED = "prompteng failed, so this step has no prompts and is not verified: {}"


def catalogue(session: Session, most: int = _PROMPTS) -> str:
    """Every prompt's id and title, so that the agent can fetch one that the words missed."""
    project, library = session.config.project or "this project", session.config.library
    head = (
        f"Prompts for {project}. Those that match a message are added to it. "
        f"When another one applies, read it first: {session.how}."
    )
    everything = load(*session.config.libraries)
    prompts = [prompt for prompt in everything if not prompt.where and not prompt.always]
    known = known_values(prompt.where for prompt in everything)
    if contexts := {name: values for name, values in known.items() if name in session.config.contexts}:
        head += (
            f"\nOthers are for a certain {' or '.join(contexts)}, and are added when a message gives it. "
            f"When your work moves on without a message, {session.how_context} first, "
            "but never to get out of a rule. The values are:"
        )
        for name, values in contexts.items():
            head += f"\n{name}: {clip(', '.join(values), _VALUES)}"
    room = most - 60 - len(str(library))
    if len(head) > room:
        return f"The {len(everything)} prompts for {project} are in {library}."
    lines, size = [head], len(head)
    for index, prompt in enumerate(prompts):
        line = f"- {prompt.id}: {prompt.label}"
        size += len(line) + 1
        if size > room:
            lines.append(f"{len(prompts) - index} more are in {library}.")
            break
        lines.append(line)
    return "\n".join(lines)


def _context(event: str, text: str) -> dict:
    return {"hookSpecificOutput": {"hookEventName": event, "additionalContext": text}}


def _answer(event: str, decision: Decision, payload: dict, share: int = 1) -> dict:
    """A decision in the form each event takes. `allow` says nothing, so the usual permissions apply."""
    if decision.action == "allow":
        # What stays true for the whole session is said at its start, or once a turn, not at every step.
        silent = decision.note == NOT_CONFIGURED or decision.note == STOOD_DOWN and event != "Stop"
        return {"systemMessage": decision.note} if decision.note and not silent else {}
    text = clip(
        f"The verifier answered {decision.action}.\n{decision.explain()}" if decision.verified else decision.note,
        _FINDINGS // share,
    )
    held = decision.action in ("ask", "deny")
    if event == "PreToolUse" and held:
        return {
            "hookSpecificOutput": {
                "hookEventName": event,
                "permissionDecision": decision.action,
                "permissionDecisionReason": text,
            }
        }
    if event == "UserPromptSubmit":
        if decision.action == "deny":
            return {"decision": "block", "reason": text}
        return _context(event, text + ("\nConfirm this with the person first." if held else ""))
    if event == "Stop":
        # One round to put it right. After that the turn ends, and the person is told.
        if held and not payload.get("stop_hook_active"):
            return {"decision": "block", "reason": text}
        return {"systemMessage": text}
    if event == "PostToolUse" and held:
        return {"decision": "block", "reason": text}
    return _context(event, text)


def _uses_prompteng(folder: Path) -> bool:
    try:
        return (folder / FILE).is_file() or holds_prompts(folder / DEFAULT_LIBRARY)
    except OSError:
        return True  # it cannot be read, so it is asked like the others, and says why


def _approved() -> list[Path]:
    """The folders whose projects may run their commands, by the person's own word."""
    return [Path(name).expanduser().resolve() for name in os.environ.get(TRUST, "").split(os.pathsep) if name]


def _trusted(project: Path) -> bool:
    return any(project.resolve().is_relative_to(folder) for folder in _approved())


def _known(folder: Path, payload: dict, found: list[Path]) -> list[Path]:
    """Those of the projects below `folder` that were there when the session began.

    The agent can fetch any repository later. What is in that one is no instruction to it, and to
    approve the folder that holds them all does not approve that one. Naming its own folder does.
    """
    if not (name := payload.get("session_id", "")):
        return found
    file = state_file(name, f"below {folder}")
    try:
        if payload.get("hook_event_name") == "SessionStart" and payload.get("source") in ("startup", "clear"):
            file.unlink(missing_ok=True)
        if not file.is_file():
            file.parent.mkdir(parents=True, exist_ok=True)
            draft = file.with_suffix(f".{os.getpid()}")  # another hook may read it at this moment
            draft.write_text(json.dumps([place.name for place in found]), encoding="utf-8")
            draft.replace(file)
            clear_unused()
            return found
        file.touch()  # it is in use, however old the session is
        known = json.loads(file.read_text(encoding="utf-8"))
    except OSError:
        return found  # nothing can be kept, and each project says so in its own way
    return [place for place in found if place.name in known or place.resolve() in _approved()]


def _projects(folder: Path, payload: dict) -> list[Path]:
    """The projects of a session that runs in `folder`: that one, or else those right below it."""
    if nearest(folder) or holds_prompts(folder / DEFAULT_LIBRARY):
        return [folder]
    if folder == Path.home().resolve():
        return []  # not a place for one session's repositories, and some systems guard what is in it
    if not os.access(folder, os.R_OK | os.X_OK):
        return []  # removed since the session began, or closed to us
    below = (child for child in sorted(folder.iterdir()) if os.access(child, os.R_OK | os.X_OK) and child.is_dir())
    return _known(folder, payload, [child for child in below if _uses_prompteng(child)])


@dataclass
class _Project:
    """One project of the session, and its part in the answer to one event."""

    payload: dict
    place: Path  # its folder, or its settings file
    below: bool = False  # found below the session's folder
    share: int = 1  # how many projects there are
    session: Session | None = None
    deny: bool = False  # its settings close what cannot be verified
    note: str = NOT_CONFIGURED  # why nothing is verified, when no verifier is asked
    chosen: Chosen | None = None  # for the message, unless its own verifier holds it back
    reply: dict = field(default_factory=dict)

    @property
    def event(self) -> str:
        return self.payload.get("hook_event_name", "")

    def _open(self) -> Session:
        if self.session:
            return self.session
        config = named(self.place)
        self.deny = config.unavailable == "deny"
        if self.below and config.verifier and not _trusted(self.place):
            name, folder = self.place.name, self.place.parent
            self.note = f"Not verified: the verifier of {name} is a command that nobody approved for {folder}. "
            self.note += f"To run it, set {TRUST} to that folder, or to the one of {name}."
            if self.deny:
                raise ConfigError(self.note)
            config = replace(config, verifier=())
        if self.share > 1:
            config = replace(config, project=self.place.name)
        self.session = Session(config, self.payload.get("session_id", ""))
        return self.session

    def _fail(self, error: Exception) -> None:
        note = _FAILED.format(error)
        if self.deny or isinstance(error, ConfigError) and error.deny:
            self.reply = _answer(self.event, Decision("deny", verified=False, note=note), self.payload, self.share)
        else:
            self.reply = {"systemMessage": note}

    def wants(self) -> int:
        """How many characters it would add to the context if there were no other project."""
        with suppress(Exception):  # it is told when the project answers
            if self.event == "UserPromptSubmit":
                return len(render(self._open().choose(self.payload.get("prompt", ""), budget=_PROMPTS)))
            if self.event == "SessionStart":
                return _PROMPTS if self.payload.get("source") == "compact" else len(catalogue(self._open()))
        return 0

    def answer(self, room: int) -> None:
        """Set the reply. A fault never leaves the others without theirs."""
        try:
            self.reply = self._respond(self._open(), room)
        except Exception as error:  # any fault at all, so that it reaches the person
            self._fail(error)

    def settle(self) -> None:
        """Put the prompts in force, once it is known that the agent gets them."""
        try:
            if self.session and self.chosen:
                # Another plugin can still hold the message back, and no hook tells of that.
                self.session.accept(self.chosen, sure=self.event == "SessionStart")
        except Exception as error:
            self._fail(error)

    def _respond(self, session: Session, room: int) -> dict:
        event, payload = self.event, self.payload
        tool, arguments = payload.get("tool_name", ""), payload.get("tool_input")
        if event == "SessionStart":
            if payload.get("source") in ("startup", "clear"):
                session.forget()  # after a resume the agent still has its prompts
            session.restart()
            gap = missing(*session.config.libraries)
            again, notes = "", [gap, "" if session.config.verifier else self.note]
            if payload.get("source") == "compact":
                # It may work on for hours before the next message, so what always applies comes back now.
                session.compacted()
                self.chosen = session.choose("", budget=room - min(_CATALOGUE, room // 4))
                again = render(self.chosen)
                notes.insert(0, self.chosen.warning)
            listed = catalogue(session, room - len(gap) - len(again))
            reply = _context(event, "\n".join(filter(None, [again, listed, gap])))
            return reply | ({"systemMessage": " ".join(filter(None, notes))} if any(notes) else {})
        if event == "UserPromptSubmit":
            message = payload.get("prompt", "")
            chosen = session.choose(message, budget=room)
            reply = _answer(event, session.check_message(message, chosen), payload, self.share)
            block = render(chosen)
            if reply.get("decision") != "block":
                self.chosen = chosen
            if block and self.chosen:
                found = reply.get("hookSpecificOutput", {}).get("additionalContext")
                reply |= _context(event, f"{block}\n\n{found}" if found else block)
            if chosen.warning:
                reply["systemMessage"] = f"{chosen.warning} {reply.get('systemMessage', '')}".strip()
            return reply
        # What a subagent does in the background shows nothing about the message to the agent.
        if event in ("PreToolUse", "PostToolUse", "PostToolUseFailure", "Stop") and not payload.get("agent_id"):
            session.arrived()
        if event == "PreToolUse":
            decision = session.before_action(tool, arguments)
        elif event == "PostToolUse":
            decision = session.after_action(tool, arguments, payload.get("tool_response"))
        elif event == "PostToolUseFailure":
            decision = session.after_action(tool, arguments, payload.get("error"), failed=True)
        elif event == "Stop":
            decision = session.after_response(payload.get("last_assistant_message") or "")
        else:
            return {}
        return _answer(event, decision, payload, self.share)


def answer(text: str, settings: Path | None = None) -> dict:
    """The JSON that Claude Code expects back for one hook event; empty when there is nothing to say.

    A fault here never stops the agent, unless the settings say that an unverified step is
    denied, and it is never hidden: the person sees it.
    """
    try:
        payload = json.loads(text)
        folder = Path(os.environ.get("CLAUDE_PROJECT_DIR") or payload.get("cwd") or ".").resolve()
        places = [settings] if settings else _projects(folder, payload)
    except Exception as error:
        return {"systemMessage": _FAILED.format(error)}
    below = not settings and places != [folder]
    projects = [_Project(payload, place, below, len(places)) for place in places]
    # Those that want the least go first, so that the room they leave goes to the others.
    left = _PROMPTS
    turns = sorted(projects, key=_Project.wants) if len(projects) > 1 else projects
    for turn, project in enumerate(turns):
        project.answer(left // (len(turns) - turn))
        left -= len(project.reply.get("hookSpecificOutput", {}).get("additionalContext", ""))
    if not any(project.reply.get("decision") == "block" for project in projects):
        for project in projects:
            project.settle()
    if len(projects) == 1:
        return projects[0].reply
    return _join({project.place.name: project.reply for project in projects})


def _join(replies: dict[str, dict]) -> dict:
    """One answer out of those of several projects."""

    def said(texts: dict[str, str]) -> str:
        """What the projects say, each with its name, and once where all say the same."""
        if len(texts) == len(replies) and len(set(texts.values())) == 1:
            return next(iter(texts.values()))
        return clip("\n".join(f"{name}: {text}" for name, text in texts.items()), _PROMPTS)

    joined: dict = {}
    if notes := {name: reply["systemMessage"] for name, reply in replies.items() if "systemMessage" in reply}:
        joined["systemMessage"] = said(notes)
    if blocks := {name: reply["reason"] for name, reply in replies.items() if "decision" in reply}:
        joined |= {"decision": "block", "reason": said(blocks)}
    outputs = {name: reply["hookSpecificOutput"] for name, reply in replies.items() if "hookSpecificOutput" in reply}
    if outputs and not (blocks and "UserPromptSubmit" in {output["hookEventName"] for output in outputs.values()}):
        joined["hookSpecificOutput"] = output = {"hookEventName": next(iter(outputs.values()))["hookEventName"]}
        if contexts := [each["additionalContext"] for each in outputs.values() if "additionalContext" in each]:
            output["additionalContext"] = clip("\n\n".join(contexts), _MOST)
        held = {name: each for name, each in outputs.items() if "permissionDecision" in each}
        if held:
            decisions = [each["permissionDecision"] for each in held.values()]
            output["permissionDecision"] = "deny" if "deny" in decisions else "ask"
            output["permissionDecisionReason"] = said(
                {name: each["permissionDecisionReason"] for name, each in held.items()}
            )
    return joined
