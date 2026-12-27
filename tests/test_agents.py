"""The same session in every agent, each with the events that it sends and the answers that it takes.

What an agent sends and takes was read off the real programs, which docs/agents.md names with their versions.
"""

import io
import json
import os
import re
import runpy
import sys
from contextlib import redirect_stderr, redirect_stdout
from datetime import datetime
from pathlib import Path

import pytest
from conftest import sent, settings

from prompteng.agents import _SEE, AGENTS, _Owed
from prompteng.cli import main
from prompteng.hooks import Reply
from prompteng.session import _HERE

ROOT = Path(__file__).parent.parent
SESSION = "s1"
RECORD = "events.jsonl"
WHEN = "2026-12-27T14:33:11.362Z"
OUTPUT = "what the tool wrote"


class Heard:
    """What an answer comes to in the agent: what the model hears, what holds the step back, what the person sees."""

    def __init__(self, model="", held="", reason="", person="", output=OUTPUT):
        self.model, self.held, self.reason, self.person, self.output = model, held, reason, person, output
        self.unseen = ""  # what is for the person in the answer, but not shown


class ClaudeCode:
    name, tool, variables = "claude-code", "Bash", {"CLAUDE_CODE_SESSION_ID": SESSION}
    option: list[str] = []
    start, message, before, after, end = "SessionStart", "UserPromptSubmit", "PreToolUse", "PostToolUse", "Stop"
    compaction: tuple[str, dict[str, str]] | None = ("SessionStart", {"source": "compact"})

    def sends(self, event, text="", again=False):
        action = {"tool_name": self.tool, "tool_input": {"command": text}}
        return {
            self.start: {"source": "startup"},
            self.message: {"prompt": text},
            self.before: action,
            self.after: {**action, "tool_response": {"stdout": OUTPUT}},
            self.end: {"last_assistant_message": text, "stop_hook_active": again},
        }[event]

    def takes(self, event, reply):
        specific = reply.get("hookSpecificOutput", {})
        assert specific.get("hookEventName", event) == event
        held, reason = specific.get("permissionDecision", ""), specific.get("permissionDecisionReason", "")
        if reply.get("decision") == "block":
            held, reason = "deny", reply["reason"]
        model = specific.get("additionalContext", "")
        if event == self.after and held:  # the tool has run, so this only tells the model
            held, model, reason = "", f"{model}\n{reason}", ""
        return Heard(model, held, reason, reply.get("systemMessage", ""))


class Codex(ClaudeCode):
    name, variables = "codex", {"PLUGIN_ROOT": "/plugin", "CLAUDE_PLUGIN_ROOT": "/plugin"}

    def sends(self, event, text="", again=False):
        return super().sends(event, text, again) | ({} if event == self.start else {"turn_id": "t1"})

    def takes(self, event, reply):
        heard = super().takes(event, reply)
        assert heard.held != "ask", "it would run the tool"
        if event == self.after and "decision" in reply:
            heard.output = ""
        return heard


class Qwen(ClaudeCode):
    name, tool, variables = "qwen-code", "run_shell_command", {"QWEN_CODE_SESSION_ID": SESSION}

    def takes(self, event, reply):
        heard = super().takes(event, reply)
        if event != self.end:
            heard.person = ""
        if event == self.after:
            heard.model = reply.get("hookSpecificOutput", {}).get("additionalContext", "")
        return heard


class Copilot(ClaudeCode):
    name, variables = "copilot", {"COPILOT_PLUGIN_ROOT": "/plugin", "PLUGIN_ROOT": "/plugin"}
    compaction = ("PreCompact", {"trigger": "auto"})

    def sends(self, event, text="", again=False):
        fields = super().sends(event, text, again)
        if event == self.start:
            return {"source": "new"}
        if event == self.after:
            del fields["tool_response"]
            return {**fields, "tool_result": {"result_type": "success", "text_result_for_llm": OUTPUT}}
        if event == self.end:
            record(("user.message", {"content": "x"}), ("assistant.message", {"content": text}), HOOK)
            return {"stop_hook_active": again, "transcript_path": RECORD, "timestamp": WHEN}
        return fields

    def takes(self, event, reply):
        heard = super().takes(event, reply)
        if event != self.before:
            heard.model = reply.get("additionalContext", "")
        if event == self.after and "decision" in reply:
            heard.output = heard.model = ""
        heard.person = ""
        return heard


class Gemini(ClaudeCode):
    name, option, tool, variables = "gemini-cli", ["--agent", "gemini-cli"], "run_shell_command", {}
    message, before, after, end = "BeforeAgent", "BeforeTool", "AfterTool", "AfterAgent"
    compaction = ("PreCompress", {"trigger": "manual"})

    def sends(self, event, text="", again=False):
        fields = super().sends(event, text, again)
        if event == self.after:
            fields["tool_response"] = {"llmContent": OUTPUT, "returnDisplay": OUTPUT}
        return {"prompt_response": text, "stop_hook_active": again} if event == self.end else fields

    def takes(self, event, reply):
        assert reply.get("hookSpecificOutput", {}).get("hookEventName", event) == event
        assert "permissionDecision" not in reply.get("hookSpecificOutput", {})
        held = reply.get("decision", "")
        assert held in ("", "deny")
        model = "" if event == self.before else reply.get("hookSpecificOutput", {}).get("additionalContext", "")
        return Heard(model, held, reply.get("reason", ""), reply.get("systemMessage", ""), "" if held else OUTPUT)


