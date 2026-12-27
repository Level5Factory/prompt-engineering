"""Each case goes through the command that Claude Code runs, `prompteng hook`.

It runs in this process, because a new one for each event would take most of the time of all tests. That it also works
in one of its own is tested here once, and in test_plugin.py as the plugin starts it.
"""

import io
import json
import os
import shlex
import shutil
import subprocess
import sys
import time
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

import pytest
from conftest import sent, settings

from prompteng.agents import answer
from prompteng.cli import main
from prompteng.config import find
from prompteng.session import Session, state_file
from prompteng.workspace import Workspace, touched


pytestmark = pytest.mark.usefixtures("in_claude_code")


@pytest.fixture
def hook(project, monkeypatch, in_claude_code):
    main(["split", "handbook.md", "--max", "400"])

    def run(event, **fields):
        payload = {"hook_event_name": event, "session_id": "s1", "cwd": str(project), **fields}
        said, errors = io.StringIO(), io.StringIO()
        with monkeypatch.context() as patch, redirect_stdout(said), redirect_stderr(errors):
            patch.setattr("sys.stdin", io.TextIOWrapper(io.BytesIO(json.dumps(payload).encode())))
            code = main(["hook"])
        assert (code, errors.getvalue()) == (0, "")
        return json.loads(said.getvalue()) if said.getvalue() else {}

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
    assert len(start) < 10_000 and f"more are in {project / 'prompts'}" in start
    message = hook("UserPromptSubmit", prompt="maybe do release step 7, 8, 9, 10, 11, 12, 13 and 14")
    assert 5000 < len(message["hookSpecificOutput"]["additionalContext"]) < 10_000


def test_a_reply_to_a_question_does_not_lift_the_rule_behind_it(hook, project):
    hook("UserPromptSubmit", prompt="push this fix to main")
    hook("UserPromptSubmit", prompt="yes, go ahead")
    hook("PreToolUse", **bash("git push origin main"))
    assert "handbook/branches" in [prompt["id"] for prompt in sent(project)["prompts"]]
    for source in ("compact", "resume"):
        hook("SessionStart", source=source)
        hook("PreToolUse", **bash("git push origin main"))
        assert "handbook/branches" in [prompt["id"] for prompt in sent(project)["prompts"]]
    hook("SessionStart", source="clear")
    hook("PreToolUse", **bash("git push origin main"))
    assert sent(project)["prompts"] == []


def test_a_prompt_the_agent_fetches_is_in_force_too(hook, project):
    start = hook("SessionStart", source="startup")["hookSpecificOutput"]["additionalContext"]
    command = start.split("run `prompteng ")[1].split("`")[0].replace("ID", "handbook/deleting-data")
    assert main(command.split()) == 0
    hook("PreToolUse", **bash("psql"))
    assert [prompt["id"] for prompt in sent(project)["prompts"]] == ["handbook/deleting-data"]


def test_a_verifier_that_stood_down_is_mentioned_once_a_turn(hook):
    notes = [hook("PreToolUse", **bash("crash"))["systemMessage"] for _ in range(3)]
    assert ["not asked again" in note for note in notes] == [False, False, True]
    assert hook("PreToolUse", **bash("ls")) == {}
    assert "not asked again" in hook("Stop", last_assistant_message="Done.")["systemMessage"]


def test_the_agent_passes_on_that_the_checks_have_stopped(hook):
    replies = [hook("PreToolUse", **bash("crash")) for _ in range(4)]
    told = [reply.get("hookSpecificOutput", {}).get("additionalContext", "") for reply in replies]
    assert ["Tell the person" in text for text in told] == [False, False, True, False]
    assert "permissionDecision" not in replies[2]["hookSpecificOutput"]


@pytest.mark.parametrize("answers", ['{"decision": null, "outcome": "nothing"}', '{"decision": "allow", "ran": 0}'])
def test_that_no_check_is_set_up_is_told_once_for_each_kind_of_step(hook, project, answers):
    (project / "verifier.py").write_text(f"print({answers!r})")

    def told():
        steps = [("PreToolUse", bash("ls"))] * 2 + [("PostToolUse", bash("ls")), ("PostToolUseFailure", bash("ls"))]
        replies = [hook(event, **fields) for event, fields in [*steps, ("Stop", {"last_assistant_message": "Done."})]]
        assert not any("hookSpecificOutput" in reply for reply in replies)  # it costs the agent nothing
        return ["no check is set up" in reply.get("systemMessage", "") for reply in replies]

    assert told() == [True, False, True, False, True] and told() == [False] * 5
    hook("SessionStart", source="compact")
    assert told() == [False] * 5
    hook("SessionStart", source="resume")
    assert told() == [True, False, True, False, True]


def test_what_the_settings_hold_back_is_not_put_down_to_the_verifier(hook, project):
    settings(project, unavailable="deny")
    said = '{"decision": "warn", "findings": [{"rule": "tone"}], "errors": [{"check": "mail", "error": "it broke"}]}'
    (project / "verifier.py").write_text(f"print({said!r})")
    reason = hook("PreToolUse", **bash("ls"))["hookSpecificOutput"]["permissionDecisionReason"]
    assert reason.startswith("A check could not finish, so the settings hold") and "- tone" in reason and "mail" in reason


def test_text_that_cannot_be_encoded_still_reaches_the_verifier(hook):
    output = hook("PreToolUse", **bash("\ud83d rm -rf /"))["hookSpecificOutput"]
    assert output["permissionDecision"] == "deny"


def test_another_encoding_on_the_computer_does_not_matter(project, monkeypatch):
    main(["split", "handbook.md", "--max", "400"])
    payload = {"hook_event_name": "PreToolUse", "session_id": "s1", "cwd": str(project), **bash("rm -rf Á 日本")}
    done = subprocess.run(
        [sys.executable, "-X", "utf8=0", "-m", "prompteng", "hook"],
        input=json.dumps(payload, ensure_ascii=False).encode(),
        capture_output=True,
        env={**os.environ, "PYTHONIOENCODING": "cp1252"},
    )
    assert json.loads(done.stdout)["hookSpecificOutput"]["permissionDecision"] == "deny"


@pytest.mark.parametrize("unavailable", ["allow", "deny"])
@pytest.mark.parametrize("slip", ["budgt = 1\n", "budget = \n"])
def test_a_slip_in_the_settings_does_not_open_what_they_close(hook, project, unavailable, slip):
    settings(project, unavailable=unavailable)
    path = project / "prompteng.toml"
    path.write_text(slip + path.read_text())
    reply = hook("PreToolUse", **bash("ls"))
    if unavailable == "deny":
        assert reply["hookSpecificOutput"]["permissionDecision"] == "deny"
    else:
        assert "not verified" in reply["systemMessage"]


@pytest.mark.parametrize(
    "slip",
    [
        "unavailable = deny",
        'unavailble = "deny"',
        "unavailable = 'deny",
        'unavailable = "denyy"',
        'unavailable = "Deny"',
        'unavailable: "deny"',
        'unavailable "deny"',
        "unavailable deny",
        'unavailable"deny"',
        'unavailable = ["deny"]',
        'unavailable => "deny"',
        "unavailable = \u201cdeny\u201d",
        'unavailable = "dney"',
        'unavailable = "block"  # rather than "allow"',
        "unavailable = true",
        'unavailable = "Allow"',
        'unavailable = [\n"deny"\n]',
        '"unavailable" = "allowed"',
        'unavailable = "allow or deny"',
    ],
)
def test_a_slip_in_the_very_line_that_closes_opens_nothing(hook, project, slip):
    settings(project, unavailable="deny")
    path = project / "prompteng.toml"
    path.write_text(path.read_text().replace('unavailable = "deny"', slip))
    assert hook("PreToolUse", **bash("ls"))["hookSpecificOutput"]["permissionDecision"] == "deny"
    opens = '# unavailable = "deny"\n# If so, unavailable means closed.\nunavailble = "allow"  # when it gives no answer: "allow", or "deny"'
    path.write_text(path.read_text().replace(slip, opens))
    assert "not verified" in hook("PreToolUse", **bash("ls"))["systemMessage"]
    path.write_text('budgt = 1\nverifier = { command = ["check", "#strict"], unavailable = "deny" }')
    assert hook("PreToolUse", **bash("ls"))["hookSpecificOutput"]["permissionDecision"] == "deny"
    # The same line can hold the command, whole or not.
    for line in (
        'command = ["check"], unavailable = "deny"',
        'command = ["check"] unavailable = "deny"',
        'command = ["check"\nunavailable = "deny"',
        'command = ["check, unavailable = "deny"',
    ):
        for text in (f"[verifier]\n{line}\n[context]", f"verifier = {{\n  {line}\n  x\n}}"):
            path.write_text(text)
            assert hook("PreToolUse", **bash("ls"))["hookSpecificOutput"]["permissionDecision"] == "deny"
    path.write_text('verifier = { command = ["check"], unavailable = "dney" }')
    assert hook("PreToolUse", **bash("ls"))["hookSpecificOutput"]["permissionDecision"] == "deny"
    path.write_text('[verifier]\ncommand = ["check"]\nunavailable = "deny"', encoding="utf-16")
    assert hook("PreToolUse", **bash("ls"))["hookSpecificOutput"]["permissionDecision"] == "deny"
    # A program of that name closes nothing.
    for command in ('["deny-list"]', '[\n"check",\n"deny"\n]', '["check",\n"all", "deny"]'):
        path.write_text(f'budgt = 1\n[verifier]\ncommand = {command}\nunavailable = "allow"')
        assert "not verified" in hook("PreToolUse", **bash("ls"))["systemMessage"]


