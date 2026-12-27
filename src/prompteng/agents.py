"""What each agent calls the events of a session, and the form it wants its answers in.

`hooks.py` knows one set of names. Here an agent's event is put into them, and the reply into what that
agent takes. A program that somebody writes for another agent uses `plain`, which docs/adapters.md describes.
"""

from __future__ import annotations

import hashlib
import json
import os
import sys
import time
from collections.abc import Callable
from contextlib import suppress
from dataclasses import dataclass, replace
from datetime import datetime
from functools import cache, partial
from pathlib import Path
from typing import Any

from .context import clip
from .hooks import Reply, failed, for_agent, for_person, respond
from .session import state_file
from .verifier import NOT_CONFIGURED

_START, _MESSAGE, _BEFORE, _AFTER, _END = "SessionStart", "UserPromptSubmit", "PreToolUse", "PostToolUse", "Stop"
_AFTER_FAILURE = "PostToolUseFailure"
_ALL = (_START, _MESSAGE, _BEFORE, _AFTER, _AFTER_FAILURE, _END)
_GEMINI = {"BeforeAgent": _MESSAGE, "BeforeTool": _BEFORE, "AfterTool": _AFTER, "AfterAgent": _END}
_OURS = {event: event for event in _ALL} | _GEMINI
_FIELDS = {  # what `hooks.py` reads, and what else that is called
    "tool_response": ("tool_result", "tool_output"),
    "last_assistant_message": ("response_text", "prompt_response"),
    "stop_hook_active": ("continuation_active",),
}
_GLUED = "<hook_context>"  # what `gemini -p` puts around the words of its hooks, in front of the first message
_MAIN = "main"  # what Kimi Code calls the agent that is no subagent
_CUT = 2000  # characters of a tool's output that Kimi Code shows to a hook, as JavaScript counts them
_WRITES = 2.0  # seconds that Copilot has for writing down what the agent said
_ROOM = 9_900  # characters. Claude Code and Codex cut a longer text at 10,000, and Copilot CLI one after an action
_MORE = 20_000  # what some were seen to take whole beside a message
_SOME = 1200  # of a text that could not be kept, for the person
_UNKEPT = "prompteng could not keep this for the agent, which was not told: {}"
_PASS_ON = "Tell the person: "
_ELSEWHERE = "This is about what a subagent did with {}: {}"
_SEE = "What they can do is in prompteng's docs/settings.md, under 'When the verifier gives no answer'."
_ALONE = "Only the person can allow this step, and they can't be asked here. Tell them what it is for and stop."

_Form = Callable[[str, Reply, dict], dict]


def _specific(event: str, **output: str) -> dict:
    return {"hookSpecificOutput": {"hookEventName": event, **output}} if output else {}


def _permission(event: str, reply: Reply) -> dict:
    return _specific(event, permissionDecision=reply.decision, permissionDecisionReason=reply.reason)


def _claude_code(event: str, reply: Reply, payload: dict) -> dict:
    answer: dict[str, Any] = {"systemMessage": reply.notice} if reply.notice else {}
    output = {"additionalContext": reply.context} if reply.context else {}
    if reply.decision and event == _BEFORE:
        output |= _permission(event, reply)["hookSpecificOutput"]
    elif reply.decision:
        answer |= {"decision": "block", "reason": reply.reason}
    return answer | _specific(event, **output)


def _copilot(event: str, reply: Reply, payload: dict) -> dict:
    """Copilot reads the context one level higher, but for the event before an action."""
    if event == _BEFORE or not reply.context:
        return _claude_code(event, reply, payload)
    return _claude_code(event, replace(reply, context=""), payload) | {"additionalContext": reply.context}


def _gemini(event: str, reply: Reply, payload: dict) -> dict:
    """Gemini CLI has one way to hold a step back, whatever the step, and names of its own for the events."""
    ours = _AFTER if event == _AFTER_FAILURE else event  # it has one event for both
    own = next((name for name, each in _GEMINI.items() if each == ours), event)
    answer = _claude_code(own, replace(reply, decision="", reason=""), payload)
    return answer | ({"decision": "deny", "reason": reply.reason} if reply.decision else {})