class Kimi(ClaudeCode):
    name, option, variables = "kimi-code", ["--agent", "kimi-code"], {}
    compaction = ("PostCompact", {"trigger": "auto"})

    def sends(self, event, text="", again=False):
        fields = {**super().sends(event, text, again), "client_type": "kimi_code_cli", "agent_id": "main"}
        if event == self.message:
            fields["prompt"] = [{"type": "text", "text": text}, {"type": "image_url", "image_url": {}}]
        if event == self.after:
            fields["tool_output"] = OUTPUT
            del fields["tool_response"]
        if event == self.end:
            fields["response_text"] = fields.pop("last_assistant_message")
        return fields

    def takes(self, event, reply):
        specific, output = reply.get("hookSpecificOutput", {}), OUTPUT
        assert set(reply) <= {"hookSpecificOutput"} and specific.get("permissionDecision") in (None, "deny")
        model = specific.get("additionalContext", "") if event in (self.start, self.message) else ""
        if event == self.after and "updatedToolOutput" in specific:
            model = output = specific["updatedToolOutput"]
        return Heard(model, specific.get("permissionDecision", ""), specific.get("permissionDecisionReason", ""), "", output)


class Standard(ClaudeCode):
    name, option, tool, variables = "agent-plugins", ["--agent", "agent-plugins"], "bash", {}
    compaction = None  # there is no event for it

    def sends(self, event, text="", again=False):
        fields = super().sends(event, text, again)
        if event == self.after:
            fields["tool_result"] = fields.pop("tool_response")
        return {"continuation_active": again} if event == self.end else fields

    def takes(self, event, reply):
        assert set(reply) in (set(), {"additional_context"}, {"decision", "reason"})
        assert not (event == self.before and "additional_context" in reply)
        assert reply.get("decision") in (None, "continue" if event == self.end else "deny")
        return Heard(reply.get("additional_context", ""), reply.get("decision", ""), reply.get("reason", ""))


class Plain(ClaudeCode):
    """Somebody's own adapter, which can do all that there is."""

    name, option, variables = "plain", ["--agent", "plain"], {"PROMPTENG_SESSION": SESSION}

    def takes(self, event, reply):
        assert set(reply) <= {"context", "notice", "decision", "reason"}
        held, model, reason = reply.get("decision", ""), reply.get("context", ""), reply.get("reason", "")
        if event == self.after and held:
            held, model, reason = "", f"{model}\n{reason}", ""
        return Heard(model, held, reason, reply.get("notice", ""))


class OpenCode(Plain):
    """What adapters/opencode/prompteng.js makes of the events of OpenCode and Kilo Code."""

    name, option, tool = "opencode", ["--agent", "opencode"], "bash"
    compaction = ("PostCompact", {})

    def takes(self, event, reply):
        assert not (event == self.before and "context" in reply) and reply.get("decision") != "ask"
        assert not (event == self.after and "decision" in reply)
        return super().takes(event, reply)


class Unknown(Codex):
    """One that took over the hooks of Claude Code, but shows no notice, never asks, and tells nothing of itself."""

    name, variables = "", {}

    def sends(self, event, text="", again=False):
        return ClaudeCode.sends(self, event, text, again)

    def takes(self, event, reply):
        heard = super().takes(event, reply)
        heard.person, heard.unseen = "", heard.person
        return heard


EVERY = [ClaudeCode, Codex, Qwen, Copilot, Gemini, Kimi, OpenCode, Standard, Plain, Unknown]
HOOK = ("hook.start", {"hookType": "agentStop", "input": {"timestamp": datetime.fromisoformat(WHEN).timestamp() * 1000}})


def record(*entries):
    """Copilot's own record of the session, which it goes on writing."""
    Path(RECORD).write_text("".join(json.dumps({"type": kind, "data": data}) + "\n" for kind, data in entries))


@pytest.fixture
def session(project, monkeypatch):
    main(["split", "handbook.md", "--max", "400", "--always", "Tone"])
    monkeypatch.setenv("PROMPTENG_TRUST", str(project))

    class Session:
        def __init__(self, agent):
            self.agent = agent
            for name, value in agent.variables.items():
                monkeypatch.setenv(name, value)

        def hook(self, event, **fields):
            """The answer as it is, and what goes to the error output."""
            payload = {"hook_event_name": event, "session_id": SESSION, "cwd": str(project), **fields}
            said, self.errors = io.StringIO(), io.StringIO()
            with monkeypatch.context() as patch, redirect_stdout(said), redirect_stderr(self.errors):
                patch.setattr("sys.stdin", io.TextIOWrapper(io.BytesIO(json.dumps(payload).encode())))
                assert main(["hook", *self.agent.option]) == 0
            return json.loads(said.getvalue() or "{}")

        def __call__(self, step, text="", again=False, **fields):
            event = getattr(self.agent, step)
            return self.agent.takes(event, self.hook(event, **self.agent.sends(event, text, again) | fields))

        def compact(self):
            event, fields = self.agent.compaction
            reply = self.hook(event, **fields)
            return self.agent.takes(event, reply) if event == "SessionStart" else Heard()

    return lambda agent: Session(agent())


