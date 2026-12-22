"""Each case goes through the real entry point: `python -m prompteng hook`."""

import json
import subprocess
import sys

import pytest
from conftest import sent, settings

from prompteng.cli import main


@pytest.fixture
def hook(project):
    main(["split", "handbook.md", "--max", "400"])

    def run(event, **fields):
        payload = {"hook_event_name": event, "session_id": "s1", "cwd": str(project), **fields}
        done = subprocess.run(
            [sys.executable, "-m", "prompteng", "hook"], input=json.dumps(payload), capture_output=True, text=True
        )
        assert (done.returncode, done.stderr) == (0, "")
        return json.loads(done.stdout) if done.stdout else {}

    return run


def bash(command):
    return {"tool_name": "Bash", "tool_input": {"command": command}}


def test_the_prompts_that_apply_go_beside_the_message(hook):
    output = hook("UserPromptSubmit", prompt="push this fix to main")["hookSpecificOutput"]
    assert output["hookEventName"] == "UserPromptSubmit"
    assert 'id="handbook/branches"' in output["additionalContext"]
    assert hook("UserPromptSubmit", prompt="hi") == {}


def test_a_denied_message_is_blocked_and_brings_no_prompts(hook):
    reply = hook("UserPromptSubmit", prompt="push to main and rm -rf the rest")
    assert reply["decision"] == "block" and "planted" in reply["reason"]
    assert "hookSpecificOutput" not in reply


def test_a_warning_on_a_message_keeps_its_prompts(hook):
    context = hook("UserPromptSubmit", prompt="maybe push this fix to main")["hookSpecificOutput"]["additionalContext"]
    assert "handbook/branches" in context and "planted" in context


def test_an_allowed_action_leaves_the_usual_permissions_in_charge(hook, project):
    assert hook("PreToolUse", **bash("ls")) == {}
    assert sent(project)["event"] == "before-tool"


@pytest.mark.parametrize("command, decision", [("rm -rf /", "deny"), ("deploy", "ask")])
def test_a_denied_or_doubtful_action_is_held(hook, command, decision):
    output = hook("PreToolUse", **bash(command))["hookSpecificOutput"]
    assert output["permissionDecision"] == decision and "planted" in output["permissionDecisionReason"]


def test_findings_after_an_action_reach_the_agent(hook, project):
    assert hook("PostToolUse", **bash("ls"), tool_response={"stdout": "rm -rf"})["decision"] == "block"
    reply = hook("PostToolUseFailure", **bash("ls"), error="Exit code 1: rm -rf")
    assert "planted" in reply["hookSpecificOutput"]["additionalContext"]
    assert sent(project)["tool"]["failed"] is True


def test_a_denied_response_goes_back_once_and_then_the_person_is_told(hook):
    assert hook("Stop", last_assistant_message="I ran rm -rf", stop_hook_active=False)["decision"] == "block"
    reply = hook("Stop", last_assistant_message="I ran rm -rf", stop_hook_active=True)
    assert "decision" not in reply and "planted" in reply["systemMessage"]
    assert hook("Stop", last_assistant_message="Done.") == {}


def test_a_session_starts_with_the_list_and_says_when_nothing_is_verified(hook, project):
    reply = hook("SessionStart", source="startup")
    assert "- handbook/incidents: Incidents" in reply["hookSpecificOutput"]["additionalContext"]
    assert "systemMessage" not in reply
    settings(project, verifier=False)
    assert "Not verified" in hook("SessionStart", source="startup")["systemMessage"]
    assert hook("PreToolUse", **bash("ls")) == {}


def test_what_reaches_claude_code_stays_under_its_limit(hook, project):
    text = "\n\n".join(f"## Release step {n}\n\n" + f"Deploy step {n}. " * 60 for n in range(300))
    (project / "big.md").write_text(text)
    main(["split", "big.md"])
    start = hook("SessionStart", source="startup")["hookSpecificOutput"]["additionalContext"]
    assert len(start) < 10_000 and "more are in `prompteng list`" in start
    message = hook("UserPromptSubmit", prompt="maybe do release step 7, 8, 9, 10, 11, 12, 13 and 14")
    assert 5000 < len(message["hookSpecificOutput"]["additionalContext"]) < 10_000


@pytest.mark.parametrize("unavailable", ["allow", "deny"])
def test_a_fault_of_its_own_is_shown_and_follows_the_settings(hook, project, unavailable):
    settings(project, unavailable=unavailable)
    next((project / "prompts").rglob("*.md")).write_text("damaged")
    reply = hook("UserPromptSubmit", prompt="push to main")
    assert "no front matter" in (reply["systemMessage"] if unavailable == "allow" else reply["reason"])
    assert (reply.get("decision") == "block") == (unavailable == "deny")


def test_a_project_without_prompts_is_left_alone(hook, project, tmp_path):
    other = tmp_path / "other"
    other.mkdir()
    assert hook("UserPromptSubmit", prompt="push to main", cwd=str(other)) == {}