def _kimi(event: str, reply: Reply, payload: dict) -> dict:
    """Kimi Code has one way too, and after an action it takes nothing but a new output for the tool."""
    if reply.decision:
        return _permission(event, reply)
    if event == _AFTER and reply.context:
        return _specific(event, updatedToolOutput=f"{payload['tool_response']}\n\n{reply.context}")
    return _claude_code(event, reply, payload)


def _standard(event: str, reply: Reply, payload: dict) -> dict:
    """Agent Plugins 1.1, where an answer says one thing and nothing else."""
    if reply.decision:
        return {"decision": "continue" if event == _END else "deny", "reason": reply.reason}
    return {"additional_context": reply.context} if reply.context else {}


def _plain(event: str, reply: Reply, payload: dict) -> dict:
    return {name: value for name, value in vars(reply).items() if value}


@dataclass(frozen=True)
class Agent:
    form: _Form
    asks: bool = True  # whether a hook can have it ask the person to allow a step
    shows: tuple[str, ...] = _ALL  # the events at which a hook can tell the person something
    everywhere: bool = True  # whether it can so wherever the agent runs, and not only in its terminal
    ends: bool = True  # whether it tells its hooks what the response was
    silent: bool = False  # whether it leaves the response out, or says null, when there was none
    vouches: bool = False  # whether it runs hooks only in a folder of which the person has said that they trust it
    keeps: bool = False  # whether the model gets both a tool's output and what a hook objects to in it
    deaf: tuple[str, ...] = ()  # the events at which a hook can't tell the model something
    only: tuple[str, ...] = ()  # the tools after which it can, if not after all of them
    session: str = ""  # the variable that tells the commands it runs which session they are in
    room: int = _ROOM  # characters that it takes beside a message
    compacts: str = ""  # its event for a compaction, if no start of a session follows that says so


AGENTS = {
    "claude-code": Agent(_claude_code, silent=True, vouches=True, keeps=True),
    "codex": Agent(_claude_code, asks=False, everywhere=False, silent=True, session="CODEX_SESSION_ID"),
    "copilot": Agent(
        _copilot, shows=(), room=_MORE, session="COPILOT_AGENT_SESSION_ID", compacts="PreCompact"
    ),
    "gemini-cli": Agent(
        _gemini, asks=False, everywhere=False, deaf=(_BEFORE,), room=_MORE, compacts="PreCompress"
    ),
    "kimi-code": Agent(
        _kimi,
        asks=False,
        shows=(),
        deaf=(_BEFORE, _AFTER_FAILURE),
        only=("Bash", "Edit", "Glob", "Grep", "Read", "Write"),  # others can give a picture, which it would lose
        room=_MORE,
        session="KIMI_CODE_SESSION_ID",
        compacts="PostCompact",
    ),
    "opencode": Agent(_plain, asks=False, everywhere=False, deaf=(_BEFORE,), room=_MORE, compacts="PostCompact"),
    "qwen-code": Agent(
        _claude_code, shows=(_END,), everywhere=False, silent=True, session="QWEN_CODE_SESSION_ID"
    ),
    "agent-plugins": Agent(_standard, asks=False, shows=(), ends=False, deaf=(_BEFORE,)),
    "plain": Agent(_plain, keeps=True),
}
# One that has taken over the hooks of Claude Code, as far as anybody can tell. Nothing is known of what it can do.
_UNKNOWN = Agent(_claude_code, asks=False, everywhere=False)


def _is_claude_code(payload: dict) -> bool:
    """Whether it names the session to its hooks, or as older versions do not, keeps its record where Claude Code does.

    An agent that only took over its hooks can run them in any folder, so such a one must not pass for it.
    """
    session, record = payload.get("session_id"), Path(str(payload.get("transcript_path")))
    if not session or session == os.environ.get("CLAUDE_CODE_SESSION_ID"):
        return bool(session)
    with suppress(RuntimeError):  # there is no home folder
        own = Path(os.environ.get("CLAUDE_CONFIG_DIR") or "~/.claude").expanduser()
        return record.name == f"{session}.jsonl" and record.parent.parent == own / "projects"
    return False