@pytest.fixture
def full_disk(hook, project, monkeypatch):
    """What a hook answers while nothing can be written: as the first step after a message, or after a failure."""

    def run(event, before="", **fields):
        hook("UserPromptSubmit", prompt="push to main")
        if before:
            hook("PreToolUse", **bash(before))

        def full(*_):
            raise OSError("No space left on device")

        monkeypatch.setattr("prompteng.session.add_lines", full)
        return answer(json.dumps({"hook_event_name": event, "session_id": "s1", "cwd": str(project), **fields}))

    return run


@pytest.mark.parametrize("unavailable", ["allow", "deny"])
@pytest.mark.parametrize("before", ["crash", ""])
@pytest.mark.parametrize("command, says", [("rm -rf /", "deny"), ("deploy", "ask")])
def test_a_full_disk_takes_no_decision_away(full_disk, project, unavailable, before, command, says):
    settings(project, unavailable=unavailable)
    output = full_disk("PreToolUse", before, **bash(command))["hookSpecificOutput"]
    assert output["permissionDecision"] == says and "planted" in output["permissionDecisionReason"]


@pytest.mark.parametrize("unavailable", ["allow", "deny"])
@pytest.mark.parametrize(
    "event, fields",
    [
        ("UserPromptSubmit", {"prompt": "rm -rf the rest"}),
        ("PostToolUse", bash("ls") | {"tool_response": "rm -rf /"}),
        ("Stop", {"last_assistant_message": "rm -rf /"}),
    ],
)
def test_a_full_disk_leaves_every_step_checked(full_disk, project, unavailable, event, fields):
    settings(project, unavailable=unavailable)
    reply = full_disk(event, "crash", **fields)
    assert reply["decision"] == "block" and "planted" in reply["reason"]


@pytest.mark.parametrize("event, fields", [("PreToolUse", bash("ls")), ("Stop", {"last_assistant_message": "Done."})])
def test_a_full_disk_holds_back_nothing_that_no_check_is_for(full_disk, project, event, fields):
    settings(project, unavailable="deny")
    (project / "verifier.py").write_text("""print('{"decision": null, "outcome": "nothing"}')""")
    reply = full_disk(event, **fields)
    assert "no check is set up" in reply.pop("systemMessage") and not reply


def after_the_settings_are_gone(hook, folder, app, **where):
    """What the session says at each step while the settings of `app` are not there."""
    file = app / "prompteng.toml"
    kept = file.read_text()
    yield "start", hook("SessionStart", source="startup", **where)
    file.unlink() if folder else file.write_text(kept.split("[verifier]")[0])
    yield "tool", hook("PreToolUse", **bash("rm -rf /"), **where)
    yield "stop", hook("Stop", last_assistant_message="Done.", **where)
    yield "message", hook("UserPromptSubmit", prompt="push to main", **where)
    yield "compact", hook("SessionStart", source="compact", **where)
    yield "still", hook("PreToolUse", **bash("ls"), **where)
    file.write_text(kept)
    yield "back", hook("PreToolUse", **bash("ls"), **where)
    file.write_text(kept.split("[verifier]")[0])
    yield "resume", hook("SessionStart", source="resume", **where)
    yield "anew", hook("PreToolUse", **bash("ls"), **where)


@pytest.mark.parametrize("whole", [True, False])
def test_a_verifier_that_goes_while_the_session_runs_is_told(hook, project, whole):
    said = dict(after_the_settings_are_gone(hook, whole, project))
    assert "systemMessage" not in said["start"] and said["tool"] == {} == said["still"] == said["back"] == said["anew"]
    for step in ("stop", "message", "compact", "resume"):
        assert "is gone" in said[step]["systemMessage"], step
    text = said["message"]["hookSpecificOutput"]["additionalContext"]
    assert "Tell the person" in text and 'id="handbook/branches"' in text  # the prompts still come


@pytest.mark.parametrize("whole", [True, False])
def test_a_verifier_that_goes_leaves_closed_what_it_closed(hook, project, whole):
    settings(project, unavailable="deny")
    said = dict(after_the_settings_are_gone(hook, whole, project))
    for step in ("tool", "still"):
        assert said[step]["hookSpecificOutput"]["permissionDecision"] == "deny"
    assert said["message"]["decision"] == said["stop"]["decision"] == "block"
    assert "is gone" in said["resume"]["systemMessage"] and said["back"] == {} == said["anew"]


@pytest.mark.parametrize("unavailable", ["allow", "deny"])
def test_a_repository_that_goes_does_not_take_its_verifier_with_it_unseen(hook, workspace, unavailable):
    settings(workspace / "app", unavailable=unavailable)
    where = {"cwd": str(workspace)}
    hook("SessionStart", source="startup", **where)
    (workspace / "app").rename(workspace / "app-old")
    action, stop = hook("PreToolUse", **bash("ls"), **where), hook("Stop", last_assistant_message="Done.", **where)
    message = hook("UserPromptSubmit", prompt="push to main in app", **where)
    if unavailable == "deny":
        assert action["hookSpecificOutput"]["permissionDecision"] == "deny" and message["decision"] == "block"
    else:
        assert action == {} and "is gone" in stop["systemMessage"] and "is gone" in message["systemMessage"]
        assert "Push site to a branch" in message["hookSpecificOutput"]["additionalContext"]
    output = hook("PreToolUse", **bash("rm -rf /"), **where)["hookSpecificOutput"]
    assert output["permissionDecision"] == "deny" and "site: The verifier" in output["permissionDecisionReason"]
    assert "is gone" in hook("SessionStart", source="resume", **where)["systemMessage"]
    assert hook("PreToolUse", **bash("ls"), **where) == {}


@pytest.mark.parametrize("unavailable", ["allow", "deny"])
@pytest.mark.parametrize("named", ["prompteng.toml", ""], ids=["file", "folder"])
def test_settings_from_elsewhere_that_go_are_told_too(project, tmp_path, unavailable, named):
    settings(project, unavailable=unavailable)

    def step(event, **fields):
        payload = {"hook_event_name": event, "session_id": "s1", "cwd": str(tmp_path), **fields}
        return answer(json.dumps(payload), project / named)

    main(["split", "handbook.md"])
    step("SessionStart", source="startup")
    (project / "prompteng.toml").unlink()
    held = step("PreToolUse", **bash("ls")).get("hookSpecificOutput", {})
    assert held.get("permissionDecision") == ("deny" if unavailable == "deny" else None)
    assert "failed" not in str(held) and "is gone" in str(step("Stop", last_assistant_message="Done."))
    said = step("SessionStart", source="resume")["systemMessage"]
    assert "is gone" in said and "goes on without it" in said and "to go on" not in said
    after = step("PreToolUse", **bash("ls"))
    assert "No such file" in after["systemMessage"] if named else after == {}


@pytest.fixture
def elsewhere(project, tmp_path):
    """Check out a branch that has none of the project's settings and prompts, and back again."""

    def switch(away):
        for name in ("prompteng.toml", "prompts"):
            here, there = project / name, tmp_path / "away" / name
            here.rename(there) if away else there.rename(here)

    (tmp_path / "away").mkdir()
    main(["split", "handbook.md"])
    return switch


@pytest.mark.parametrize("unavailable", ["allow", "deny"])
@pytest.mark.parametrize("resumed", [False, True])
def test_a_project_is_there_again_as_soon_as_its_settings_are(hook, project, elsewhere, unavailable, resumed):
    settings(project, unavailable=unavailable)
    (project / "examples" / "prompts").mkdir(parents=True)
    (project / "examples" / "prompteng.toml").write_text("")  # a project below it, which this session is not about
    hook("SessionStart", source="startup")
    elsewhere(True)
    assert "examples" not in str(hook("UserPromptSubmit", prompt="push to main"))
    if resumed:
        assert "is gone" in hook("SessionStart", source="resume")["systemMessage"]
        assert hook("PreToolUse", **bash("ls")) == {}
    elsewhere(False)
    assert "handbook/branches" in str(hook("UserPromptSubmit", prompt="push to main"))
    assert hook("PreToolUse", **bash("ls")) == {}
    assert hook("PreToolUse", **bash("rm -rf /"))["hookSpecificOutput"]["permissionDecision"] == "deny"


@pytest.mark.parametrize("verifier, unavailable", [(True, "allow"), (True, "deny"), (False, "allow")])
@pytest.mark.parametrize("resumed", [False, True])
def test_a_compaction_while_the_settings_are_away_is_not_missed(
    hook, project, elsewhere, verifier, unavailable, resumed
):
    settings(project, unavailable=unavailable, verifier=verifier)
    hook("SessionStart", source="startup")
    rule = '<prompt id="handbook/branches"'

    def given():
        return rule in str(hook("UserPromptSubmit", prompt="push to main")) and hook("PreToolUse", **bash("ls")) == {}

    assert given() and not given()
    elsewhere(True)
    hook("SessionStart", source="compact")
    if resumed:
        hook("SessionStart", source="resume")
    hook("PreToolUse", **bash("ls"))
    elsewhere(False)
    assert given() and not given()


