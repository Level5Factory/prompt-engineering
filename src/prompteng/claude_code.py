"""The Claude Code adapter: one command, `prompteng hook`, for every hook event.

A hook cannot rewrite what a person typed. Claude Code places the prompts beside
the message as context, which is as near to prepending as it allows.
"""

from __future__ import annotations

import json
import os
from dataclasses import replace
from pathlib import Path

from .choose import render
from .config import Config, ConfigError, find, read
from .library import load
from .session import STOOD_DOWN, Session
from .verifier import NOT_CONFIGURED, Decision

# Claude Code replaces a longer string by a preview, so prompts and findings stay under 10,000.
_PROMPTS = 8500
_FINDINGS = 1200


def catalogue(session: Session, most: int = _PROMPTS) -> str:
    """Every prompt's id and title, so that the agent can fetch one that the words missed."""
    head = (
        "Prompts for this project. Those that match a message are added to it. "
        f"When another one applies, read it first: {session.how}."
    )
    lines, size = [head], len(head)
    prompts = load(session.config.library)
    for index, prompt in enumerate(prompts):
        line = f"- {prompt.id}: {prompt.title.rsplit(' > ', 1)[-1]}"
        size += len(line) + 1
        if size > most - 60:
            lines.append(f"{len(prompts) - index} more are in `prompteng list`.")
            break
        lines.append(line)
    return "\n".join(lines)


def _clip(text: str) -> str:
    return text if len(text) <= _FINDINGS else text[: _FINDINGS - 1] + "…"


def _context(event: str, text: str) -> dict:
    return {"hookSpecificOutput": {"hookEventName": event, "additionalContext": text}}


def _answer(event: str, decision: Decision, payload: dict) -> dict:
    """A decision in the form each event takes. `allow` says nothing, so the usual permissions apply."""
    if decision.action == "allow":
        # What stays true for the whole session is said at its start, or once a turn, not at every step.
        silent = decision.note == NOT_CONFIGURED or decision.note == STOOD_DOWN and event != "Stop"
        return {"systemMessage": decision.note} if decision.note and not silent else {}
    text = _clip(
        f"The verifier answered {decision.action}.\n{decision.explain()}" if decision.verified else decision.note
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


def answer(text: str, settings: Path | None = None) -> dict:
    """The JSON that Claude Code expects back for one hook event; empty when there is nothing to say.

    A fault here never stops the agent, unless the settings say that an unverified step is
    denied, and it is never hidden: the person sees it.
    """
    payload, config = {}, None
    try:
        payload = json.loads(text)
        folder = Path(os.environ.get("CLAUDE_PROJECT_DIR") or payload.get("cwd") or ".")
        config = replace(read(settings), given=str(settings.resolve())) if settings else find(folder)
        if not config.chosen and not (config.library.is_dir() and load(config.library)):
            return {}  # a project that does not use prompteng
        return _respond(payload, config)
    except Exception as error:  # any fault at all, so that it reaches the person
        note = f"prompteng failed, so this step has no prompts and is not verified: {error}"
        deny = config.unavailable == "deny" if config else isinstance(error, ConfigError) and error.deny
        if deny:
            return _answer(payload.get("hook_event_name", ""), Decision("deny", verified=False, note=note), payload)
        return {"systemMessage": note}


def _respond(payload: dict, config: Config) -> dict:
    event = payload.get("hook_event_name", "")
    session = Session(config, payload.get("session_id", ""))
    tool, arguments = payload.get("tool_name", ""), payload.get("tool_input")
    if event == "SessionStart":
        if payload.get("source") in ("startup", "clear"):
            session.forget()  # after a resume or a compaction the agent still has its prompts
        session.restart()
        reply = _context(event, catalogue(session))
        return reply if config.verifier else reply | {"systemMessage": NOT_CONFIGURED}
    if event == "UserPromptSubmit":
        message = payload.get("prompt", "")
        chosen, decision = session.before_response(message, budget=min(config.budget, _PROMPTS))
        reply = _answer(event, decision, payload)
        block = render(chosen)
        if block and reply.get("decision") != "block":
            found = reply.get("hookSpecificOutput", {}).get("additionalContext")
            reply |= _context(event, f"{block}\n\n{found}" if found else block)
        if chosen.warning:
            reply["systemMessage"] = f"{chosen.warning} {reply.get('systemMessage', '')}".strip()
        return reply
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
    return _answer(event, decision, payload)