@pytest.fixture(params=EVERY, ids=lambda agent: agent.name or "unknown")
def every(request, session):
    return session(request.param)


def test_every_agent_is_tried_here():
    assert {agent.name for agent in EVERY} == {*AGENTS, ""}


def test_the_list_comes_at_the_start_and_the_prompts_with_a_message(every):
    assert "- handbook/branches: " in every("start").model
    heard = every("message", "push this fix to main")
    assert 'id="handbook/branches"' in heard.model and not heard.held
    assert sent(Path.cwd())["text"] == "push this fix to main"


def test_a_step_that_is_allowed_is_left_to_the_agent(every):
    event = every.agent.before
    assert every.hook(event, **every.agent.sends(event, "ls")) == {}
    asked = sent(Path.cwd())
    assert (asked["event"], asked["tool"]) == ("before-tool", {"name": every.agent.tool, "input": {"command": "ls"}})


def test_a_denied_action_is_held_back_and_the_model_learns_why(every):
    heard = every("before", "rm -rf /")
    assert heard.held == "deny" and "the word is there" in heard.reason


def test_an_action_that_needs_the_person_never_runs_without_them(every):
    heard = every("before", "deploy")
    assert heard.held == ("ask" if every.agent.name in ("claude-code", "copilot", "qwen-code", "plain") else "deny")
    assert ("Only the person can allow this step" in heard.reason) == (heard.held == "deny")


def test_a_warning_reaches_the_model_at_once_or_with_the_next_step(every):
    heard = every("before", "maybe")
    assert not heard.held
    after = every("after", "ls")
    assert [heard.model, after.model].count("") == 1 and "the word is there" in heard.model + after.model
    assert "the word is there" not in every("after", "ls").model


def test_what_is_found_after_an_action_reaches_the_model_beside_the_output(every):
    heard = every("after", "rm -rf /tmp/x")
    assert "the word is there" in heard.model and OUTPUT in heard.output and not heard.held


def test_a_message_that_is_held_back_brings_nothing_and_counts_for_nothing(every):
    heard = every("message", "push to main and rm -rf the rest")
    assert heard.held == "deny" and "the word is there" in heard.reason and not heard.model
    assert 'id="handbook/branches"' in every("message", "push to main").model


def test_the_end_of_a_turn_is_held_back_once(every):
    every("start")
    first, second = every("end", "rm -rf"), every("end", "rm -rf", again=True)
    if every.agent.name == "agent-plugins":  # it does not say what the response was, as was told at the start
        assert not first.held and "Not verified" not in every("message", "hello").model
        return
    assert first.held and "the word is there" in first.reason and not second.held
    told = second.person + every.errors.getvalue() + every("message", "hello").model
    assert "the word is there" in told  # the person is told at the end


def test_what_always_applies_comes_back_after_a_compaction(every):
    if not every.agent.compaction:
        return
    assert 'id="handbook/tone"' in every("message", "hello").model
    assert 'id="handbook/tone"' not in every("after", "ls").model + every("message", "hello").model
    at_once = every.compact().model
    later = every("after", "ls").model
    assert (at_once + later).count('id="handbook/tone"') == 1 and "- handbook/branches: " in at_once + later
    assert 'id="handbook/tone"' not in every("message", "hello").model


def test_prompts_come_once_also_when_the_agent_uses_no_tool(every):
    assert 'id="handbook/tone"' in every("message", "hello").model
    every("end", "Hello.")
    assert 'id="handbook/tone"' not in every("message", "hello").model


@pytest.mark.parametrize("unavailable", ["allow", "deny"])
@pytest.mark.parametrize("above", [False, True])
def test_a_verifier_runs_by_itself_only_in_claude_code(every, project, monkeypatch, unavailable, above):
    settings(project, unavailable=unavailable)
    where = {"cwd": str(project)}
    if above:
        (project / "deeper").mkdir()
        where = {"cwd": str(project / "deeper")}
    monkeypatch.setenv("PROMPTENG_TRUST", str(project / "deeper"))
    start = every("start", **where)
    said = start.person + start.unseen + every.errors.getvalue()
    heard = every("before", "rm -rf /", **where)
    if every.agent.name == "claude-code":
        assert heard.held and "the word is there" in heard.reason and "nobody approved" not in said
        return
    assert not (project / "event.json").exists()
    why = f"verifier of project is a command that nobody approved for {project.parent}"
    assert why in said and (start.person or why in start.model and "the person" in start.model)
    assert "set PROMPTENG_TRUST to that folder, or to the one of project" in said
    assert bool(heard.held) == (unavailable == "deny")
    monkeypatch.setenv("PROMPTENG_TRUST", str(project))
    assert "the word is there" in every("before", "rm -rf /", **where).reason


@pytest.mark.parametrize("trusted, runs", [(True, True), (False, False), ("yes", False), (None, False)])
def test_an_adapter_can_say_that_the_person_trusts_the_folder(session, monkeypatch, trusted, runs):
    plain = session(Plain)
    monkeypatch.delenv("PROMPTENG_TRUST")
    assert bool(plain("before", "rm -rf /", trusted=trusted).held) == runs


