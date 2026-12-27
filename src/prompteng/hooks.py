"""What happens at each event of an agent's session, for every agent that runs hooks.

An event has the names that Claude Code gave it, as most agents took them over, and the answer
is a `Reply`. What a certain agent calls things, and the form it wants its answer in, is in
`agents.py`. A hook cannot rewrite what a person typed. The prompts go beside the message as
context, which is as near to prepending as most agents allow.

A session can also run in a folder that holds several repositories, as cloud sessions
do. Each one that uses prompteng then answers for itself, and the strictest answer holds.
But only those that a message is about give their prompts with it. The others wait with
theirs until the agent works there.
Nobody chose to run what those repositories name, so their verifiers wait for approval.
"""

from __future__ import annotations

import os
import re
from contextlib import suppress
from dataclasses import dataclass, field, replace
from pathlib import Path

from .choose import Chosen, render
from .config import ConfigError, named
from .context import clip, known_values
from .library import load, missing
from .session import STANDS_DOWN, STOOD_DOWN, Session, clear_unused
from .verifier import NOT_CONFIGURED, NOTHING_ASKED, Decision
from .workspace import TRUST, Workspace, touched, trusted

# Claude Code and Codex replace a longer text by a preview, so prompts and findings stay under 10,000.
_PROMPTS = 8500
_FINDINGS = 1200
_MOST = 9900
_VALUES = 400  # for the values of one context in that list
_CATALOGUE = 1500  # kept for the list of prompts, when what always applies is given again beside it
_FAILED = "prompteng failed, so this step has no prompts and is not verified: {}"
_NEVER_HEARD = "Not verified: this agent does not tell its hooks what it answers, so no response is checked."
_GONE = "Not verified: the verifier that this session had for {} is gone, as its settings name none or are not there."
_HOW_IT_ENDS = "Put them back, or end the session and resume it, to go on without."
_IT_ENDED = "The session goes on without it."
_TELL = "Tell the person that the checks have stopped."
_HELD = "Every step is held back until the person puts this right. Stop, and tell them why."
_ASIDE = re.compile(" ?\x02([^\x03]*)\x03?")  # that has no end where the text was cut short
_WHICH = "prompteng could not find out which project this step is about: {}"
_NO_PROMPTS = "prompteng failed after this step was checked, so it has no prompts: {}"


def _aside(text: str) -> str:
    """Marks what only the person may read, in a notice that an agent may have to pass on."""
    return f"\x02{text}\x03"


def for_person(text: str) -> str:
    return text.replace("\x02", "").replace("\x03", "")


def for_agent(text: str) -> str:
    return _ASIDE.sub("", text)


def _why(error: Exception) -> str:
    return str(error) or type(error).__name__  # some have no text


def failed(error: Exception) -> Reply:
    return Reply(notice=_FAILED.format(_why(error)))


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


@dataclass(frozen=True)
class Reply:
    """What an event is answered with, before it takes the form that the agent wants."""

    context: str = ""  # for the agent, beside the message or after the action
    notice: str = ""  # for the person: read it with `for_person`, or `for_agent` if that one has to pass it on
    decision: str = ""  # "deny" when the step is held back, and "ask" when a person has to allow it
    reason: str = ""  # why it is held back, for the one who can put it right: the person if it is their message

    def __or__(self, other: Reply) -> Reply:
        """This one, with what the other has in place of its own."""
        return Reply(**{name: getattr(other, name) or value for name, value in vars(self).items()})


def _with_prompts(reply: Reply, chosen: Chosen, given: bool = True) -> Reply:
    """An answer with the prompts in front of what else it tells the agent, and with what the person has to know."""
    if given and (block := render(chosen)):
        reply |= Reply(context="\n\n".join(filter(None, [block, reply.context])))
    if chosen.warning:
        reply |= Reply(notice=f"{chosen.warning} {reply.notice}".strip())
    return reply