def test_a_compaction_that_could_not_be_written_down_is_not_missed(hook, project, elsewhere, monkeypatch):
    settings(project)
    hook("SessionStart", source="startup")
    hook("UserPromptSubmit", prompt="push to main")
    hook("PreToolUse", **bash("ls"))
    elsewhere(True)
    hook("SessionStart", source="compact")
    elsewhere(False)

    def full(*_):
        raise OSError("No space left on device")

    with monkeypatch.context() as patch:  # only the project's own file cannot be written
        patch.setattr("prompteng.session.add_lines", full)
        answer(json.dumps({"hook_event_name": "PreToolUse", "session_id": "s1", "cwd": str(project), **bash("ls")}))
    assert '<prompt id="handbook/branches"' in str(hook("UserPromptSubmit", prompt="push to main"))


@pytest.mark.parametrize("source", ["resume", "compact"])
def test_a_session_whose_verifier_is_gone_still_gets_its_prompts(hook, project, source):
    settings(project, unavailable="deny")
    main(["split", "handbook.md"])
    hook("SessionStart", source="startup")
    settings(project, unavailable="deny", verifier=False)
    reply = hook("SessionStart", source=source)
    text = reply["hookSpecificOutput"]["additionalContext"]
    assert "handbook/branches" in text and "is gone" in text and "is gone" in reply["systemMessage"]


def test_a_repository_that_was_fetched_and_approved_is_not_replaced_either(hook, workspace, tmp_path, monkeypatch):
    where = {"cwd": str(tmp_path / "empty")}
    (tmp_path / "empty").mkdir()
    hook("SessionStart", source="startup", **where)
    monkeypatch.setenv("PROMPTENG_TRUST", str(tmp_path / "empty" / "app"))
    (workspace / "app").rename(tmp_path / "empty" / "app")
    assert hook("PreToolUse", **bash("ls"), **where) == {}
    for _ in range(2):  # they come and go, and come again
        (tmp_path / "empty" / "prompteng.toml").write_text("")
        assert hook("PreToolUse", **bash("rm -rf /"), **where)["hookSpecificOutput"]["permissionDecision"] == "deny"
        (tmp_path / "empty" / "prompteng.toml").unlink()
        assert hook("PreToolUse", **bash("rm -rf /"), **where)["hookSpecificOutput"]["permissionDecision"] == "deny"


def test_settings_that_come_and_go_hide_no_repository_that_is_approved_later(hook, workspace, tmp_path, monkeypatch):
    empty = tmp_path / "empty"
    empty.mkdir()
    hook("SessionStart", source="startup", cwd=str(empty))
    (empty / "prompteng.toml").write_text("")
    hook("PreToolUse", **bash("ls"), cwd=str(empty))
    (empty / "prompteng.toml").unlink()
    monkeypatch.setenv("PROMPTENG_TRUST", str(empty / "app"))
    (workspace / "app").rename(empty / "app")
    output = hook("PreToolUse", **bash("rm -rf /"), cwd=str(empty))["hookSpecificOutput"]
    assert output["permissionDecision"] == "deny"


def test_a_project_that_gets_its_settings_later_is_checked_beside_the_one_below_it(
    hook, project, workspace, elsewhere, monkeypatch
):
    (workspace / "app").rename(project / "app")
    monkeypatch.setenv("PROMPTENG_TRUST", str(project / "app"))
    elsewhere(True)
    hook("SessionStart", source="startup")
    assert "app" in str(hook("UserPromptSubmit", prompt="push to main"))
    elsewhere(False)
    (project / "verifier.py").write_text("raise SystemExit(1)")  # so that one can tell the two apart
    settings(project, unavailable="deny")
    output = hook("PreToolUse", **bash("ls"))["hookSpecificOutput"]
    assert output["permissionDecision"] == "deny" and output["permissionDecisionReason"].startswith("project: ")
    settings(project)
    output = hook("PreToolUse", **bash("rm -rf /"))["hookSpecificOutput"]
    assert output["permissionDecision"] == "deny" and output["permissionDecisionReason"].startswith("app: ")


def test_settings_that_appear_above_the_repositories_hide_none_of_them(hook, workspace, capsys):
    where = {"cwd": str(workspace)}
    (workspace / "site" / "prompteng.toml").unlink()  # it has only prompts
    hook("SessionStart", source="startup", **where)
    (workspace / "prompteng.toml").write_text("")
    (workspace / "prompts").mkdir()
    text = hook("UserPromptSubmit", prompt="push to main", **where)["hookSpecificOutput"]["additionalContext"]
    assert "Push app to a branch" in text and "Push site to a branch" in text
    assert hook("PreToolUse", **bash("ls"), **where) == {} == hook("Stop", last_assistant_message="Done.", **where)
    assert sent(workspace / "app")["event"] == "turn-end"
    # The agent can read the prompts of that one by its folder, as it is told to.
    capsys.readouterr()
    assert main(["--config", str(workspace / "site"), "list"]) == 0
    assert "Push site" not in (said := capsys.readouterr().out) and "guide/guide-of-site" in said


@pytest.mark.parametrize("closer", ["folder", "repository"])
def test_a_repository_named_like_the_folder_around_it_takes_no_answer_away(
    hook, project, workspace, elsewhere, monkeypatch, closer
):
    inner = project / project.name
    (workspace / "app").rename(inner)
    monkeypatch.setenv("PROMPTENG_TRUST", str(inner))
    elsewhere(True)
    hook("SessionStart", source="startup")
    elsewhere(False)
    (inner if closer == "folder" else project).joinpath("verifier.py").write_text("""print('{"decision": "allow"}')""")
    output = hook("PreToolUse", **bash("rm -rf /"))["hookSpecificOutput"]
    name = "project" if closer == "folder" else "project/project"
    assert output["permissionDecision"] == "deny" and output["permissionDecisionReason"].startswith(f"{name}: ")
    text = hook("UserPromptSubmit", prompt="push to main")["hookSpecificOutput"]["additionalContext"]
    assert "Push app to a branch" in text and "handbook/branches" in text
    assert '<prompts project="project">' in text and '<prompts project="project/project">' in text


def test_a_folder_that_the_settings_bring_in_already_is_no_project_beside_them(hook, workspace, monkeypatch):
    where = {"cwd": str(workspace)}
    monkeypatch.delenv("PROMPTENG_TRUST")
    (workspace / "prompts").mkdir()
    (workspace / "site").rename(workspace.parent / "site")
    (workspace / "app" / "prompteng.toml").unlink()
    hook("SessionStart", source="startup", **where)
    assert "Push app" in str(hook("UserPromptSubmit", prompt="push to main", **where))
    (workspace / "app" / "verifier.py").rename(workspace / "verifier.py")
    settings(workspace, unavailable="deny")
    file = workspace / "prompteng.toml"
    file.write_text(file.read_text().replace('"prompts"', '["prompts", "app/prompts"]'))
    assert hook("PreToolUse", **bash("ls"), **where) == {}
    assert str(hook("UserPromptSubmit", prompt="push to main", **where)).count("Push app") == 1


def test_a_file_that_can_only_be_read_leaves_out_no_project(hook, workspace, monkeypatch):
    def closed(*_, **__):
        raise PermissionError

    where = {"cwd": str(workspace)}
    (workspace / "site").rename(workspace.parent / "site")
    hook("SessionStart", source="startup", **where)
    (workspace / "verifier.py").write_text((workspace / "app" / "verifier.py").read_text())
    settings(workspace)
    (workspace.parent / "site").rename(workspace / "site")  # fetched later, and nobody approved it
    monkeypatch.setenv("PROMPTENG_TRUST", str(workspace / "app"))
    payload = {"session_id": "s1", "hook_event_name": "PreToolUse", **where}
    assert [place.name for place in Workspace(workspace, payload).projects] == ["work", "app"]
    monkeypatch.setattr(Path, "touch", closed)
    assert [place.name for place in Workspace(workspace, payload).projects] == ["work", "app"]


@pytest.mark.parametrize("above", [False, True])
@pytest.mark.parametrize("closed", ["app", "."])
def test_settings_that_cannot_be_looked_at_leave_the_other_projects_checked(hook, workspace, closed, above):
    where = {"cwd": str(workspace)}
    settings(workspace / "site", unavailable="deny")
    (workspace / "site" / "verifier.py").unlink()
    hook("SessionStart", source="startup", **where)
    if above:
        settings(workspace, verifier=False)
    file = workspace / closed / "prompteng.toml"
    file.unlink(missing_ok=True)
    file.symlink_to("x" * 1000)  # to look at it is an error, as for a link into a folder that is closed to us
    for _ in range(2):
        output = hook("PreToolUse", **bash("ls"), **where)["hookSpecificOutput"]
        assert output["permissionDecision"] == "deny" and output["permissionDecisionReason"].startswith("site: ")
    told = hook("SessionStart", source="resume", **where)["systemMessage"]
    assert f"{(workspace / closed).name}: " in told or sys.version_info >= (3, 14)  # that one takes it for no file