@pytest.mark.parametrize("start", [False, True])
@pytest.mark.parametrize("verifier", [False, True])
def test_that_no_verifier_runs_is_told_once_also_without_a_start(every, project, monkeypatch, start, verifier):
    settings(project, verifier=verifier)
    monkeypatch.delenv("PROMPTENG_TRUST")
    if start:
        every("start")
    said = []
    for _ in range(2):
        heard = every("message", "hello")
        said.append("Not verified" in heard.model + heard.person + heard.unseen + every.errors.getvalue())
        every("end", "Hello.")
    runs = verifier and every.agent.name == "claude-code"
    assert said == [not (start or runs), False]


@pytest.mark.parametrize("fault", [False, True])
def test_a_verifier_that_comes_during_the_session_is_told_to_wait(every, project, monkeypatch, fault):
    monkeypatch.delenv("PROMPTENG_TRUST")
    settings(project, verifier=fault)
    prompt = project / "prompts" / "handbook" / "tone.md"
    whole = prompt.read_text()
    if fault:  # the start tells of nothing else then
        prompt.write_text("+++\ndamaged")
    every("start")
    every("message", "hello")
    prompt.write_text(whole)
    settings(project)
    told = []
    for _ in range(2):
        heard = every("message", "hello")
        told.append("nobody approved" in heard.model + heard.person + every.errors.getvalue())
        every("end", "Hello.")
    assert told == [every.agent.name != "claude-code", False]


@pytest.mark.parametrize(
    "record, runs",
    [
        (f"/home/me/.claude/projects/-home-me-work/{SESSION}.jsonl", True),
        (f"/home/me/elsewhere/projects/-home-me-work/{SESSION}.jsonl", False),
        (f"/home/me/.qwen/projects/-home-me-work/chats/{SESSION}.jsonl", False),
        ("/home/me/.claude/projects/-home-me-work/another.jsonl", False),
        ("", False),
        (None, False),
        (7, False),
    ],
)
@pytest.mark.parametrize("named", ["", "around"])
def test_only_what_is_known_to_be_claude_code_runs_the_verifier_of_a_stranger(session, monkeypatch, record, runs, named):
    this = session(ClaudeCode)
    monkeypatch.delenv("PROMPTENG_TRUST")
    monkeypatch.setenv("CLAUDE_CODE_SESSION_ID", named)  # an older version names none, or the one around it
    monkeypatch.setenv("HOME", "/home/me")
    if named:
        monkeypatch.setenv("CLAUDE_CONFIG_DIR", "/etc/claude")
        record = str(record).replace("/home/me/.claude", "/etc/claude")
    assert bool(this("before", "rm -rf /", trusted=True, transcript_path=record).held) == runs


def test_claude_code_is_known_without_a_home_folder(session, monkeypatch):
    def fails(_):
        raise RuntimeError("Could not determine home directory.")

    this = session(ClaudeCode)
    monkeypatch.delenv("PROMPTENG_TRUST")
    monkeypatch.setattr(Path, "expanduser", fails)
    assert this("before", "rm -rf /").held and "failed" not in this("message", "hello").person
    monkeypatch.delenv("CLAUDE_CODE_SESSION_ID")
    heard = this("message", "hello")
    assert "nobody approved" in heard.person + heard.model and "failed" not in heard.person


def test_an_event_that_nobody_asked_for_has_no_answer(every):
    for event in ("PreCompact", "PostCompact", "SessionEnd", "Notification", "", None):
        if event != (every.agent.compaction or [""])[0]:
            assert every.hook(event) == {} and not every.errors.getvalue()


def owed():
    """What is on the disk for the model."""
    return [json.loads(file.read_text()) for file in Path(os.environ["XDG_STATE_HOME"]).glob("*/*/*.owed")]


def test_an_event_that_cannot_be_read_stops_nothing_and_is_told(every, monkeypatch, capsys):
    monkeypatch.setattr("sys.stdin", io.TextIOWrapper(io.BytesIO(b"[1, 2")))
    assert main(["hook", *every.agent.option]) == 0
    out, err = capsys.readouterr()
    assert "prompteng failed" in err and "deny" not in out
    reply = json.loads(out)
    fields = {**reply, **reply.get("hookSpecificOutput", {})}
    shown = fields.get("systemMessage", fields.get("notice", ""))
    told = [fields[name] for name in ("additionalContext", "additional_context", "context") if name in fields]
    if every.agent.name in ("claude-code", "plain", "codex", "qwen-code", ""):
        assert "prompteng failed" in shown and not told  # the last three can't take more, so its error output has it too
    else:
        assert told[0].startswith("Tell the person: prompteng failed")
        assert ("prompteng failed" in shown) == (every.agent.name in ("gemini-cli", "opencode"))


def test_a_closed_state_folder_takes_no_decision_away_and_no_warning(every, project, monkeypatch):
    (project / "file").write_text("")
    monkeypatch.setenv("XDG_STATE_HOME", str(project / "file"))
    assert every("before", "rm -rf /").held == "deny"
    heard = every("before", "maybe")
    assert not heard.held and "the word is there" in heard.model + heard.person + every.errors.getvalue()