def _answer(event: str, decision: Decision, payload: dict, share: int = 1, way: str = "") -> Reply:
    """What a decision comes to at each event. `allow` says nothing, so the usual permissions apply.

    A `way` to go on without the checks is told to the person only. An agent that is told one may take it.
    """
    if decision.action == "allow":
        # What stays true for the whole session is said at its start, or once a turn, not at every step.
        silent = decision.note == NOT_CONFIGURED or decision.note == STOOD_DOWN and event != "Stop"
        if not decision.note or silent:
            return Reply()
        # Not every place where an agent runs shows its messages, so the agent passes on that the checks stopped.
        told = decision.note.endswith(STANDS_DOWN) and event != "Stop"
        return Reply(notice=decision.note, context=f"{decision.note} {_TELL}" if told else "")
    found = decision.explain() if decision.verified else decision.note
    text = clip(found if decision.note else f"The verifier answered {decision.action}.\n{found}", _FINDINGS // share)
    whole, beside = text, ""  # for the person
    if way:
        whole, text = f"{text} {way}", f"{text} {_HELD}"
        beside = whole
    held = decision.action in ("ask", "deny")
    if event == "PreToolUse" and held:
        return Reply(decision=decision.action, reason=text, notice=beside)
    if event == "UserPromptSubmit":
        if decision.action == "deny":  # the person reads the reason, and the agent does not
            return Reply(decision="deny", reason=whole)
        return Reply(context=text + ("\nConfirm this with the person first." if held else ""))
    if event == "Stop":
        # One round to put it right. After that the turn ends, and the person is told.
        if held and not payload.get("stop_hook_active"):
            return Reply(decision="deny", reason=text, notice=beside)
        return Reply(notice=whole)
    if event == "PostToolUse" and held:
        return Reply(decision="deny", reason=text, notice=beside)
    # These events hold nothing back. That nothing was verified is for the person too.
    return Reply(context=text, notice="" if decision.verified else whole)


@dataclass
class _Project:
    """One project of the session, and its part in the answer to one event."""

    payload: dict
    place: Path  # its folder, or its settings file
    below: bool = False  # found below the session's folder
    above: bool = False  # it is the session's folder, so settings above that count for it too
    strange: bool = False  # nobody has said that its settings may name a command that runs
    share: int = 1  # how many projects there are
    aside: bool = False  # the message is about others, so this one's prompts wait until the agent works here
    here: bool = False  # the agent has just worked in it
    had: str = ""  # its `unavailable`, if it had a verifier in this session
    lost: bool = False  # nothing of it is there any more
    gone: bool = False  # it had a verifier, and now has none
    uncompacted: bool = False  # it was not there when the agent's memory was compacted
    session: Session | None = None
    deny: bool = False  # its settings close what cannot be verified
    note: str = NOT_CONFIGURED  # why nothing is verified, when no verifier is asked
    way: str = ""  # what the person can do about that
    chosen: Chosen | None = None  # for the message, unless its own verifier holds it back
    checked: Reply | None = None  # what the verifier's decision alone comes to, once there is one
    reply: Reply = field(default_factory=Reply)

    @property
    def name(self) -> str:
        """What it is called where several answer. A folder can hold a repository of its own name."""
        name, folder = self.place.name, self.place.parent.name
        return f"{folder}/{name}" if self.below and name == folder else name

    @property
    def whole_note(self) -> str:
        """The note for the person."""
        return f"{self.note} {self.way}".rstrip()

    @property
    def event(self) -> str:
        return self.payload.get("hook_event_name", "")

    @property
    def anew(self) -> bool:
        """Whether the session begins or is taken up again. What is gone by then no longer counts.

        After a resume this is told. A session that was cleared is a new one to Claude Code, with another name.
        """
        return self.event == "SessionStart" and self.payload.get("source") != "compact"

    def _open(self) -> Session:
        if self.session:
            return self.session
        self.deny = self.had == "deny"  # until its settings can be read
        config = None if self.lost else named(self.place, above=self.above)
        if self.had and not (config and config.verifier):
            self.gone, self.note = True, _GONE.format(self.place)
            if self.anew:
                self.note += f" {_IT_ENDED}"
            else:
                self.way = _aside(_HOW_IT_ENDS)
        if not config or self.gone and self.deny and self.event != "SessionStart":  # that one holds nothing back
            raise ConfigError(self.note)
        self.deny = config.unavailable == "deny"
        if config.verifier and (self.had or self.deny):
            self.had = config.unavailable  # also if nobody approved it, so that what it closed stays closed without it
        whose = self.place if self.below else config.root
        if self.strange and config.verifier and not trusted(whose):
            name, folder = self.name if self.below else whose.name, whose.parent
            self.note = f"Not verified: the verifier of {name} is a command that nobody approved for {folder}."
            real = whose.resolve()  # a link does not approve what it leads to
            both = real.is_relative_to(folder.resolve())
            which = f"that folder, or to the one of {name}" if both else real
            self.way = _aside(f"To run it, set {TRUST} to {which}.")
            if self.deny:
                raise ConfigError(self.note)
            config = replace(config, verifier=())
        if self.share > 1:
            config = replace(config, project=self.name)
        self.session = Session(config, self.payload.get("session_id", ""))
        if self.uncompacted:
            with suppress(Exception):  # it stays on the list then, and a fault in its prompts takes no check away
                self.session.compacted()
                if self.below and self.event not in ("SessionStart", "UserPromptSubmit"):
                    self.session.hold(self.session.catch_up(), message=False)  # until the agent works here
                self.uncompacted = False
        return self.session

    def _fail(self, error: Exception) -> None:
        # What the verifier found before the fault stays, and what it held back stays held.
        found = self.checked or Reply()
        note, way = _why(error), self.way
        if note != self.note:  # that a verifier is gone or not approved is no fault in here
            note, way = (_FAILED if self.checked is None else _NO_PROMPTS).format(note), ""
        if not found.decision and (self.deny or isinstance(error, ConfigError) and error.deny):
            decision = Decision("deny", verified=False, note=note)
            self.reply = found | _answer(self.event, decision, self.payload, self.share, way)
        elif self.lost:
            self.reply = self._unchecked()
        else:
            self.reply = found | Reply(notice=" ".join(filter(None, [note, way, found.notice])))

    def wants(self) -> int:
        """How many characters it would add to the context if there were no other project."""
        with suppress(Exception):  # it is told when the project answers
            if self.event == "UserPromptSubmit" and not self.aside:
                return len(render(self._open().for_message(self.payload.get("prompt", ""), _PROMPTS)))
            if self.late:
                return len(render(self._open().catch_up(_PROMPTS)))
            if self.event == "SessionStart":
                whole = self.payload.get("source") == "compact" and not self.aside
                return _PROMPTS if whole else len(catalogue(self._open()))
        return 0

    @property
    def late(self) -> bool:
        """Whether the agent works here now without what the last message brought in."""
        return self.here and self._open().waiting is not None

    def names_itself(self) -> bool:
        """Whether the message says this project's name."""
        with suppress(Exception):
            return touched(self.place, self._open().heard(self.payload.get("prompt", "")).words)
        return False  # it cannot be read, and says so when it answers

    def answer(self, room: int) -> None:
        """Set the reply. A fault never leaves the others without theirs."""
        try:
            session = self._open()
            self.reply = self._respond(session, room)
            why = "" if self.gone else self._unverified(session)
            # The start tells it. No start may have come, or it failed, or the settings changed after it.
            if why and self.event in ("SessionStart", "UserPromptSubmit") and session.first(for_agent(why)):
                if why not in self.reply.notice:
                    self.reply |= Reply(notice=f"{self.reply.notice} {why}".strip())
        except Exception as error:  # any fault at all, so that it reaches the person
            self._fail(error)

    def settle(self) -> None:
        """Put the prompts in force, once it is known that the agent gets them."""
        try:
            message = self.event == "UserPromptSubmit"
            if self.session and self.chosen and self.aside:
                self.session.hold(self.chosen, message=message)
            elif self.session and self.chosen:
                # Another plugin can still hold the message back, and no hook tells of that.
                self.session.accept(self.chosen, sure=not message, message=message)
        except Exception as error:
            self._fail(error)

    def _unverified(self, session: Session) -> str:
        """Why nothing is verified, or no response, which the person is told once."""
        if session.config.verifier:
            return _NEVER_HEARD if self.payload.get("never_heard") else ""
        return self.whole_note

    def _unchecked(self) -> Reply:
        """That its verifier is gone, once a turn. What the agent does then needs no word of it at every step."""
        if self.event in ("SessionStart", "UserPromptSubmit"):
            return Reply(notice=self.whole_note, context=f"{self.note} {_TELL}")
        return Reply(notice=self.whole_note) if self.event == "Stop" else Reply()

    def _say(self, session: Session, decision: Decision) -> Reply:
        """The decision as an answer. That no check is set up for a step is told with the first one of its kind."""
        if self.gone:
            return self._unchecked()
        if decision.note.startswith(NOTHING_ASKED) and not session.first(self.event.removesuffix("Failure")):
            return Reply()
        return _answer(self.event, decision, self.payload, self.share)

    def _respond(self, session: Session, room: int) -> Reply:
        event, payload = self.event, self.payload
        tool, arguments = payload.get("tool_name", ""), payload.get("tool_input")
        if event == "SessionStart":
            if payload.get("source") in ("startup", "clear"):
                session.forget()  # after a resume the agent still has its prompts
            session.restart(self.anew)
            gap = missing(*session.config.libraries)
            again, notes = "", [gap, self._unverified(session)]
            if payload.get("source") == "compact" and self.aside:
                session.compacted()
                self.chosen = session.catch_up()
            elif payload.get("source") == "compact":
                # It may work on for hours before the next message, so what always applies comes back now.
                session.compacted()
                self.chosen = session.catch_up(room - min(_CATALOGUE, room // 4))
                again = render(self.chosen)
                notes.insert(0, self.chosen.warning)
            closed = self.gone and self.had == "deny" and not self.anew
            told = f"{self.note} {_HELD if closed else _TELL}" if self.gone else ""
            listed = catalogue(session, room - len(gap) - len(again) - len(told))
            return Reply("\n".join(filter(None, [again, listed, gap, told])), " ".join(filter(None, notes)))
        if event == "UserPromptSubmit":
            message = payload.get("prompt", "")
            chosen = session.choose(message, budget=_PROMPTS) if self.aside else session.for_message(message, room)
            if self.aside:
                self.chosen = chosen
                # What the person has to know of the settings is said with the first message, whatever that is about.
                chosen = replace(chosen, used=(), before=(), left_out=(), ended=(), again=(), missed="")
                self.checked = reply = self._say(session, session.check_message(message, chosen))
                return _with_prompts(reply, chosen, given=False)
            self.checked = reply = self._say(session, session.check_message(message, chosen))
            if not reply.decision:
                self.chosen = chosen
            return _with_prompts(reply, chosen, given=bool(self.chosen))
        # What a subagent does in the background shows nothing about the message to the agent.
        if event in ("PreToolUse", "PostToolUse", "PostToolUseFailure", "Stop") and not payload.get("agent_id"):
            session.arrived()
        if event == "Stop" and payload.get("never_heard"):
            return Reply()  # as was said at the start
        if event == "PreToolUse":
            decision = session.before_action(tool, arguments)
        elif event == "PostToolUse":
            decision = session.after_action(tool, arguments, payload.get("tool_response"))
        elif event == "PostToolUseFailure":
            decision = session.after_action(tool, arguments, payload.get("error"), failed=True)
        elif event == "Stop":
            said = payload.get("last_assistant_message")
            if callable(said):  # it takes a while to find that out
                said = said() if session.config.verifier else None
            decision = session.after_response(said)
        else:
            return Reply()
        self.checked = reply = self._say(session, decision)
        if self.late and session.claims():
            self.chosen = session.catch_up(room)
            reply = _with_prompts(reply, self.chosen)
        return reply


def _turn_to(projects: list[_Project], workspace: Workspace, payload: dict) -> list[str]:
    """Find out which projects an event is about: those that a message names, or else those the agent works in.

    While neither is known a message is for all of them, so that no prompt is missed. The folder that holds them
    is no choice between them: its own prompts are for every message. Returns those that the message names.
    """
    event = payload.get("hook_event_name")
    named: list[str] = []
    if event in ("PostToolUse", "PostToolUseFailure") and not payload.get("agent_id"):
        used = workspace.works_in(payload)
        for project in projects:
            project.here = project.place.name in used
        return named
    about = workspace.at_work()
    if event == "UserPromptSubmit":
        named = [project.place.name for project in projects if project.names_itself()]
        about = named or about
    elif payload.get("source") != "compact":
        return named
    for project in projects:
        project.aside = bool(about) and project.place.name not in about
    return named


def respond(payload: dict, settings: Path | None = None) -> Reply:
    """The answer to one event of a session.

    A fault here never stops the agent, unless the settings say that an unverified step is
    denied, and it is never hidden: the person sees it.
    """
    try:
        folder = Path(os.environ.get("CLAUDE_PROJECT_DIR") or payload.get("cwd") or ".").resolve()
        workspace = Workspace(folder, payload, settings)
        places = [*workspace.projects, *workspace.lost]
    except Exception as error:
        return failed(error)
    projects = [
        _Project(
            payload,
            place,
            below=not settings and place != folder,
            above=not settings and place == folder,
            strange=not settings and (place != folder or not payload.get("trusted", True)),
            share=len(places),
            had=workspace.had.get(str(place), ""),
            lost=place in workspace.lost,
            uncompacted=str(place) in workspace.uncompacted,
        )
        for place in places
    ]
    named: list[str] = []
    lost = ""  # why it is not known which projects this is about, which keeps none of them from its answer
    if len(projects) > 1:
        try:
            named = _turn_to([each for each in projects if each.below and not each.lost], workspace, payload)
        except Exception as error:
            lost = _WHICH.format(_why(error))
    # Those that want the least go first, so that the room they leave goes to the others.
    left = _PROMPTS
    turns = sorted(projects, key=_Project.wants) if len(projects) > 1 else projects
    for turn, project in enumerate(turns):
        project.answer(left // (len(turns) - turn))
        left -= len(project.reply.context)
    # A message that is held back brings nothing. After an action, what was found and the prompts both arrive.
    if projects and projects[0].event != "UserPromptSubmit" or not any(project.reply.decision for project in projects):
        if len(projects) > 1 and projects[0].event == "UserPromptSubmit":
            workspace.message(named)
        for project in projects:
            project.settle()
    had = {str(each.place): each.had for each in projects if each.had and not (each.gone and each.anew)}
    opened = {str(each.place): each.session.config for each in projects if each.session}
    told = [str(each.place) for each in projects if each.session and not each.uncompacted]
    begins = payload.get("hook_event_name") == "SessionStart"
    workspace.keep_uncompacted(told, begins and payload.get("source") == "compact")
    if begins:
        with suppress(OSError, RuntimeError):  # there is no home folder, or it is closed to us
            clear_unused()  # after every project has written to its own file, however old that was
    workspace.keep_verifiers(had | {place: config.unavailable for place, config in opened.items() if config.verifier})
    if len(projects) == 1:
        return projects[0].reply
    reply = _join(payload.get("hook_event_name", ""), {project.name: project.reply for project in projects})
    return reply | Reply(notice=f"{lost} {reply.notice}".strip()) if lost else reply


def _join(event: str, replies: dict[str, Reply]) -> Reply:
    """One answer out of those of several projects."""

    def said(texts: dict[str, str]) -> str:
        """What the projects say, each with its name, and once where all say the same."""
        if len(texts) == len(replies) and len(set(texts.values())) == 1:
            return next(iter(texts.values()))
        return clip("\n".join(f"{name}: {text}" for name, text in texts.items()), _PROMPTS)

    held = {name: reply for name, reply in replies.items() if reply.decision}
    decisions = {reply.decision for reply in held.values()}
    # A message that is held back brings nothing with it.
    contexts = [] if held and event == "UserPromptSubmit" else [reply.context for reply in replies.values()]
    return Reply(
        context=clip("\n\n".join(filter(None, contexts)), _MOST),
        notice=said({name: reply.notice for name, reply in replies.items() if reply.notice}),
        decision="deny" if "deny" in decisions else "ask" if held else "",
        reason=said({name: reply.reason for name, reply in held.items()}),
    )