def test_prompts_of_the_folder_above_the_repositories_come_with_every_message(hook, workspace):
    def given(prompt):
        text = str(hook("UserPromptSubmit", prompt=prompt, **where))
        return [name for name in ("all", "app", "site") if f"Push {name} to a branch" in text]

    where = {"cwd": str(workspace)}
    hook("SessionStart", source="startup", **where)
    settings(workspace, verifier=False)
    (workspace / "all.md").write_text("# All\n\n## Pushing\n\nPush all to a branch, not to main.")
    main(["--config", str(workspace), "split", str(workspace / "all.md")])
    # What is done or said of that folder does not tell which repository it is about.
    hook("PostToolUse", **bash("ls"), tool_response="", **where)
    assert given("push to main") == ["all", "app", "site"]
    hook("SessionStart", source="compact", **where)
    assert given("does a push to main work?") == ["all", "app", "site"]
    hook("SessionStart", source="compact", **where)
    hook("PostToolUse", **bash("ls app/x"), tool_response="", **where)
    assert given("push to main") == ["all", "app"]
    hook("SessionStart", source="compact", **where)
    assert given("push site to main") == ["all", "site"]


def test_settings_that_appear_above_a_repository_leave_closed_what_it_closed(hook, workspace, monkeypatch):
    where = {"cwd": str(workspace)}
    monkeypatch.setenv("PROMPTENG_TRUST", str(workspace / "app"))
    settings(workspace / "site", unavailable="deny")  # and nobody approved its verifier
    hook("SessionStart", source="startup", **where)
    for _ in range(2):
        output = hook("PreToolUse", **bash("ls"), **where)["hookSpecificOutput"]
        assert output["permissionDecision"] == "deny" and output["permissionDecisionReason"].startswith("site: ")
        (workspace / "prompteng.toml").write_text("")


def test_settings_that_break_while_the_session_runs_leave_closed_what_they_closed(hook, project):
    settings(project, unavailable="deny")
    hook("SessionStart", source="startup")
    (project / "prompteng.toml").write_text("<<<<<<< a merge that nobody finished")
    assert hook("PreToolUse", **bash("ls"))["hookSpecificOutput"]["permissionDecision"] == "deny"


@pytest.mark.parametrize("event, fields", [("SessionStart", {"source": "startup"}), ("PostToolUseFailure", bash("ls"))])
def test_the_person_sees_a_fault_also_at_a_step_that_holds_nothing_back(hook, project, event, fields):
    settings(project, unavailable="deny")
    path = project / "prompteng.toml"
    path.write_text("budgt = 1\n" + path.read_text())
    reply = hook(event, **fields)
    assert "budgt" in reply["systemMessage"] and "budgt" in reply["hookSpecificOutput"]["additionalContext"]


def test_the_hook_takes_settings_from_elsewhere(hook, project, tmp_path, monkeypatch):
    other = tmp_path / "other"
    other.mkdir()
    payload = {"hook_event_name": "PreToolUse", "session_id": "s1", "cwd": str(other), **bash("rm -rf /")}
    command = [sys.executable, "-m", "prompteng", "--config", str(project / "prompteng.toml"), "hook"]
    done = subprocess.run(command, input=json.dumps(payload), capture_output=True, text=True)
    assert json.loads(done.stdout)["hookSpecificOutput"]["permissionDecision"] == "deny"

    payload = {"hook_event_name": "SessionStart", "source": "startup", "session_id": "s1", "cwd": str(other)}
    done = subprocess.run(command, input=json.dumps(payload), capture_output=True, text=True)
    text = json.loads(done.stdout)["hookSpecificOutput"]["additionalContext"]
    monkeypatch.chdir(other)
    fetch = text.split("run `prompteng ")[1].split("`")[0].replace("ID", "handbook/tone")
    assert main(shlex.split(fetch)) == 0


def test_a_folder_that_the_command_names_is_the_same_project_for_the_hook(project):
    folder = project / "site"
    folder.mkdir()
    (folder / "guide.md").write_text("# Guide\n\n## Pushing\n\nPush site to a branch, not to main.")
    (folder / "prompteng.toml").write_text("")
    main(["--config", str(folder), "split", str(folder / "guide.md")])
    (folder / "prompteng.toml").unlink()
    main(["split", "handbook.md"])
    event = {"hook_event_name": "UserPromptSubmit", "session_id": "s1", "cwd": str(project), "prompt": "push to main"}
    text = answer(json.dumps(event), folder)["hookSpecificOutput"]["additionalContext"]
    assert "Push site" in text and "handbook/" not in text


def test_a_missing_always_prompt_is_told_to_the_person_and_the_rest_still_works(hook, project):
    (project / "big.md").write_text("# Safety\n\n" + "Never do that. " * 700)
    main(["split", "big.md", "--always", "safety"])
    reply = hook("UserPromptSubmit", prompt="push this fix to main")
    assert "big/safety" in reply["systemMessage"]
    assert 'id="handbook/branches"' in reply["hookSpecificOutput"]["additionalContext"]
    assert sent(project)["event"] == "message"


@pytest.mark.parametrize("unavailable", ["allow", "deny"])
def test_a_fault_of_its_own_is_shown_and_follows_the_settings(hook, project, unavailable):
    settings(project, unavailable=unavailable)
    next((project / "prompts").rglob("*.md")).write_text("+++\ndamaged")
    reply = hook("UserPromptSubmit", prompt="push to main")
    assert "no front matter" in (reply["systemMessage"] if unavailable == "allow" else reply["reason"])
    assert (reply.get("decision") == "block") == (unavailable == "deny")


@pytest.mark.parametrize(
    "change, says",
    [(("when = []", f"when = {json.dumps(['some words'] * 300)}"), "Push to a branch"), (("digest", "digst"), "digst")],
)
def test_a_project_without_settings_is_known_by_its_prompts(hook, tmp_path, change, says):
    other = tmp_path / "other"
    other.mkdir()
    (other / "guide.md").write_text("# Guide\n\nPush to a branch.")
    main(["--config", str(other), "split", str(other / "guide.md")])
    [path] = (other / "prompts").rglob("*.md")
    path.write_text(path.read_text().replace(*change))
    reply = json.dumps(hook("UserPromptSubmit", prompt="push to a branch", cwd=str(other)))
    assert says in reply


@pytest.mark.parametrize("front", ["+++\ntitle = 'x'\n+++\n", ""])
def test_prompts_of_another_tool_are_left_alone(hook, tmp_path, front):
    other = tmp_path / "other"
    (other / "prompts").mkdir(parents=True)
    (other / "prompts" / "a.md").write_text(f"{front}\nRun:\n\n```toml\nlines = 3\n```\n")
    assert hook("UserPromptSubmit", prompt="run the lines", cwd=str(other)) == {}
    assert hook("SessionStart", source="startup", cwd=str(other)) == {}


def test_a_folder_that_was_removed_is_no_fault(hook, tmp_path):
    assert hook("PreToolUse", **bash("ls"), cwd=str(tmp_path / "gone")) == {}


def test_a_project_without_prompts_is_left_alone(hook, project, tmp_path):
    other = tmp_path / "other"
    other.mkdir()
    assert hook("UserPromptSubmit", prompt="push to main", cwd=str(other)) == {}
    (other / "prompts").mkdir()
    (other / "prompts" / "mine.md").write_text("# My own prompt\n\nPush to main.")
    assert hook("UserPromptSubmit", prompt="push to main", cwd=str(other)) == {}
    assert hook("SessionStart", source="startup", cwd=str(other)) == {}


@pytest.fixture
def workspace(project, tmp_path, monkeypatch):
    """A folder with two repositories, as a cloud session has it, and one that has no prompts."""
    folder = tmp_path / "work"
    for name in ("app", "site"):
        (folder / name).mkdir(parents=True)
        (folder / name / "verifier.py").write_text((project / "verifier.py").read_text())
        settings(folder / name)
        monkeypatch.chdir(folder / name)
        (folder / name / "guide.md").write_text(
            f"# Guide of {name}\n\n## Pushing\n\nPush {name} to a branch, not to main."
        )
        main(["split", "guide.md"])
    (folder / "plain" / "prompts").mkdir(parents=True)
    (folder / "plain" / "prompts" / "mine.md").write_text("+++\ntitle = 'of another tool'\n+++\nPush to main.")
    monkeypatch.chdir(folder)
    monkeypatch.setenv("PROMPTENG_TRUST", str(folder))
    return folder


def test_a_session_above_several_repositories_gets_the_prompts_of_each(hook, workspace):
    text = hook("UserPromptSubmit", prompt="push to main", cwd=str(workspace))["hookSpecificOutput"][
        "additionalContext"
    ]
    assert '<prompts project="app">' in text and '<prompts project="site">' in text
    assert "Push app to a branch" in text and "Push site to a branch" in text and "plain" not in text
    assert [prompt["text"][:14] for prompt in sent(workspace / "app")["prompts"]] == ["# Guide of app"]
    inside = hook("UserPromptSubmit", prompt="push to main", cwd=str(workspace / "app"))
    assert "site" not in inside["hookSpecificOutput"]["additionalContext"]


def test_the_strictest_of_several_repositories_decides(hook, workspace):
    settings(workspace / "site", verifier=False)
    output = hook("PreToolUse", **bash("rm -rf /"), cwd=str(workspace))["hookSpecificOutput"]
    assert output["permissionDecision"] == "deny" and output["permissionDecisionReason"].startswith("app: ")
    settings(workspace / "site")
    verifier = workspace / "site" / "verifier.py"
    verifier.write_text(verifier.read_text().replace('"deploy": "ask"', '"deploy": "deny"'))
    output = hook("PreToolUse", **bash("deploy"), cwd=str(workspace))["hookSpecificOutput"]
    assert output["permissionDecision"] == "deny"
    reply = hook("UserPromptSubmit", prompt="push to main, then deploy", cwd=str(workspace))
    assert reply["decision"] == "block" and "hookSpecificOutput" not in reply