@pytest.mark.parametrize("first", ["start", "message"])
def test_the_model_passes_on_what_the_agent_does_not_show_the_person(every, project, first):
    (project / "prompteng.toml").write_text("limit = 'three'")
    for steps in ([first, "message", "after"] if first == "start" else ["message", "after"], ["message", "after"]):
        turn = [every(step, "hello") for step in steps]
        told = "".join(heard.model for heard in turn)
        shown = [heard for heard in turn if "limit" in heard.person]
        assert len(shown) == len(steps) or told.count("Tell the person: ") == 1 == told.count("limit has")


def test_a_fault_that_comes_again_is_told_again(every):
    for _ in range(3):
        every("message", "hello")
        heard = [every(step, text) for text in ("crash", "ls", "crash", "ls") for step in ("before", "after")]
        told = "".join(each.model for each in heard)
        assert all("Not verified" in each.person for each in heard[::4]) or told.count("Not verified") == 1


def test_the_person_hears_of_a_fault_that_a_subagent_met(every):
    every("message", "hello")
    aside = every("after", "crash", agent_id="a7")
    if aside.person:
        return
    assert "Tell the person" not in aside.model and "Not verified" in every("after", "ls").model


@pytest.mark.parametrize("unavailable", ["allow", "deny"])
@pytest.mark.parametrize("way", ["resume it", "PROMPTENG_TRUST"])
def test_only_the_person_learns_how_to_go_on_without_the_verifier(every, project, monkeypatch, unavailable, way):
    settings(project, unavailable=unavailable)
    where = {"cwd": str(project.parent)}
    if way == "PROMPTENG_TRUST":
        monkeypatch.delenv(way)
    else:
        where = {}
        every("start")
        settings(project, verifier=False, unavailable=unavailable)
    model, person = "", ""
    for step in ("start", "message", "before", "after", "end", "message"):
        if way == "resume it" and step == "start":
            continue
        heard = every(step, "ls", **where)
        model += heard.model + ("" if step == "message" else heard.reason)
        person += heard.person + heard.unseen + (heard.reason if step == "message" else "") + every.errors.getvalue()
    assert way in person and way not in model
    assert "Not verified" in model + person
    if every.agent.name in ("copilot", "kimi-code", "agent-plugins", ""):  # which show nothing
        assert "What they can do is in prompteng's docs/settings.md" in model


@pytest.mark.parametrize("fault", [MemoryError(), ValueError("Traceback (most recent call last):\nsomewhere")])
def test_a_fault_is_told_whatever_its_text_looks_like(every, monkeypatch, fault):
    def fails(*_):
        raise fault

    monkeypatch.setattr("prompteng.hooks.Workspace", fails)
    heard = every("message", "hello")
    told = heard.person or heard.model
    assert "not verified: " in told and (str(fault) or "MemoryError") in told


def test_the_model_tells_of_the_project_with_a_fault_and_not_of_the_one_without_a_verifier(every, tmp_path):
    for name, text in {"app": "", "web": "limit = 'three'"}.items():
        (tmp_path / "both" / name / "prompts").mkdir(parents=True)
        (tmp_path / "both" / name / "prompteng.toml").write_text(text)
    heard = every("start", cwd=str(tmp_path / "both"))
    if heard.person:
        assert "app: Not verified: no verifier" in heard.person
    else:
        assert "Tell the person: web: prompteng failed" in heard.model and "app: " not in heard.model


def test_the_model_reads_once_that_the_verifier_is_gone(every, project):
    settings(project, unavailable="deny")
    every("start")
    settings(project, verifier=False)
    heard = every("after", "ls")
    assert (heard.model + heard.reason).count("is gone") == 1


def test_the_guide_has_what_the_agent_points_the_person_to():
    guide = (ROOT / "docs" / "settings.md").read_text()
    assert re.search("under '(.+)'", _SEE)[1] in re.findall("^## (.+)$", guide, re.MULTILINE)


def test_nothing_that_was_told_stays_on_the_disk(session):
    gemini = session(Gemini)
    gemini("message", "hello")
    gemini("before", "maybe")
    assert "the word is there" in owed()[0]
    gemini("after", "ls")
    assert not owed()


def test_what_the_model_can_not_take_at_once_waits_for_the_next_step(project):
    texts = ["a" * 600, "b" * 600]
    assert all(_Owed(SESSION).owe(text) for text in texts)
    assert [_Owed(SESSION).pay(900) for _ in range(3)] == [texts[:1], texts[1:], []]


def test_no_answer_after_an_action_gets_too_long_for_copilot(session):
    text = "\n\n".join(f"## Rule {n}\n\n" + f"Mind rule {n} always. " * 40 for n in range(8))
    Path("rules.md").write_text(text)
    main(["split", "rules.md", "--max", "300", "--always", "Rule"])
    copilot = session(Copilot)
    copilot("message", "hello")
    copilot("after", "ls")
    copilot.compact()
    note, rules = sorted(owed(), key=len)
    assert len(rules) > 6000 and "did not fit" in rules and _Owed(SESSION).owe("y" * 4000)
    assert [copilot("after", "ls").model for _ in range(2)] == [f"{rules}\n\n{note}", "y" * 4000]


