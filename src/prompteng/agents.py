"""What each agent calls the events of a session, and the form it wants its answers in.

`hooks.py` knows one set of names. Here an agent's event is put into them, and the reply into what that
agent takes. A program that somebody writes for another agent uses `plain`, which docs/adapters.md describes.
"""

from __future__ import annotations

import json
import os
import re
import sys
import time
from collections.abc import Callable
from contextlib import suppress
from dataclasses import dataclass, replace
from datetime import datetime
from pathlib import Path
from typing import Any

from .hooks import Reply, failed, respond
from .session import add_lines, read_lines, state_file
from .verifier import NOT_CONFIGURED

_START, _MESSAGE, _BEFORE, _AFTER, _END = "SessionStart", "UserPromptSubmit", "PreToolUse", "PostToolUse", "Stop"
_AFTER_FAILURE = "PostToolUseFailure"
_ALL = (_START, _MESSAGE, _BEFORE, _AFTER, _AFTER_FAILURE, _END)
_OURS = {
    **{event: event for event in _ALL},
    **{"BeforeAgent": _MESSAGE, "BeforeTool": _BEFORE, "AfterTool": _AFTER, "AfterAgent": _END},
}
_FIELDS = {  # what `hooks.py` reads, and what else that is called
    "tool_response": ("tool_result", "tool_output"),
    "last_assistant_message": ("response_text", "prompt_response"),
    "stop_hook_active": ("continuation_active",),
}
_GLUED = re.compile(r"\A(?:<hook_context>.*?</hook_context>\s*)+", re.DOTALL)
_CUT = 2000  # characters of a tool's output that Kimi Code shows to a hook
_WRITES = 2.0  # seconds that Copilot has for writing down what the agent said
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
    own = next((name for name, ours in reversed(_OURS.items()) if ours == event), event)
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
    keeps: bool = False  # whether the model gets both a tool's output and what a hook objects to in it
    deaf: tuple[str, ...] = ()  # the events at which a hook can't tell the model something
    only: tuple[str, ...] = ()  # the tools after which it can, if not after all of them
    session: str = ""  # the variable that tells the commands it runs which session they are in
    compacts: str = ""  # its event for a compaction, if no start of a session follows that says so


AGENTS = {
    "claude-code": Agent(_claude_code, keeps=True),
    "codex": Agent(_claude_code, asks=False, session="CODEX_SESSION_ID"),
    "copilot": Agent(_copilot, shows=(), session="COPILOT_AGENT_SESSION_ID", compacts="PreCompact"),
    "gemini-cli": Agent(_gemini, asks=False, deaf=(_BEFORE,), compacts="PreCompress"),
    "kimi-code": Agent(
        _kimi,
        asks=False,
        shows=(),
        deaf=(_BEFORE, _AFTER_FAILURE),
        only=("Bash", "Edit", "Glob", "Grep", "Read", "Write"),  # others can give a picture, which it would lose
        session="KIMI_CODE_SESSION_ID",
        compacts="PostCompact",
    ),
    "opencode": Agent(_plain, asks=False, deaf=(_BEFORE,), compacts="PostCompact"),
    "qwen-code": Agent(_claude_code, shows=(_END,), session="QWEN_CODE_SESSION_ID"),
    "agent-plugins": Agent(_standard, asks=False, shows=(), deaf=(_BEFORE,)),
    "plain": Agent(_plain, keeps=True),
}


def _whose(payload: dict) -> Agent:
    """The agent that runs this hook. Several take the plugin of Claude Code, and set variables of their own."""
    root, session = os.environ.get("PLUGIN_ROOT"), payload.get("session_id")
    name = "claude-code"
    if session and session == os.environ.get("CLAUDE_CODE_SESSION_ID"):
        pass
    elif os.environ.get("COPILOT_PLUGIN_ROOT"):
        name = "copilot"
    elif session and session == os.environ.get("QWEN_CODE_SESSION_ID"):
        name = "qwen-code"
    elif root and root == os.environ.get("CLAUDE_PLUGIN_ROOT") or "turn_id" in payload:
        name = "codex"
    return AGENTS[name]