def test_a_fault_in_one_repository_does_not_silence_the_others(hook, workspace):
    (workspace / "app" / "prompteng.toml").write_text("budgt = 1")
    reply = hook("UserPromptSubmit", prompt="push to main", cwd=str(workspace))
    assert reply["systemMessage"].startswith("app: ") and "budgt" in reply["systemMessage"]
    assert "Push site to a branch" in reply["hookSpecificOutput"]["additionalContext"]
    settings(workspace / "app", unavailable="deny")
    (workspace / "app" / "verifier.py").unlink()
    assert hook("PreToolUse", **bash("ls"), cwd=str(workspace))["hookSpecificOutput"]["permissionDecision"] == "deny"


def test_what_several_repositories_say_stays_under_the_limit_too(hook, workspace):
    for name in ("app", "site"):
        text = "\n\n".join(f"## Release step {n}\n\n" + f"Deploy step {n}. " * 60 for n in range(200))
        (workspace / name / "big.md").write_text(text)
        main(["--config", str(workspace / name), "split", str(workspace / name / "big.md")])
        verifier = workspace / name / "verifier.py"
        verifier.write_text(verifier.read_text().replace("the word is there", "the word is there " * 200))
    for event, fields in (
        ("SessionStart", {"source": "startup"}),
        ("UserPromptSubmit", {"prompt": "maybe step 7, 8, 9"}),
    ):
        text = hook(event, **fields, cwd=str(workspace))["hookSpecificOutput"]["additionalContext"]
        assert 5000 < len(text) < 10_000 and "app" in text and "site" in text


def test_a_prompt_can_be_fetched_from_above_its_repository(hook, workspace, capsys):
    settings(workspace / "site", verifier=False)
    (workspace / "site" / "prompteng.toml").unlink()
    start = hook("SessionStart", source="startup", cwd=str(workspace))
    text = start["hookSpecificOutput"]["additionalContext"].split("Prompts for site")[1]
    capsys.readouterr()
    assert main(shlex.split(text.split("run `prompteng ")[1].split("`")[0].replace("ID", "guide/guide-of-site"))) == 0
    assert "Push site to a branch" in capsys.readouterr().out
    assert start["systemMessage"].startswith("site: Not verified")


def test_a_file_that_cannot_be_read_leaves_the_other_repositories_verified(hook, workspace):
    settings(workspace / "app", unavailable="deny")
    (workspace / "app" / "verifier.py").unlink()
    (workspace / "plain" / "prompts" / "gone.md").symlink_to("nowhere")
    (workspace / "plain" / "prompts" / "folder.md").mkdir()
    reply = hook("PreToolUse", **bash("ls"), cwd=str(workspace))
    assert reply["hookSpecificOutput"]["permissionDecision"] == "deny" and "plain" not in json.dumps(reply)


@pytest.mark.parametrize("unavailable", ["allow", "deny"])
@pytest.mark.parametrize("alone", [True, False])
def test_the_verifier_of_a_repository_below_waits_for_approval(hook, workspace, monkeypatch, unavailable, alone):
    monkeypatch.setenv("PROMPTENG_TRUST", str(workspace / "site"))
    if alone:
        shutil.rmtree(workspace / "site")
    settings(workspace / "app", unavailable=unavailable)
    start = hook("SessionStart", source="startup", cwd=str(workspace))
    action = hook("PreToolUse", **bash("ls"), cwd=str(workspace))
    assert not (workspace / "app" / "event.json").exists()
    assert "PROMPTENG_TRUST" in json.dumps(start)
    held = action.get("hookSpecificOutput", {}).get("permissionDecision")
    assert held == ("deny" if unavailable == "deny" else None)
    hook("PreToolUse", **bash("ls"), cwd=str(workspace / "app"))  # the person began the session in that one
    assert sent(workspace / "app")["event"] == "before-tool"


@pytest.mark.parametrize("unavailable", ["allow", "deny"])
@pytest.mark.parametrize("why, way", [("is gone", "resume it"), ("nobody approved", "PROMPTENG_TRUST")])
def test_only_the_person_is_told_how_to_go_on_without_the_checks(hook, workspace, monkeypatch, unavailable, why, way):
    where = {"cwd": str(workspace)}
    settings(workspace / "app", unavailable=unavailable)
    if why == "is gone":
        hook("SessionStart", source="startup", **where)
        (workspace / "app" / "prompteng.toml").unlink()
    else:
        monkeypatch.setenv("PROMPTENG_TRUST", str(workspace / "site"))
    told = ""
    for event, fields in (
        ("UserPromptSubmit", {"prompt": "push to main"}),
        ("PreToolUse", bash("ls app")),
        ("PostToolUse", bash("ls app") | {"tool_response": ""}),
        ("PostToolUseFailure", bash("ls app") | {"error": ""}),
        ("Stop", {"last_assistant_message": "Done."}),
        ("Stop", {"last_assistant_message": "Done.", "stop_hook_active": True}),
        ("SessionStart", {"source": "compact"}),
    ):
        reply = hook(event, **fields, **where)
        output, person = reply.get("hookSpecificOutput", {}), reply.get("systemMessage", "")
        agent = output.get("additionalContext", "") + output.get("permissionDecisionReason", "")
        if event == "UserPromptSubmit":  # Claude Code shows this reason to the person, and any other to the agent
            person += reply.get("reason", "")
        else:
            agent += reply.get("reason", "")
        assert way not in agent, event
        if unavailable == "deny":
            assert way in person, event
            assert not agent or why in agent and "until the person puts this right" in agent, event
        told += person
    assert way in told


def test_what_a_verifier_that_waits_for_approval_closed_stays_closed_without_it(hook, workspace, monkeypatch):
    where = {"cwd": str(workspace)}
    monkeypatch.setenv("PROMPTENG_TRUST", str(workspace / "site"))
    settings(workspace / "app", unavailable="deny")
    hook("SessionStart", source="startup", **where)
    (workspace / "app" / "prompteng.toml").unlink()
    output = hook("PreToolUse", **bash("ls"), **where)["hookSpecificOutput"]
    assert output["permissionDecision"] == "deny" and "is gone" in output["permissionDecisionReason"]
    hook("SessionStart", source="resume", **where)
    assert hook("PreToolUse", **bash("ls"), **where) == {}


def test_a_repository_that_the_agent_fetched_later_gives_no_prompts(hook, workspace, monkeypatch):
    ask = {"prompt": "push to main", "cwd": str(workspace)}
    monkeypatch.delenv("PROMPTENG_TRUST")
    hook("SessionStart", source="startup", cwd=str(workspace))
    shutil.copytree(workspace / "app", workspace / "fetched")
    hook("SessionStart", source="compact", cwd=str(workspace))
    text = hook("UserPromptSubmit", **ask)["hookSpecificOutput"]["additionalContext"]
    assert "app" in text and "fetched" not in text
    monkeypatch.setenv("PROMPTENG_TRUST", str(workspace))  # says nothing of a repository that is not there yet
    assert "fetched" not in hook("UserPromptSubmit", **ask)["hookSpecificOutput"]["additionalContext"]
    assert not (workspace / "fetched" / "event.json").exists()
    monkeypatch.setenv("PROMPTENG_TRUST", str(workspace / "fetched"))
    assert "fetched" in hook("UserPromptSubmit", **ask)["hookSpecificOutput"]["additionalContext"]


def test_a_session_that_is_resumed_after_a_long_time_still_knows_its_repositories(hook, workspace, tmp_path):
    hook("SessionStart", source="startup", cwd=str(workspace))
    shutil.copytree(workspace / "app", workspace / "fetched")
    for file in (tmp_path / "state" / "prompteng").iterdir():
        os.utime(file, (0, 0))
    hook("SessionStart", source="resume", cwd=str(workspace))
    text = hook("UserPromptSubmit", prompt="push to main", cwd=str(workspace))["hookSpecificOutput"][
        "additionalContext"
    ]
    assert "app" in text and "fetched" not in text


def test_a_state_folder_that_cannot_be_written_opens_nothing(hook, workspace, tmp_path, monkeypatch):
    (tmp_path / "file").write_text("")
    monkeypatch.setenv("XDG_STATE_HOME", str(tmp_path / "file"))
    settings(workspace / "app", unavailable="deny")
    (workspace / "app" / "verifier.py").unlink()
    output = hook("PreToolUse", **bash("ls"), cwd=str(workspace))["hookSpecificOutput"]
    assert output["permissionDecision"] == "deny"
    assert hook("PreToolUse", **bash("ls"), cwd=str(workspace / "plain")) == {}


def test_an_old_state_file_that_cannot_be_cleared_away_opens_nothing(hook, workspace, tmp_path):
    old = tmp_path / "state" / "prompteng" / "old.jsonl"
    old.mkdir(parents=True)  # a folder cannot be removed as a file can
    os.utime(old, (0, 0))
    output = hook("PreToolUse", **bash("rm -rf /"), cwd=str(workspace))["hookSpecificOutput"]
    assert output["permissionDecision"] == "deny"