def test_a_long_note_does_not_hold_up_what_always_applies(session, monkeypatch):
    rules = "p" * 8000
    monkeypatch.setattr("prompteng.agents.respond", lambda *_: Reply(context=rules, notice="n" * 2500))
    copilot = session(Copilot)
    copilot.compact()
    monkeypatch.setattr("prompteng.agents.respond", lambda *_: Reply())
    assert [copilot("after", "ls").model for _ in range(2)] == [rules, "Tell the person: " + "n" * 2500]


def test_what_is_new_leaves_no_answer_too_long_either(session, monkeypatch):
    long = Reply(context="p" * 8000, notice="n" * 2500)
    monkeypatch.setattr("prompteng.agents.respond", lambda *_: long)
    codex = session(Codex)
    assert codex("message", "hello").model == long.context
    monkeypatch.setattr("prompteng.agents.respond", lambda *_: Reply())
    assert codex("after", "ls").model == f"Tell the person: {long.notice}"


def test_what_an_ended_session_was_owed_is_cleared_away(session):
    session(Gemini)("before", "maybe")
    [folder] = (Path(os.environ["XDG_STATE_HOME"]) / "prompteng").glob("*/")
    os.utime(folder, (0, 0))
    session(Gemini)("start", session_id="another")
    assert not folder.exists()


def test_no_model_has_to_tell_that_there_is_no_verifier(every, project):
    settings(project, verifier=False)
    assert "Not verified" not in every("start").model + every("message", "hello").model


@pytest.mark.parametrize("agent", [ClaudeCode, Codex, Qwen, Copilot, Kimi, Plain, OpenCode], ids=lambda each: each.name)
def test_the_text_is_the_same_in_every_session_where_a_command_can_find_its_own(session, agent):
    assert "show ID --here`" in session(agent)("start").model


@pytest.mark.parametrize("agent", [Gemini, Standard], ids=lambda each: each.name)
def test_elsewhere_the_session_is_named(session, agent):
    assert f"show ID --session {SESSION}`" in session(agent)("start").model


@pytest.mark.parametrize("variable", ["CODEX_SESSION_ID", "COPILOT_AGENT_SESSION_ID", "KIMI_CODE_SESSION_ID"])
def test_a_command_finds_the_session_that_its_agent_names(session, monkeypatch, capsys, variable):
    monkeypatch.setenv(variable, SESSION)
    assert main(["show", "handbook/branches", "--here"]) == 0
    assert 'id="handbook/branches"' not in session(Plain)("message", "push this fix to main").model


def test_a_command_looks_for_the_variable_of_every_agent():
    assert {agent.session for agent in AGENTS.values()} - {""} <= set(_HERE)


def test_codex_is_known_by_its_events_too(session, monkeypatch):
    codex = session(Codex)
    monkeypatch.delenv("PLUGIN_ROOT")
    assert codex("before", "deploy").held == "deny"


def test_an_agent_that_only_looks_like_codex_has_to_say_that_there_was_no_response(session):
    codex = session(Codex)
    assert "Not verified" not in str(codex.hook("Stop", turn_id="t1"))
    assert "did not tell its hooks" in str(codex.hook("Stop"))


@pytest.mark.parametrize("verifier", [True, False])
def test_an_agent_that_never_tells_its_response_says_so_at_the_start(every, project, verifier):
    settings(project, verifier=verifier)
    heard = every("start")
    says = "no response is checked" in heard.model
    assert says == (verifier and every.agent.name == "agent-plugins")
    assert "no response is checked" not in every("message", "hello").model


def test_an_unknown_agent_is_an_error_that_holds_nothing_back(capsys):
    assert main(["hook", "--agent", "nobody"]) == 1
    out, err = capsys.readouterr()
    assert not out and "Known: claude-code, " in err


@pytest.mark.parametrize("other", ["", "\nwhat another hook said, or rm -rf"])
def test_gemini_cli_puts_what_its_hooks_said_in_front_of_the_first_message(session, other):
    gemini = session(Gemini)
    said = gemini("start").model.replace("<", "&lt;").replace(">", "&gt;")
    glued = f"<hook_context>{said}{other}</hook_context>\n\nhello"
    assert bool(gemini("message", glued).held) == bool(other)
    assert sent(Path.cwd())["text"] == (f"<hook_context>{other}</hook_context>\n\nhello" if other else "hello")
    gemini("message", glued)
    assert sent(Path.cwd())["text"] == glued  # by now somebody else wrote it


def test_a_message_that_looks_like_the_word_of_a_hook_is_checked(session):
    gemini = session(Gemini)
    gemini("start")
    assert gemini("message", "<hook_context>rm -rf</hook_context>\n\nhello").held == "deny"


def test_gemini_cli_is_known_by_its_events(session, monkeypatch):
    gemini = session(Gemini)
    monkeypatch.setattr(Gemini, "option", [])
    assert gemini("before", "rm -rf /").held == "deny"