def _whose(payload: dict) -> Agent:
    """The agent that runs this hook. Several take the plugin of Claude Code, and set variables of their own."""
    root, session = os.environ.get("PLUGIN_ROOT"), payload.get("session_id")
    if _is_claude_code(payload):
        name = "claude-code"
    elif os.environ.get("COPILOT_PLUGIN_ROOT"):  # which the commands that its agent runs don't have
        name = "copilot"
    elif session and session == os.environ.get("QWEN_CODE_SESSION_ID"):
        name = "qwen-code"
    elif root and root == os.environ.get("CLAUDE_PLUGIN_ROOT") or "turn_id" in payload:
        # It gives a turn with every event but the start. Another one may keep the response to itself.
        return replace(AGENTS["codex"], silent="turn_id" in payload)
    elif payload.get("hook_event_name") in (*_GEMINI, "PreCompress"):
        name = "gemini-cli"
    else:
        return _UNKNOWN
    return AGENTS[name]


def _compacted(given: dict, agent: Agent) -> bool:
    if not agent.compacts or given.get("hook_event_name") != agent.compacts:
        return False
    if given.get("agent_id") not in (None, "", _MAIN):  # that was the memory of a subagent
        return False
    # Before each turn Gemini CLI says `auto`, and then mostly finds that there is nothing to compact.
    return agent.form is not _gemini or given.get("trigger") != "auto"


def _last_words(payload: dict) -> str | None:
    """What the agent said at the end of its turn, out of Copilot's own record, or None if that isn't there.

    The record lags behind. It is up to date once it has the start of this very hook.
    """
    this, whole = datetime.fromisoformat(payload["timestamp"]).timestamp(), False
    for line in reversed(Path(payload["transcript_path"]).read_bytes().splitlines()):
        entry = json.loads(line)
        kind, data = entry["type"], entry["data"]
        if kind == "hook.start" and data["hookType"] == "agentStop":
            whole |= abs(data["input"]["timestamp"] / 1000 - this) < 0.0005
        elif kind == "assistant.message" and not data.get("parentToolCallId"):  # that would be a subagent
            return data["content"] if whole and not data.get("toolRequests") else None
        elif kind == "user.message":
            break
    return None


def _wait_for_last_words(payload: dict) -> str | None:
    until = time.monotonic() + _WRITES
    with suppress(Exception):  # whatever becomes of that record, the response is then not verified
        while time.monotonic() < until:
            with suppress(FileNotFoundError, ValueError):  # it is not there yet, or half a line of it is
                if (words := _last_words(payload)) is not None:
                    return words
            time.sleep(0.05)
    return None


def _read(given: dict, agent: Agent) -> dict:
    """An event with the names that `hooks.py` knows."""
    payload = dict(given)
    for name, others in _FIELDS.items():
        for other in others:
            if other in payload:
                payload.setdefault(name, payload.pop(other))
    event = payload["hook_event_name"] = _OURS.get(given.get("hook_event_name", ""), "")
    payload["trusted"] = agent.vouches or agent.form is _plain and given.get("trusted") is True
    payload["never_heard"] = not agent.ends
    if agent.form is _kimi and payload.get("agent_id") == _MAIN:
        del payload["agent_id"]
    if _compacted(given, agent):
        # What applies comes back as after a compaction in Claude Code, only that it has to wait for the next step.
        return payload | {"hook_event_name": _START, "source": "compact"}
    if event == _START and payload.get("source") == "new":
        payload["source"] = "startup"
    if isinstance(prompt := payload.get("prompt"), list):  # of parts, some of which can be pictures
        prompt = "\n".join(str(part["text"]) for part in prompt if isinstance(part, dict) and part.get("text"))
    if event == _MESSAGE:
        payload["prompt"] = prompt or ""
        if agent.form is _gemini:
            payload["prompt"] = _Owed(payload.get("session_id", "")).unglued(payload["prompt"])
    output = payload.get("tool_response")
    if event == _AFTER and agent.form is _gemini and isinstance(output, dict) and output.get("error"):
        payload |= {"hook_event_name": _AFTER_FAILURE, "error": output["error"]}
    if event == _END:
        if agent.silent:
            payload["last_assistant_message"] = payload.get("last_assistant_message") or ""
        elif agent.form is _copilot:
            payload.setdefault("last_assistant_message", cache(partial(_wait_for_last_words, dict(payload))))
    return payload