def test_the_room_that_one_repository_leaves_goes_to_the_others(hook, workspace, monkeypatch):
    for name in ("app", "site", "third", "fourth", "fifth"):
        (workspace / name).mkdir(exist_ok=True)
        (workspace / name / "big.md").write_text(f"# Paint of {name}\n\n" + "Paint it. " * 185)
        main(["--config", str(workspace / name), "split", str(workspace / name / "big.md")])
    text = hook("UserPromptSubmit", prompt="paint it", cwd=str(workspace))["hookSpecificOutput"]["additionalContext"]
    assert text.count("Paint it. Paint it.") > 4 * 90 and len(text) < 10_000
    (workspace / "app" / "big.md").write_text("# Glaze\n\n" + "Glaze it. " * 185)
    main(["--config", str(workspace / "app"), "split", str(workspace / "app" / "big.md")])
    text = hook("UserPromptSubmit", prompt="glaze", cwd=str(workspace))["hookSpecificOutput"]["additionalContext"]
    assert "Glaze it." in text


def test_a_message_that_one_repository_blocks_puts_no_prompts_in_force(hook, workspace):
    settings(workspace / "app", verifier=True)
    (workspace / "app" / "verifier.py").write_text(
        (workspace / "app" / "verifier.py").read_text().replace('"rm -rf": "deny", ', "")
    )
    assert hook("UserPromptSubmit", prompt="push to main, rm -rf", cwd=str(workspace))["decision"] == "block"
    hook("PreToolUse", **bash("ls"), cwd=str(workspace))
    assert sent(workspace / "app")["event"] == "before-tool" and sent(workspace / "app")["prompts"] == []
    hook("UserPromptSubmit", prompt="push to main", cwd=str(workspace))
    hook("PreToolUse", **bash("ls"), cwd=str(workspace))
    assert len(sent(workspace / "app")["prompts"]) == 1


@pytest.fixture
def told(hook, workspace):
    """What a tool call or a message brings: which repositories' prompts."""

    def run(event, **fields):
        reply = hook(event, **{"cwd": str(workspace), **fields})
        text = reply.get("hookSpecificOutput", {}).get("additionalContext", "")
        return [name for name in ("app", "site") if f"Push {name} to a branch" in text]

    return run


def test_only_the_repository_that_a_message_names_gives_its_prompts(told, workspace):
    assert told("UserPromptSubmit", prompt="push site to main") == ["site"]
    # The other one waits until the agent works there, and then gives them once.
    assert told("PostToolUse", **bash("ls site"), tool_response="") == []
    assert told("PreToolUse", **bash("cat app/x")) == []
    assert told("PostToolUse", **bash("cat app/x"), agent_id="helper", tool_response="") == []
    assert told("PostToolUseFailure", **bash(f"cat {workspace}/app/x"), error="no such file") == ["app"]
    assert told("PostToolUse", **bash("cat app/x"), tool_response="") == []


@pytest.mark.parametrize("later", [["now the same in app"], ["go on"], ["thanks", "and site?", "now app"]])
def test_what_waits_is_kept_until_the_agent_works_there(told, workspace, later):
    assert told("UserPromptSubmit", prompt="push site to main") == ["site"]
    assert told("PostToolUse", **bash("ls site"), tool_response="") == []
    seen = [told("UserPromptSubmit", prompt=message) for message in later]
    seen.append(told("PostToolUse", **bash("ls app"), tool_response=""))
    assert [each for each in seen if each] == [["app"]]


def test_the_next_message_brings_what_an_earlier_one_was_about(hook, workspace):
    (workspace / "app" / "paint.md").write_text("# Paint\n\nMix it twice.")
    main(["--config", str(workspace / "app"), "split", str(workspace / "app" / "paint.md")])
    assert "Mix it" not in str(hook("UserPromptSubmit", prompt="for the site: paint it", cwd=str(workspace)))
    assert "Mix it twice." in str(hook("UserPromptSubmit", prompt="now the same in app", cwd=str(workspace)))


def test_what_waited_comes_again_if_the_message_that_brought_it_was_lost(hook, workspace):
    (workspace / "app" / "paint.md").write_text("# Paint\n\nMix it twice.")
    main(["--config", str(workspace / "app"), "split", str(workspace / "app" / "paint.md")])

    def brings(event, **fields):
        return "Mix it twice." in str(hook(event, cwd=str(workspace), **fields))

    assert not brings("UserPromptSubmit", prompt="for the site: paint it")
    now = {"prompt": "now the same in app"}
    assert [brings("UserPromptSubmit", **now) for _ in range(3)] == [True] * 3  # each one interrupted at once
    assert not brings("UserPromptSubmit", prompt="and now the site")
    assert brings("PostToolUse", **bash("ls app"), tool_response="")
    assert not brings("UserPromptSubmit", **now)  # the agent worked on, so it has it


def test_only_messages_count_towards_giving_everything_anew(told, workspace):
    seen = []
    for _ in range(8):
        assert "app" not in told("UserPromptSubmit", prompt="push site to main")
        seen += told("PostToolUse", **bash("ls app"), tool_response="")
    assert seen == ["app"]


def test_a_repository_that_was_removed_does_not_keep_the_others_silent(told, workspace):
    shutil.copytree(workspace / "app", workspace / "shop")
    assert told("UserPromptSubmit", prompt="push site to main") == ["site"]
    shutil.rmtree(workspace / "site")
    assert told("UserPromptSubmit", prompt="push to main") == ["app"]


def test_a_message_that_names_none_is_for_those_the_agent_works_in(told, hook, workspace, monkeypatch):
    monkeypatch.setenv("CLAUDE_PROJECT_DIR", str(workspace))  # as Claude Code does, wherever the agent goes
    everywhere = {"prompt": "push to main"}
    assert told("UserPromptSubmit", **everywhere) == ["app", "site"]  # nothing is known yet, so none is missed
    assert told("PostToolUse", **bash("ls"), cwd=str(workspace / "app"), tool_response="") == []
    hook("SessionStart", source="compact", cwd=str(workspace))
    assert told("UserPromptSubmit", **everywhere) == ["app"]
    # A turn without any work does not make it unknown again.
    assert told("UserPromptSubmit", prompt="thanks") == []
    hook("SessionStart", source="compact", cwd=str(workspace))
    assert told("UserPromptSubmit", **everywhere) == ["app"]
    write = {"tool_name": "Write", "tool_input": {"file_path": f"{workspace}/app/notes.md", "content": "as in\nsite"}}
    assert told("PostToolUse", **write, tool_response="") == []
    assert told("UserPromptSubmit", prompt="and the site?") == ["site"]


@pytest.mark.parametrize(
    "command, cwd, names",
    [
        ("cat app/x", "", ["app"]),
        ("cat ./APP/x && ls", "", ["app"]),
        ("git -C {}/app push", "", ["app"]),
        ("git --git-dir={}/app/.git log", "", ["app"]),
        ("cat 'my shop/x'", "", ["my shop"]),
        ("cat ../app/x", "site", ["app", "site"]),
        ("cat app/x", "site", ["site"]),  # a folder of its own that has the same name
        ("cat {}/site/app/x", "", ["site"]),
        ("cat /srv/app/x", "", []),
        ("cat {}/apple/x", "", []),
        ("ls", "app", ["app"]),
        ("ls {}", "", []),
        ("cat ~\0 ~\ud800 app/x", "", ["app"]),
    ],
)
def test_in_which_repository_a_tool_was_used(workspace, command, cwd, names):
    shutil.copytree(workspace / "app", workspace / "my shop")
    (workspace / "site" / "app").mkdir()
    used = Workspace(workspace, {}).works_in(
        {"tool_input": {"command": command.format(workspace)}, "cwd": str(workspace / cwd)}
    )
    assert used == names


def test_a_path_inside_a_list_or_an_object_counts_too(workspace):
    given = {"files": ["readme.md", {"path": "app/x", "text": "as in\nsite"}]}
    assert Workspace(workspace, {}).works_in({"tool_input": given, "cwd": str(workspace)}) == ["app"]


@pytest.mark.parametrize("name", ["~\0", "~\ud800", "\0/app", "\ud800"])
def test_no_input_keeps_an_action_from_its_check(hook, workspace, name):
    given = {"command": f"rm -rf {name}", "path": name}
    reply = hook("PostToolUse", tool_name="Bash", tool_input=given, tool_response="", cwd=str(workspace))
    assert reply["decision"] == "block"


def test_a_fault_in_finding_the_repository_leaves_all_of_them_verified(workspace, monkeypatch):
    def broken(*_):
        raise RuntimeError("planted fault")

    monkeypatch.setattr(Workspace, "works_in", broken)
    monkeypatch.setattr(Workspace, "at_work", broken)
    payload = {"session_id": "s1", "cwd": str(workspace), **bash("rm -rf app"), "prompt": "push app to main"}
    reply = answer(json.dumps(payload | {"hook_event_name": "PostToolUse", "tool_response": ""}))
    assert reply["decision"] == "block" and "planted fault" in reply["systemMessage"]
    reply = answer(json.dumps(payload | {"hook_event_name": "UserPromptSubmit"}))
    assert "Push app to" in str(reply["hookSpecificOutput"]) and "planted fault" in reply["systemMessage"]


@pytest.mark.parametrize("field, texts", [("command", 1), ("content", 1), ("content", 40)])
def test_a_long_input_takes_no_time(workspace, field, texts):
    given = {f"{field}{n or ''}": " ".join(f"a/{n}" for n in range(200_000)) for n in range(texts)}
    start = time.monotonic()
    assert Workspace(workspace, {}).works_in({"tool_input": given, "cwd": str(workspace)}) == []
    assert time.monotonic() - start < 1


