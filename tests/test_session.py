import json

import pytest
from conftest import sent, settings

from prompteng.cli import main
from prompteng.config import ConfigError, find
from prompteng.session import Session


@pytest.fixture
def session(project):
    main(["split", "handbook.md", "--max", "400"])
    return Session(find(project), "s1")


def test_each_of_the_four_checks_reaches_the_verifier_with_the_prompts_in_force(project, session):
    session.before_response("push this fix to main")
    event = sent(project)
    assert (event["event"], event["role"], event["text"]) == ("message", "user", "push this fix to main")
    branches = event["prompts"][0]
    assert (branches["id"], branches["source"], branches["lines"]) == ("handbook/branches", "handbook.md", [12, 12])
    assert "never force-push" in branches["text"]

    session.before_action("Bash", {"command": "git push"})
    assert sent(project)["event"] == "before-tool"
    assert sent(project)["tool"] == {"name": "Bash", "input": {"command": "git push"}}

    session.after_action("Bash", {"command": "git push"}, "rejected", failed=True)
    assert sent(project)["event"] == "after-tool"
    assert (sent(project)["tool"]["output"], sent(project)["tool"]["failed"]) == ("rejected", True)

    session.after_response("Pushed.")
    event = sent(project)
    assert (event["event"], event["role"], event["text"]) == ("turn-end", "agent", "Pushed.")
    assert event["prompts"] == [branches]
    assert (event["session"], type(event["time_ns"])) == ("s1", int)


@pytest.mark.parametrize("words, action", [("rm -rf /", "deny"), ("deploy", "ask"), ("maybe", "warn"), ("ls", "allow")])
def test_the_decision_comes_back_as_the_verifier_gave_it(session, words, action):
    for decision in (
        session.before_response(words)[1],
        session.before_action("Bash", {"command": words}),
        session.after_action("Bash", {}, words),
        session.after_response(words),
    ):
        assert (decision.action, decision.verified) == (action, True)
        assert bool(decision.findings) == (action != "allow")


def test_with_no_verifier_nothing_is_called_verified(project, session):
    settings(project, verifier=False)
    decision = Session(find(project), "s1").after_response("rm -rf /")
    assert (decision.action, decision.verified) == ("allow", False)
    assert "no verifier is configured" in decision.note


@pytest.mark.parametrize("fault", ["crash", "sleep", "babble"])
@pytest.mark.parametrize("unavailable", ["allow", "deny"])
def test_a_verifier_that_fails_is_reported_and_counts_as_the_settings_say(project, session, fault, unavailable):
    settings(project, unavailable=unavailable, timeout=0.3)
    decision = Session(find(project), "s1").after_response(fault)
    assert (decision.action, decision.verified) == (unavailable, False)
    assert decision.note.startswith("Not verified: ")


def test_after_three_failures_in_a_row_it_stands_down_and_never_hides_it(project, session):
    notes = [Session(find(project), "s1").after_response("crash").note for _ in range(5)]
    assert ["not asked again" in note for note in notes] == [False, False, False, True, True]
    assert "planted crash" in notes[0]
    assert "planted crash" in Session(find(project), "another").after_response("crash").note
    session.restart()
    assert Session(find(project), "s1").after_response("fine").verified


def test_failures_far_apart_do_not_add_up(project, session):
    for _ in range(4):
        Session(find(project), "s1").after_response("crash")
        assert Session(find(project), "s1").after_response("fine").verified


@pytest.mark.parametrize("findings", ["null", '["text"]', '"text"'])
@pytest.mark.parametrize("code", [0, 1])
def test_a_step_the_verifier_holds_stays_held_whatever_else_is_wrong(project, session, findings, code):
    for word, verified in (("deny", True), ("ask", True), ("allow", False)):
        answer = f'{{"decision": "{word}", "findings": {findings}}}'
        (project / "verifier.py").write_text(f"print({answer!r}); raise SystemExit({code})")
        decision = Session(find(project), "s1").after_response("x")
        assert (decision.action, decision.verified) == (word, verified)


def test_a_denied_message_puts_nothing_in_force(project, session):
    session.before_response("push to main and rm -rf the rest")
    assert sent(project)["prompts"] and not session.in_force


def test_when_it_must_be_verified_it_never_stands_down(project, session):
    settings(project, unavailable="deny")
    assert [Session(find(project), "s1").after_response("crash").action for _ in range(5)] == ["deny"] * 5


def test_the_message_itself_is_not_stored(project, session, tmp_path):
    session.before_response("push my secret to main")
    stored = "".join(path.read_text() for path in (tmp_path / "state").rglob("*.json"))
    assert "handbook/branches" in stored and "secret" not in stored
    session.forget()
    assert not list((tmp_path / "state").rglob("*.json"))


@pytest.mark.parametrize(
    "text",
    [
        "libary = 'x'",
        "budget = 10",
        "budget = '9000'",
        "[verifier]\ncommand = 'verify'",
        "[verifier]\ncommand = ['v']\nunavailable = 'maybe'",
        "[verifier]\nunavailable = 'deny'",
        "[verifier]\ntime = 2",
        "not toml",
    ],
)
def test_a_wrong_setting_is_refused(project, text):
    (project / "prompteng.toml").write_text(text)
    with pytest.raises(ConfigError):
        find(project)


def test_the_command_line_remembers_the_session(project, session, capsys, monkeypatch):
    import io

    capsys.readouterr()
    assert main(["prepend", "push this fix to main", "--session", "cli", "--json"]) == 0
    answer = json.loads(capsys.readouterr().out)
    assert answer["prompts"][0]["id"] == "handbook/branches" and answer["verified"]
    assert answer["text"].startswith("<prompts>") and answer["text"].endswith("\n\npush this fix to main")

    action = json.dumps({"tool": "Bash", "input": {"command": "rm -rf /"}})
    monkeypatch.setattr("sys.stdin", io.StringIO(action))
    assert main(["verify", "before-action", "--session", "cli"]) == 1
    assert json.loads(capsys.readouterr().out)["decision"] == "deny"
    assert [prompt["id"] for prompt in sent(project)["prompts"]] == ["handbook/branches"]

    assert main(["prepend", "--use", "handbook/tone", "--use", "handbook/tests", "hello", "--json"]) == 0
    named = json.loads(capsys.readouterr().out)
    assert [prompt["id"] for prompt in named["prompts"]] == ["handbook/tone", "handbook/tests"]
    assert named["text"].endswith("\n\nhello")

    assert main(["prepend", "rm -rf the build"]) == 1
    captured = capsys.readouterr()
    assert captured.out == "" and "planted" in captured.err