def _compacted(given: dict, agent: Agent) -> bool:
    if not agent.compacts or given.get("hook_event_name") != agent.compacts:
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
    if _compacted(given, agent):
        # What applies comes back as after a compaction in Claude Code, only that it has to wait for the next step.
        return payload | {"hook_event_name": _START, "source": "compact"}
    if event == _START and payload.get("source") == "new":
        payload["source"] = "startup"
    if isinstance(prompt := payload.get("prompt"), list):  # of parts, some of which can be pictures
        prompt = "\n".join(str(part["text"]) for part in prompt if isinstance(part, dict) and part.get("text"))
    if isinstance(prompt, str) and agent.form is _gemini:  # which puts what a hook said in front of it
        prompt = _GLUED.sub("", prompt)
    if event == _MESSAGE:
        payload["prompt"] = prompt or ""
    if payload.get("agent_id") == "main":
        del payload["agent_id"]
    output = payload.get("tool_response")
    if event == _AFTER and agent.form is _gemini and isinstance(output, dict) and output.get("error"):
        payload |= {"hook_event_name": _AFTER_FAILURE, "error": output["error"]}
    if event == _END:
        if agent.form is _copilot and payload.get("last_assistant_message") is None:
            with suppress(Exception):  # whatever becomes of that record, the response is then not verified
                payload["last_assistant_message"] = _wait_for_last_words(payload)
        elif "last_assistant_message" in payload or agent.form is _claude_code:
            payload["last_assistant_message"] = payload.get("last_assistant_message") or ""  # it said nothing
    return payload


class _Owed:
    """What the model has not been told yet, because the agent takes no word from a hook at every event."""

    def __init__(self, session: str) -> None:
        self.texts: list[str] = []
        self.told: set[str] = set()
        self._file, self._read = None, 0
        if session:
            with suppress(OSError, RuntimeError):  # there is no home folder, or it is closed to us
                self._file = state_file(session, "owed")
                entries = read_lines(self._file) if self._file.is_file() else []
                self._read = len(entries)
                paid = max((entry["paid"] for entry in entries if "paid" in entry), default=0)
                self.texts = [entry["owed"] for entry in entries[paid:] if "owed" in entry]
                self.told = {entry["told"] for entry in entries if "told" in entry}

    def _keep(self, name: str, value: object) -> None:
        with suppress(OSError):  # a full disk must not take the decision with it
            if self._file:
                add_lines(self._file, {name: value})

    def owe(self, text: str) -> None:
        if text and text not in self.texts:
            self._keep("owed", text)

    def pay(self) -> None:
        if self.texts:
            self._keep("paid", self._read)

    def tell(self, text: str) -> None:
        self._keep("told", text)


def _to_pass_on(notice: str) -> str:
    """What the model has to tell the person of a notice. That a project has no verifier is no fault."""
    lines = (line.replace(NOT_CONFIGURED, "").strip() for line in notice.splitlines())
    return "\n".join(line for line in lines if line and not line.endswith(":"))  # of a project with nothing else


def _fitted(agent: Agent, payload: dict, reply: Reply, waits: bool) -> Reply:
    """The reply as far as the agent takes it at this event. The rest comes with the next one that can carry it."""
    event, owed = payload["hook_event_name"], _Owed(payload.get("session_id", ""))
    context, decision, reason = [reply.context], reply.decision, reply.reason
    if decision == "ask" and not agent.asks:
        decision, reason = "deny", f"{reason}\n{_ALONE}"
    if decision and event in (_AFTER, _AFTER_FAILURE) and not agent.keeps:
        context, decision, reason = [*context, reason], "", ""
    shown = event in agent.shows and not waits
    if reply.notice and not shown:
        print(reply.notice, file=sys.stderr)
        text = _to_pass_on(reply.notice)
        if text and text not in reply.context and text not in owed.told:
            context.append(f"Tell the person: {text}")
            owed.tell(text)
    new = "\n\n".join(filter(None, context))
    waits = waits or event in agent.deaf or event == _END or event == _MESSAGE and bool(decision)
    if event == _AFTER and agent.only:
        tool, output = str(payload.get("tool_name")), str(payload.get("tool_response"))
        waits = waits or tool not in agent.only or len(output) >= _CUT
    if waits:
        owed.owe(new)
        new = ""
    elif not payload.get("agent_id"):  # a subagent would keep it to itself
        new = "\n\n".join(filter(None, [*owed.texts, new]))
        owed.pay()
    return Reply(context=new, notice=reply.notice if shown else "", decision=decision, reason=reason)


def answer(text: str, settings: Path | None = None, name: str = "") -> dict:
    """The JSON that an agent expects back for one hook event; empty when there is nothing to say."""
    agent = AGENTS[name or "claude-code"]
    try:
        given = json.loads(text)
        agent = AGENTS[name] if name else _whose(given)
        payload = _read(given, agent)
    except Exception as error:
        reply = failed(error)
        print(reply.notice, file=sys.stderr)
        return agent.form("", reply, {}) if agent.shows else {}
    event = payload["hook_event_name"]
    if not event:
        return {}
    if agent.session and (session := payload.get("session_id")):
        os.environ[agent.session] = session  # as the commands that the agent runs have it, and some hooks don't
    reply = _fitted(agent, payload, respond(payload, settings), waits=_compacted(given, agent))
    return agent.form(event, reply, payload)