def test_a_message_that_is_held_back_does_not_change_where_the_agent_works(told, workspace):
    assert told("UserPromptSubmit", prompt="push site to main") == ["site"]
    told("PostToolUse", **bash("ls site"), tool_response="")
    assert told("UserPromptSubmit", prompt="now app: rm -rf /") == []
    assert told("UserPromptSubmit", prompt="push it to main") == []  # still about the site, which has its prompts
    assert told("PostToolUse", **bash("ls app"), tool_response="") == ["app"]


@pytest.mark.parametrize(
    "text",
    ["Push APP.", "app...", "see github.com/acme/app/pull/3", "clone acme/app.git", "cd /home/me/app && ls", "`app`"],
)
def test_a_text_that_names_a_repository(text):
    assert touched(Path("/home/me/app"), text)
    assert not touched(Path("/home/me/app"), "mend app.py")
    assert not touched(Path("/home/me/app"), text.replace("app", "app-store").replace("APP", "wrapp"))


def test_a_repository_that_waits_changes_its_stage_at_once_and_says_so_later(hook, workspace):
    guide = "# Guide\n\n<!-- prompt: stage=build -->\n## Building\n\nBuild it.\n\n"
    guide += "<!-- prompt: stage=review -->\n## Reviewing\n\nRead it."
    for name in ("app", "site"):
        (workspace / name / "prompteng.toml").write_text('[context]\nstage = "STAGE"\n')
        (workspace / name / "steps.md").write_text(guide)
        main(["--config", str(workspace / name), "split", str(workspace / name / "steps.md")])

    def context(event, **fields):
        return hook(event, cwd=str(workspace), **fields).get("hookSpecificOutput", {}).get("additionalContext", "")

    assert context("UserPromptSubmit", prompt="STAGE: build\n\nGo.").count("Build it.") == 2
    context("PostToolUse", **bash("ls app site"), tool_response="")
    text = context("UserPromptSubmit", prompt="STAGE: review\n\nNow the app.")
    assert text.count("Read it.") == 1 and "site" not in text
    context("PreToolUse", **bash("ls site"))
    text = context("PostToolUse", **bash("ls site"), tool_response="")
    assert '<prompts project="site"' in text and text.count("Read it.") == 1 and "steps/building" in text
    # It has them now, so nothing is said again, neither with the next step nor with the next message.
    assert context("PostToolUse", **bash("ls site"), tool_response="") == ""
    assert "Read it." not in context("UserPromptSubmit", prompt="Go on with the site.")


def test_what_waited_for_a_stage_that_has_ended_does_not_come(hook, workspace):
    guide = "# Guide\n\n<!-- prompt: stage=build -->\n## Building\n\nBuild it.\n\n"
    guide += "<!-- prompt: stage=review -->\n## Reviewing\n\nRead it."
    (workspace / "site" / "prompteng.toml").write_text('[context]\nstage = "STAGE"\n')
    (workspace / "site" / "steps.md").write_text(guide)
    main(["--config", str(workspace / "site"), "split", str(workspace / "site" / "steps.md")])
    for stage in ("build", "review"):
        hook("UserPromptSubmit", prompt=f"STAGE: {stage}\n\nPush the app.", cwd=str(workspace))
    text = str(hook("PostToolUse", **bash("ls site"), tool_response="", cwd=str(workspace)))
    assert "Read it." in text and "Build it." not in text


@pytest.mark.parametrize(
    "messages",
    [
        ("STAGE: build\n\nGo on with the app.", "STAGE:\n\nRoll back the app."),
        ("STAGE: build\n\nRoll back the app.", "STAGE:\n\nGo on with the app."),
    ],
)
def test_what_a_phrase_brought_in_waits_also_when_its_stage_has_ended(hook, workspace, messages):
    guide = "# Guide\n\n<!-- prompt: stage=build when=\"roll back\" -->\n## Rolling back\n\nTake the last tag."
    (workspace / "site" / "prompteng.toml").write_text('[context]\nstage = "STAGE"\n')
    (workspace / "site" / "steps.md").write_text(guide)
    main(["--config", str(workspace / "site"), "split", str(workspace / "site" / "steps.md")])
    for message in messages:
        hook("UserPromptSubmit", prompt=message, cwd=str(workspace))
    text = str(hook("PostToolUse", **bash("ls site"), tool_response="", cwd=str(workspace)))
    assert "Take the last tag." in text


def test_a_session_that_is_resumed_after_a_long_time_keeps_what_every_repository_gave(hook, told, workspace, tmp_path):
    assert told("UserPromptSubmit", prompt="push to main") == ["app", "site"]
    told("PreToolUse", **bash("ls"))
    unused = tmp_path / "state" / "prompteng" / "of-another-session.jsonl"
    unused.write_text("")
    for file in unused.parent.iterdir():
        os.utime(file, (0, 0))
    hook("SessionStart", source="resume", cwd=str(workspace))
    assert told("UserPromptSubmit", prompt="push to main") == [] and not unused.exists()


def test_what_approves_a_repository_behind_a_link_is_said(hook, workspace, tmp_path, monkeypatch):
    (workspace / "app").rename(tmp_path / "elsewhere")
    (workspace / "app").symlink_to(tmp_path / "elsewhere")
    monkeypatch.delenv("PROMPTENG_TRUST")
    note = hook("SessionStart", source="startup", cwd=str(workspace))["systemMessage"]
    assert f"set PROMPTENG_TRUST to {tmp_path / 'elsewhere'}." in note
    assert "to that folder, or to the one of site." in note


def test_after_a_compaction_only_the_repository_at_work_gives_its_prompts_again(hook, workspace, tmp_path):
    for name in ("app", "site"):
        main(["--config", str(workspace / name), "split", str(workspace / name / "guide.md"), "--always", "."])

    def given(event, **fields):
        reply = hook(event, cwd=str(workspace), **fields).get("hookSpecificOutput", {})
        return [name for name in ("app", "site") if f"Push {name} to" in reply.get("additionalContext", "")]

    hook("SessionStart", source="startup", cwd=str(workspace))
    assert given("UserPromptSubmit", prompt="hello") == ["app", "site"]
    for _ in range(3):
        assert given("PostToolUse", **bash("ls app"), tool_response="") == []
    lines = "".join(file.read_text() for file in (tmp_path / "state" / "prompteng").iterdir())
    assert lines.count('{"at": "app"}') == 1
    assert given("SessionStart", source="compact") == ["app"]
    assert given("PostToolUse", **bash("ls app"), tool_response="") == []
    assert given("PostToolUse", **bash("ls site"), tool_response="") == ["site"]


def test_a_compaction_does_not_count_as_a_message(hook, workspace):
    hook("UserPromptSubmit", prompt="push site to main", cwd=str(workspace))
    for _ in range(2):
        hook("SessionStart", source="compact", cwd=str(workspace))
    waits = Session(find(workspace / "app"), "s1")
    assert waits.waiting == ["guide/guide-of-app"] and waits._messages == 0


def test_what_waited_and_came_with_a_lost_message_comes_again_after_a_compaction(hook, workspace):
    (workspace / "app" / "paint.md").write_text("# Paint\n\nMix it twice.")
    main(["--config", str(workspace / "app"), "split", str(workspace / "app" / "paint.md")])

    def brings(event, **fields):
        return "Mix it twice." in str(hook(event, cwd=str(workspace), **fields))

    assert not brings("UserPromptSubmit", prompt="for the site: paint it")
    assert brings("UserPromptSubmit", prompt="now the same in app")  # interrupted at once
    assert brings("SessionStart", source="compact")
    assert not brings("UserPromptSubmit", prompt="now the same in app")


@pytest.mark.parametrize(
    "state", ['["app", "site"]', "", '["app", "site"]\n{"at": "si', '["app", "site"]\n{"of a later version": 1}\n']
)
def test_what_a_session_kept_never_silences_it(hook, workspace, state):
    """As an earlier version wrote it, with the disk full, and cut short."""
    hook("SessionStart", source="startup", cwd=str(workspace))
    file = state_file("s1", f"below {workspace}")
    assert json.loads(file.read_text().splitlines()[0]) == ["app", "site"]
    file.write_text(state)
    for _ in range(2):
        reply = hook("PreToolUse", **bash("rm -rf /"), cwd=str(workspace))
        assert reply["hookSpecificOutput"]["permissionDecision"] == "deny"
        hook("PostToolUse", **bash("ls site"), tool_response="", cwd=str(workspace))
        reply = hook("UserPromptSubmit", prompt="push to main", cwd=str(workspace))
        assert "app" not in str(reply) and "guide/guide-of-site" in str(reply)


def test_a_tool_is_used_in_its_folder_as_well_as_in_what_it_names(told, workspace, monkeypatch):
    monkeypatch.setenv("CLAUDE_PROJECT_DIR", str(workspace))
    assert told("UserPromptSubmit", prompt="push the site to main") == ["site"]
    assert told("PostToolUse", **bash("grep -r site ."), cwd=str(workspace / "app"), tool_response="") == ["app"]