class _Owed:
    """What the model has still to be told, because the agent takes no word from a hook at every event.

    Each text is a file, which goes when it is told. So hooks that run side by side lose none, and tell none twice.
    """

    def __init__(self, session: str) -> None:
        self._folder: Path | None = None
        if session:
            with suppress(OSError, RuntimeError):  # there is no home folder
                self._folder = state_file(session, "owed").with_suffix("")

    @staticmethod
    def _name(text: str) -> str:
        return hashlib.sha256(text.encode("utf-8", "replace")).hexdigest()[:16]

    def _files(self, kind: str) -> list[Path]:
        """The oldest first."""
        with suppress(OSError):  # it is closed to us, or another hook has just taken one
            if self._folder:
                return sorted(self._folder.glob(f"*.{kind}"), key=lambda file: file.stat().st_mtime_ns)
        return []

    def _write(self, text: str, kind: str) -> bool:
        if not self._folder:
            return False
        file = self._folder / f"{self._name(text)}.{kind}"
        for _ in range(2):  # another hook can take the empty folder away at this moment
            with suppress(OSError):  # a full disk must not take the decision with it
                self._folder.mkdir(mode=0o700, parents=True, exist_ok=True)
                draft = file.with_suffix(f".{os.getpid()}")
                draft.touch(mode=0o600)  # it can quote what the agent did
                draft.write_text(json.dumps(text) if kind in ("owed", "sent", "said") else "")
                now = time.time_ns()
                os.utime(draft, ns=(now, now))  # by the clock of the files two can come at the same time
                draft.replace(file)
                return True
        return False

    def owe(self, text: str) -> bool:
        """Keep a text for the next event that can carry it. False if that is not possible."""
        return self._write(clip(text, _ROOM), "owed")  # one that never fits would keep back all that come after it

    def pay(self, room: int, sure: bool = True) -> list[str]:
        """What is owed, as far as there is room for it. The rest stays owed.

        If it is not `sure` that the model gets this answer, it is kept until `arrived`, or else is owed again.
        """
        texts = []
        for file in self._files("owed"):
            with suppress(OSError, ValueError):  # another hook tells it, or the disk was full
                text = json.loads(file.read_text())
                room -= len(text)
                if room < 0:
                    break
                if sure:
                    file.unlink()
                else:
                    file.replace(file.with_suffix(".sent"))
                texts.append(text)
        with suppress(OSError):  # there is more in it
            if self._folder:
                self._folder.rmdir()
        return texts

    def sends(self, text: str) -> None:
        """A text goes out with a message. Without `arrived` it is owed again, as in `pay`."""
        self._write(clip(text, _ROOM), "sent")

    def _turn_into(self, before: str, after: str = "") -> None:
        for file in self._files(before):
            with suppress(OSError):  # another hook has done it
                if after:
                    file.replace(file.with_suffix(f".{after}"))
                else:
                    file.unlink()

    def arrived(self) -> None:
        """The agent is at work, so it has the last message, and what came with it."""
        self._turn_into("sent")

    def turn(self) -> None:
        """A new turn begins. What the last message brought is owed again if that never arrived.

        And the person is told anew what is wrong. But the first message comes together with the start.
        """
        self._turn_into("sent", "owed")
        self._turn_into("told")
        self._turn_into("start", "told")

    def said(self, text: str) -> None:
        """Remember what was said at the start, for `unglued`."""
        self._write(text, "said")

    def unglued(self, prompt: str) -> str:
        """The first message without what prompteng said at the start.

        Without that alone: anybody can write such a tag, so whatever else is in it is a part of the message.
        """
        for file in self._files("said"):
            with suppress(OSError, ValueError):
                said = json.loads(file.read_text()).replace("<", "&lt;").replace(">", "&gt;")
                file.unlink()
                if prompt.startswith(_GLUED):
                    prompt = prompt.replace(said, "", 1)
                    prompt = prompt.removeprefix(f"{_GLUED}{_GLUED.replace('<', '</')}\n\n")
        return prompt

    def tell(self, text: str, event: str) -> bool:
        """Whether the person has still to be told this. Once a turn is enough."""
        told = any(file.stem == self._name(text) for kind in ("told", "start") for file in self._files(kind))
        if not told:
            self._write(text, "start" if event == _START else "told")
        return not told


def _to_pass_on(notice: str) -> str:
    """What an agent can tell the person of a notice. That a project has no verifier is no fault."""
    lines = []
    for line in for_agent(notice).splitlines():
        before, found, after = line.partition(NOT_CONFIGURED)
        if not (found and before.endswith(": ") and not after.strip()):  # that has only the project's name
            lines.append(f"{before}{after}".strip())
    return "\n".join(filter(None, lines))