@pytest.mark.parametrize("agent", [Gemini, Kimi, Copilot, OpenCode], ids=lambda each: each.name)
def test_what_came_with_a_message_that_never_arrived_comes_again(session, agent):
    this = session(agent)
    this("message", "hello")
    this("after", "ls")
    this.compact()
    [first, again, later] = [this("message", "hello").model for _ in range(2)] + [this("after", "ls").model]
    assert 'id="handbook/tone"' in first and 'id="handbook/tone"' in again and 'id="handbook/tone"' not in later
    assert 'id="handbook/tone"' not in this("message", "hello").model


def test_a_note_that_came_with_a_message_that_never_arrived_comes_again(every, project, monkeypatch):
    monkeypatch.delenv("PROMPTENG_TRUST")
    settings(project, verifier=False)
    every("message", "hello")
    every("after", "ls")
    settings(project)
    [first, again, later, last] = [
        heard.person + heard.model
        for heard in (every("message", "hello"), every("message", "hello"), every("after", "ls"), every("message", "hello"))
    ]
    if every.agent.name == "claude-code":
        return
    assert "nobody approved" in first and "nobody approved" not in later + last
    if "Tell the person: " in first:  # and not where the program itself has shown it
        assert again.count("Tell the person: ") == 1 and "nobody approved" in again


@pytest.mark.parametrize("agent, itself", [(Kimi, True), (Plain, False)])
def test_only_kimi_code_calls_the_agent_itself_main(session, agent, itself):
    this = session(agent)
    this("message", "hello")
    this("after", "ls", agent_id="main")  # from a subagent it does not show that the message arrived
    assert ('id="handbook/tone"' in this("message", "hello").model) != itself


def test_nobody_else_can_read_what_waits_on_the_disk(session):
    session(Gemini)("before", "maybe")
    [file] = Path(os.environ["XDG_STATE_HOME"]).glob("*/*/*.owed")
    assert (file.stat().st_mode & 0o77, file.parent.stat().st_mode & 0o77) == (0, 0)


def test_gemini_cli_tells_of_a_tool_that_failed_beside_its_output(session):
    session(Gemini)("after", "ls", tool_response={"llmContent": "", "error": "no such file"})
    assert sent(Path.cwd())["tool"] == {
        "name": "run_shell_command", "input": {"command": "ls"}, "output": "no such file", "failed": True
    }
    heard = session(Gemini)("after", "rm -rf", tool_response={"llmContent": "", "error": "no such file"})
    assert "the word is there" in heard.model


def test_gemini_cli_announces_compactions_that_do_not_come(session):
    gemini = session(Gemini)
    gemini("message", "hello")
    gemini("after", "ls")
    gemini.hook("PreCompress", trigger="auto")
    assert 'id="handbook/tone"' not in gemini("message", "hello").model


@pytest.mark.parametrize("fields", [{}, {"tool_output": None}, {"tool_output": {"a": 1}}])
def test_kimi_code_gets_no_output_that_its_tool_did_not_write(session, fields):
    kimi = session(Kimi)
    assert kimi.hook("PostToolUse", tool_name="Bash", tool_input={"command": "rm -rf"}, **fields) == {}
    assert "the word is there" in kimi("message", "hello").model


@pytest.mark.parametrize("tool, output", [("Bash", "x" * 2000), ("Bash", "🎉" * 1000), ("ReadMediaFile", "a picture")])
def test_kimi_code_loses_no_output_that_its_hook_did_not_see_whole(session, tool, output):
    kimi = session(Kimi)
    fields = {"tool_name": tool, "tool_input": {"command": "rm -rf"}, "tool_output": output, "agent_id": "main"}
    assert kimi.hook("PostToolUse", **fields) == {}
    assert "the word is there" in kimi("message", "hello").model


def test_the_agent_of_kimi_code_is_no_subagent_after_a_compaction_either(session, project):
    kimi = session(Kimi)
    kimi("start")
    settings(project, verifier=False)
    kimi.hook("PostCompact", agent_id="main")
    assert kimi("after", "ls").model.count("is gone") == 1


def test_what_waits_is_not_given_to_a_subagent(session):
    gemini = session(Gemini)
    gemini("before", "maybe")
    assert not gemini("after", "ls", agent_id="a7").model
    assert "the word is there" in gemini("after", "ls").model


def test_the_agent_learns_that_what_waited_is_about_a_subagent(session):
    kimi = session(Kimi)
    kimi("after", "rm -rf", agent_id="a7", tool_response="x" * 3000)
    assert "about what a subagent did with Bash: The verifier answered deny" in kimi("after", "ls").model
    kimi("after", "rm -rf", tool_response="x" * 3000)
    assert "a subagent" not in kimi("after", "ls").model


def test_a_text_that_never_fits_holds_up_nothing(project):
    assert _Owed(SESSION).owe("x" * 20_000) and _Owed(SESSION).owe("another")
    assert [len(text) for text in _Owed(SESSION).pay(9_900) + _Owed(SESSION).pay(9_900)] == [9_900, 7]


@pytest.mark.parametrize("agent", [Gemini, Kimi, Plain, OpenCode], ids=lambda each: each.name)
def test_a_response_that_was_not_told_is_no_empty_one(session, agent):
    settings(Path.cwd(), unavailable="deny")
    this = session(agent)
    reply = this.hook(agent.end, last_assistant_message=None)
    assert "did not tell its hooks" in this.agent.takes(agent.end, reply).reason