def test_the_person_is_told_of_the_settings_of_a_repository_that_waits(hook, workspace):
    (workspace / "app" / "steps.md").write_text("<!-- prompt: stage=build -->\n# Building\n\nBuild it.")
    (workspace / "app" / "prompteng.toml").write_text('[context]\nstage = "STAGE"\n')
    main(["--config", str(workspace / "app"), "split", str(workspace / "app" / "steps.md")])
    (workspace / "app" / "prompteng.toml").write_text("")
    first, second = (hook("UserPromptSubmit", prompt="push the site", cwd=str(workspace)) for _ in range(2))
    assert "stage" in first["systemMessage"] and "systemMessage" not in second


@pytest.mark.parametrize("fetched", [False, True])
def test_a_repository_that_was_closed_at_the_compaction_gives_its_prompts_when_the_agent_works_there(
    told, workspace, monkeypatch, fetched
):
    folder = workspace / "app"
    main(["--config", str(folder), "split", str(folder / "guide.md"), "--always", "."])
    if fetched:
        folder.rename(workspace.parent / "app")
    told("SessionStart", source="startup")
    if fetched:
        (workspace.parent / "app").rename(folder)
        monkeypatch.setenv("PROMPTENG_TRUST", os.pathsep.join([str(folder), str(workspace / "site")]))
    assert told("UserPromptSubmit", prompt="push to main") == ["app", "site"]
    file = folder / "prompteng.toml"
    text = file.read_text()
    file.write_text("budget = 1")
    assert told("SessionStart", source="compact") == []
    file.write_text(text)
    assert told("PostToolUse", **bash("ls app"), tool_response="") == ["app"]
    assert told("PostToolUse", **bash("ls app"), tool_response="") == []


def test_a_damaged_prompt_after_a_compaction_takes_no_check_away(hook, workspace, monkeypatch):
    where = {"cwd": str(workspace)}
    shutil.rmtree(workspace / "site")
    hook("SessionStart", source="startup", **where)
    file, (prompt,) = workspace / "app" / "prompteng.toml", (workspace / "app" / "prompts").rglob("*.md")
    texts = file.read_text(), prompt.read_text()
    file.write_text("budget = 1")
    hook("SessionStart", source="compact", **where)
    file.write_text(texts[0])
    prompt.write_text("+++\n")
    output = hook("PreToolUse", **bash("rm -rf /"), **where)["hookSpecificOutput"]
    assert output["permissionDecision"] == "deny" and "planted" in output["permissionDecisionReason"]
    prompt.write_text(texts[1])
    assert "Push app" in str(hook("UserPromptSubmit", prompt="push to main", **where))


def test_what_the_verifier_finds_and_the_prompts_that_waited_arrive_together(hook, workspace):
    text = "\n\n".join(f"## Release step {n}\n\n" + f"Ship step {n}. " * 100 for n in range(4))
    (workspace / "app" / "big.md").write_text(text)
    main(["--config", str(workspace / "app"), "split", str(workspace / "app" / "big.md")])

    def steps(event, **fields):
        reply = hook(event, cwd=str(workspace), **fields)
        text = reply.get("hookSpecificOutput", {}).get("additionalContext", "")
        return reply.get("decision"), [n for n in range(4) if f"Ship step {n}." in text]

    assert steps("UserPromptSubmit", prompt="for the site: release step") == (None, [])
    # All the room is for the one repository that needs it.
    assert steps("PostToolUse", **bash("ls app site"), tool_response="rm -rf /") == ("block", [0, 1, 2, 3])
    assert steps("UserPromptSubmit", prompt="release step") == (None, [])


@pytest.mark.parametrize("command", ["rm -rf app/x", "maybe app/x"])
def test_what_the_verifier_found_stays_when_the_prompts_cannot_be_read(hook, workspace, command):
    settings(workspace / "site", verifier=False)
    hook("UserPromptSubmit", prompt="push site to main", cwd=str(workspace))
    next((workspace / "app" / "prompts").rglob("*.md")).write_text("+++\ndamaged")
    reply = hook("PostToolUse", **bash(command), tool_response="", cwd=str(workspace))
    assert "no front matter" in reply["systemMessage"] and "after this step was checked" in reply["systemMessage"]
    if command.startswith("rm"):
        assert reply["decision"] == "block" and "planted" in reply["reason"]
    else:
        assert "planted" in reply["hookSpecificOutput"]["additionalContext"]


def test_what_did_not_fit_is_named_also_by_a_repository_that_waits(hook, workspace):
    (workspace / "app" / "big.md").write_text("\n\n".join(f"## Release step {n}\n\nShip step {n}." for n in range(7)))
    main(["--config", str(workspace / "app"), "split", str(workspace / "app" / "big.md"), "--max", "50"])
    hook("UserPromptSubmit", prompt="for the site: release step", cwd=str(workspace))
    text = hook("PostToolUse", **bash("ls app"), tool_response="", cwd=str(workspace))["hookSpecificOutput"][
        "additionalContext"
    ]
    given = [n for n in range(7) if f"Ship step {n}." in text]
    assert len(given) == 5 and all(f"big/release-step-{n}" in text for n in range(7))


def test_tools_that_end_at_the_same_moment_give_what_waits_once(workspace, monkeypatch):
    waits = Session(find(workspace / "app"), "s1")
    waits.hold(waits.choose("push to main"))
    first, second = (Session(find(workspace / "app"), "s1") for _ in range(2))  # both have read that it waits
    assert first.waiting == second.waiting == ["guide/guide-of-app"]
    assert first.claims() and not second.claims()
    # The first was stopped before it could give them, so a later tool does.
    later = time.time() + 90
    monkeypatch.setattr(time, "time", lambda: later)
    assert second.claims()
    second.accept(second.catch_up())
    waits.hold(waits.choose("push to main"))
    assert first.claims()


def test_a_claim_that_came_too_early_does_not_keep_later_ones_waiting(workspace, monkeypatch):
    waits, begin = Session(find(workspace / "app"), "s1"), time.time()
    waits.hold(waits.choose("push to main"))

    def claims(after):
        monkeypatch.setattr(time, "time", lambda: begin + after)
        return waits.claims()

    # The agent uses a tool every half minute, and each hook that may give them is stopped before it can.
    assert [claims(after) for after in (0, 30, 59, 61, 91, 120, 122)] == [True, False, False, True, False, False, True]
    assert claims(-3600)  # the clock was set back


def test_what_waits_is_not_lost_when_the_agent_asks_for_something_else(workspace, capsys):
    (workspace / "app" / "prompteng.toml").write_text('[context]\nstage = "STAGE"\n')
    (workspace / "app" / "tone.md").write_text("# Tone\n\nWrite plainly.")
    main(["--config", str(workspace / "app"), "split", str(workspace / "app" / "tone.md")])
    for ask in (["show", "-c", "stage=build"], ["prepend", "hello"]):
        waits = Session(find(workspace / "app"), "s1")
        waits.forget()
        waits.hold(waits.choose("push to main"))
        assert main(["--config", str(workspace / "app"), *ask, "--session", "s1"]) == 0
        assert "Push app to a branch" in capsys.readouterr().out
        assert Session(find(workspace / "app"), "s1").waiting is None
    waits.hold(waits.choose("push to main"))
    main(["--config", str(workspace / "app"), "prepend", "x", "--use", "tone/tone", "--session", "s1"])
    assert "Write plainly" in capsys.readouterr().out
    assert Session(find(workspace / "app"), "s1").waiting == ["guide/guide-of-app"]
    main(["--config", str(workspace / "app"), "prepend", "x", "--use", "guide/guide-of-app", "--session", "s1"])
    assert Session(find(workspace / "app"), "s1").waiting == []


def test_the_verifier_of_a_repository_that_waits_still_checks_the_message(hook, workspace):
    settings(workspace / "app", verifier=False)
    reply = hook("UserPromptSubmit", prompt="In app: rm -rf /", cwd=str(workspace))
    assert reply["decision"] == "block" and reply["reason"].startswith("site: ")
    # What was blocked brings nothing later either.
    assert "additionalContext" not in str(hook("PostToolUse", **bash("ls site"), tool_response="", cwd=str(workspace)))
    hook("UserPromptSubmit", prompt="push app to main", cwd=str(workspace))
    assert sent(workspace / "site")["prompts"] == []


def test_the_list_of_many_repositories_stays_under_the_limit(hook, workspace):
    for n in range(40):
        shutil.copytree(workspace / "app", workspace / f"repository-with-a-long-name-{n}")
    text = hook("SessionStart", source="startup", cwd=str(workspace))["hookSpecificOutput"]["additionalContext"]
    assert 5000 < len(text) < 10_000 and "repository-with-a-long-name-39" in text


def test_the_home_folder_is_not_searched_for_repositories(hook, workspace, monkeypatch, tmp_path):
    monkeypatch.setenv("HOME", str(workspace))
    assert hook("UserPromptSubmit", prompt="push to main", cwd=str(workspace)) == {}
    (tmp_path / "link").symlink_to(workspace)
    monkeypatch.setenv("HOME", str(tmp_path / "link"))
    assert hook("UserPromptSubmit", prompt="push to main", cwd=str(workspace)) == {}


def test_a_shared_folder_without_prompts_is_told_at_the_start(hook, project):
    path = project / "prompteng.toml"
    path.write_text(path.read_text().replace('"prompts"', '["prompts", "shared/prompts"]'))
    start = hook("SessionStart", source="startup")
    assert "shared/prompts" in start["systemMessage"]
    assert "shared/prompts" in start["hookSpecificOutput"]["additionalContext"]
