"""The same tool for any agent that speaks the Model Context Protocol: `prompteng mcp`.

Needs the official SDK, which `pip install 'prompteng[mcp]'` brings.
"""

from __future__ import annotations

import functools
from collections.abc import Callable
from typing import Any, Literal, TypeVar

from mcp.server.mcpserver import MCPServer
from mcp.server.mcpserver.exceptions import ToolError

from .choose import render
from .config import Config, ConfigError
from .context import ContextError, from_pairs
from .library import LibraryError, load, missing
from .session import Session

_Tool = TypeVar("_Tool", bound=Callable[..., Any])


def _telling(tool: _Tool) -> _Tool:
    """Tell the agent what it got wrong. The SDK hides the text of any other error."""

    @functools.wraps(tool)
    def run(*args: Any, **kwargs: Any) -> Any:
        try:
            return tool(*args, **kwargs)
        except (ConfigError, ContextError, LibraryError, OSError, UnicodeError) as error:
            raise ToolError(str(error)) from error

    return run  # type: ignore[return-value]


def _short(answer: dict[str, Any]) -> dict[str, Any]:
    """An answer without what is empty. The agent pays for each word, and learns nothing from those."""
    return {name: value for name, value in answer.items() if value not in ("", [])}


def build(config: Config) -> MCPServer:
    server = MCPServer("prompteng")
    sessions: dict[str, Session] = {}

    def of(agent: str) -> Session:
        """Several agents can share this process, such as an agent and its subagents."""
        if agent not in sessions:
            who = f", agent={agent!r}" if agent else ""
            how = f"call prepend_prompts again with its id in ids{who} and kept=true"
            sessions[agent] = Session(config, agent, how, keep=False)
        return sessions[agent]

    @server.tool()
    @_telling
    def list_prompts() -> list[dict[str, Any]]:
        """List every prompt's id and title. Pass the ids that apply to prepend_prompts."""
        return [{"id": prompt.id, "title": prompt.title, **prompt.purpose} for prompt in load(*config.libraries)]

    @server.tool()
    @_telling
    def prepend_prompts(
        message: str,
        ids: list[str] | None = None,
        context: dict[str, str] | None = None,
        start: bool = False,
        agent: str = "",
        kept: bool = False,
    ) -> dict[str, Any]:
        """Return the prompts that apply to a message, checked by the verifier.

        Call this before answering a message, and follow the returned text as if it stood in front
        of the message. It is empty when nothing applies. Without ids the
        prompts are found by the words of the message; pass ids to choose them yourself. Pass what
        changes in the context you work in, such as {"stage": "2.3.1"}; the rest of it stays. Set
        kept while the texts that this tool returned before are still in front of you, and they are not
        repeated. Set start on the first message of a conversation, together with the whole context, so
        that nothing of an earlier one stays in force. A subagent, or a second conversation at the same
        time, passes a name of its own as agent, here and to verify.
        When decision is "deny", do not answer the message; when it is "ask", confirm first.
        """
        session, changes = of(agent), from_pairs(context or {}, config.contexts)
        if start:
            session.forget()
        elif not kept:
            session.compacted()
        chosen, decision = session.before_response(message, use=ids, context=changes)
        warning = " ".join(filter(None, [chosen.warning, missing(*config.libraries)]))
        return {"text": render(chosen)} | _short({"warning": warning, **decision.as_dict()})

    @server.tool()
    @_telling
    def verify(
        event: Literal["before-action", "after-action", "after-response"],
        text: str = "",
        tool: str = "",
        input: Any = None,
        output: Any = None,
        failed: bool = False,
        agent: str = "",
    ) -> dict[str, Any]:
        """Check an action before and after it runs, or a response before it is sent.

        Give tool and input for an action, with output and failed after it, or text for a
        response. On "deny" do not go ahead; on "ask" confirm with the person first.
        """
        session = of(agent)
        if event == "before-action":
            return _short(session.before_action(tool, input).as_dict())
        if event == "after-action":
            return _short(session.after_action(tool, input, output, failed).as_dict())
        return _short(session.after_response(text).as_dict())

    return server