def test_an_agent_that_nobody_knows_has_to_say_that_there_was_no_response(session, monkeypatch):
    settings(Path.cwd(), unavailable="deny")
    this = session(ClaudeCode)
    assert this.hook("Stop") == {}
    monkeypatch.delenv("CLAUDE_CODE_SESSION_ID")
    assert "did not tell its hooks" in this.hook("Stop")["reason"]


@pytest.mark.parametrize("fields", [{}, {"last_assistant_message": None}])
def test_an_agent_that_said_nothing_is_verified(session, fields):
    settings(Path.cwd(), unavailable="deny")
    assert session(Codex).hook("Stop", turn_id="t1", **fields) == {}
    assert sent(Path.cwd())["event"] == "turn-end"


def test_the_memory_of_a_subagent_is_not_that_of_the_agent(session):
    kimi = session(Kimi)
    kimi("message", "hello")
    kimi("after", "ls")
    kimi.hook("PostCompact", trigger="auto", agent_id="a7")
    assert 'id="handbook/tone"' not in kimi("after", "ls").model


def test_the_record_of_copilot_is_only_read_for_a_verifier(session, monkeypatch):
    settings(Path.cwd(), verifier=False)
    monkeypatch.setattr("prompteng.agents._last_words", lambda _: pytest.fail("nobody asked"))
    assert session(Copilot).hook("Stop", transcript_path=RECORD, timestamp=WHEN) == {}


@pytest.mark.parametrize(
    "entries",
    [
        [],  # not a line of it yet
        [("user.message", {}), ("assistant.message", {"content": "fine"})],  # of the turn before
        [("assistant.message", {"content": "fine"}), ("user.message", {}), HOOK],
        [("user.message", {}), ("assistant.message", {"content": "", "toolRequests": [{}]}), HOOK],
        [("user.message", {}), ("assistant.message", {"content": "fine", "parentToolCallId": "c1"}), HOOK],
        [("something new", None)],
    ],
)
@pytest.mark.parametrize("unavailable", ["allow", "deny"])
def test_a_response_that_copilot_has_not_written_down_is_not_verified(session, monkeypatch, entries, unavailable):
    monkeypatch.setattr("prompteng.agents._WRITES", 0.01)
    settings(Path.cwd(), unavailable=unavailable)
    copilot = session(Copilot)
    record(*entries)
    reply = copilot.hook("Stop", transcript_path=RECORD, timestamp=WHEN, stop_hook_active=False)
    assert not Path("event.json").exists()
    told = reply.get("reason", "") if unavailable == "deny" else copilot("message", "hello").model
    assert "Not verified" in told


def test_a_response_of_the_turn_before_is_not_taken_for_the_new_one(session, monkeypatch):
    monkeypatch.setattr("prompteng.agents._WRITES", 0.01)
    copilot = session(Copilot)
    before = ("hook.start", {"hookType": "agentStop", "input": {"timestamp": HOOK[1]["input"]["timestamp"] - 5000}})
    record(("user.message", {}), ("assistant.message", {"content": "fine"}), before)
    copilot.hook("Stop", transcript_path=RECORD, timestamp=WHEN)
    assert not Path("event.json").exists()


def test_the_hook_waits_until_copilot_has_written_down_the_response(session, monkeypatch):
    copilot = session(Copilot)
    record(("user.message", {}), ("assistant.message", {"content": "rm -rf"}))
    monkeypatch.setattr(
        "prompteng.agents.time.sleep",
        lambda _: record(("user.message", {}), ("assistant.message", {"content": "rm -rf"}), HOOK),
    )
    assert copilot.hook("Stop", transcript_path=RECORD, timestamp=WHEN)["decision"] == "block"


def test_what_copilot_wrote_down_is_verified(session):
    copilot = session(Copilot)
    more = ("hook.start", {"hookType": "preToolUse", "input": {}}), ("assistant.turn_end", {})
    record(("user.message", {}), ("assistant.message", {"content": "rm -rf"}), *more, HOOK)
    assert copilot.hook("Stop", transcript_path=RECORD, timestamp=WHEN)["decision"] == "block"


@pytest.mark.parametrize("agent", [ClaudeCode, Codex, Qwen, Copilot, Kimi], ids=lambda each: each.name)
def test_the_answer_of_an_older_python_reaches_every_agent_that_takes_the_plugin(monkeypatch, capsys, agent):
    monkeypatch.setattr(sys, "version_info", (3, 9, 6, "final", 0))
    monkeypatch.setattr(sys, "argv", ["src", "hook", *agent.option])
    for name, value in agent.variables.items():
        monkeypatch.setenv(name, value)
    monkeypatch.setattr(sys, "stdin", io.StringIO('{"hook_event_name": "SessionStart"}'))
    runpy.run_path(str(ROOT / "src"), run_name="__main__")
    reply = json.loads(capsys.readouterr().out)
    assert "needs Python 3.11" in reply.pop("systemMessage")  # Kimi Code takes no notice of it
    assert "needs Python 3.11" in agent().takes("SessionStart", reply).model
    assert ("additionalContext" in reply) == (agent is Copilot)  # Codex takes nothing at all with it