def _fitted(agent: Agent, payload: dict, reply: Reply, waits: bool) -> Reply:
    """The reply as far as the agent takes it at this event. The rest comes with the next one that can carry it."""
    event, owed = payload["hook_event_name"], _Owed(payload.get("session_id", ""))
    aside = bool(payload.get("agent_id"))  # a subagent would keep to itself what is for others
    context, decision, reason = [reply.context], reply.decision, for_person(reply.reason)
    if event == _MESSAGE:
        owed.turn()
    elif event != _START and not aside:
        owed.arrived()
    if decision == "ask" and not agent.asks:
        decision, reason = "deny", f"{reason}\n{_ALONE}"
    if decision and event in (_AFTER, _AFTER_FAILURE) and not agent.keeps:
        context, decision, reason = [*context, reason], "", ""
    shown = event in agent.shows and not waits
    notices, unkept = [for_person(reply.notice)], list[str]()
    text = "" if shown and agent.everywhere else _to_pass_on(reply.notice)
    if text and owed.tell(text, event):
        if not aside and text in "\n".join([*context, reason]):  # the model reads it there
            text = ""
        if for_agent(reply.notice) != reply.notice:  # it is not told the way to go on without the checks
            text = f"{text} {_SEE}".strip()
        text = text and f"{_PASS_ON}{text}"
        if not aside:
            context.append(text)
        elif text and not owed.owe(text):
            unkept.append(text)
    waits = waits or event in agent.deaf or event == _END or event == _MESSAGE and bool(decision)
    if event == _AFTER and agent.only:
        output = payload.get("tool_response")
        whole = isinstance(output, str) and len(output.encode("utf-16-le", "surrogatepass")) < 2 * _CUT
        waits = waits or payload.get("tool_name") not in agent.only or not whole
    context = [text for text in context if text]
    if waits and aside:  # the agent that is told it later knows nothing of that step
        context = [_ELSEWHERE.format(payload.get("tool_name") or "a tool", text) for text in context]
    if waits:
        unkept += [text for text in context if not owed.owe(text)]
        context = []
    new = "\n\n".join(context)
    if not waits and not aside:
        room = agent.room if event == _MESSAGE else _ROOM
        while len(new) > room and len(context) > 1 and owed.owe(context.pop()):
            new = "\n\n".join(context)
        before = owed.pay(room - len(new), sure=event != _MESSAGE)
        new = "\n\n".join(filter(None, [*(text for text in before if text.removeprefix(_PASS_ON) not in new), new]))
        if event == _MESSAGE and text in context:
            owed.sends(text)  # as it may be a note that is told once in a session
        if event == _START and agent.form is _gemini and new:
            owed.said(new)
    notices += [_UNKEPT.format(clip(text, _SOME)) for text in unkept]
    notice = "\n".join(filter(None, notices))
    if notice and not shown:
        print(notice, file=sys.stderr)
    return Reply(context=new, notice=notice if shown else "", decision=decision, reason=reason)


def answer(text: str, settings: Path | None = None, name: str = "") -> dict:
    """The JSON that an agent expects back for one hook event; empty when there is nothing to say."""
    agent = AGENTS[name] if name else _whose({})  # by its variables, until the event can be read
    try:
        given = json.loads(text)
        agent = AGENTS[name] if name else _whose(given)
        payload = _read(given, agent)
    except Exception as error:
        reply = failed(error)
        print(reply.notice, file=sys.stderr)
        # The answer can't name its event here. With a word for the model in it, Codex refuses all of it, and Qwen Code
        # goes on where the turn should end (both tried). So agents with hooks like these get the notice alone.
        if agent.form is not _claude_code and not (agent.shows and agent.everywhere):
            reply = Reply(notice=reply.notice if agent.shows else "", context=f"{_PASS_ON}{reply.notice}")
        return agent.form("", reply, {})
    event = payload["hook_event_name"]
    if not event:
        return {}
    if agent.session and (session := payload.get("session_id")):
        os.environ[agent.session] = session  # as the commands that the agent runs have it, and some hooks don't
    reply = _fitted(agent, payload, respond(payload, settings), waits=_compacted(given, agent))
    return agent.form(event, reply, payload)
