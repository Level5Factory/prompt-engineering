import json
import os
import shutil

import pytest
from conftest import sent, settings

from prompteng.cli import main
from prompteng.config import ConfigError, find
from prompteng.library import LibraryError, Prompt, load
from prompteng.session import Session, clear_unused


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


@pytest.mark.parametrize(
    "more",
    [
        "; sys.stdout.flush(); time.sleep(5)",
        "; sys.stdout.flush(); sys.stdout.buffer.write(bytes([255]))",
        "; sys.stderr.buffer.write(bytes([255]))",
        "; sys.stderr.buffer.write(bytes([255])); sys.exit(1)",
        "; print('and a line of its log')",
        "; print({'its': 'log'}, '{', chr(123))",
    ],
)
def test_what_goes_wrong_after_a_denial_does_not_undo_it(project, session, more):
    settings(project, timeout=1)
    for action in ("deny", "allow"):
        answer = json.dumps({"decision": action, "findings": [{"rule": "planted"}]})
        before = "print('a line of {its} log'); " if "log" in more else ""
        (project / "verifier.py").write_text(f"import sys, time; {before}print({answer!r}){more}")
        decision = Session(find(project), "s1").after_response("x")
        # An answer that is not whole is no pass, but the noise of another channel does not count.
        whole = action == "deny" or "stderr" in more and "exit" not in more
        assert (decision.action, decision.verified) == (action, whole)


def test_the_strictest_of_several_answers_holds(project, session):
    for said, action in ((("ask", "deny"), "deny"), (("allow", "ask"), "ask"), (("deny", "allow"), "deny")):
        lines = "; ".join(f"print({json.dumps({'decision': each})!r})" for each in said)
        (project / "verifier.py").write_text(lines)
        assert Session(find(project), "s1").after_response("x").action == action


def test_a_failure_that_ends_late_does_not_undo_an_answer(project, session):
    for _ in range(2):
        Session(find(project), "s1").after_response("crash")
    late = Session(find(project), "s1")
    Session(find(project), "s1").after_response("fine")
    late.after_response("crash")
    assert Session(find(project), "s1").failures == 1


def test_a_line_that_was_cut_short_takes_no_other_with_it(project, session, tmp_path):
    file = next((tmp_path / "state" / "prompteng").iterdir(), None) if (tmp_path / "state").exists() else None
    assert file is None
    session.before_response("push this fix to main")
    file = next((tmp_path / "state" / "prompteng").iterdir())
    with file.open("a") as state:
        state.write('{"id": "handbook/bran')
    Session(find(project), "s1").give(prompt for prompt in load(project / "prompts") if prompt.topic == "Tone")
    assert [entry["title"].split(" > ")[-1] for entry in Session(find(project), "s1").in_force][-1] == "Tone"


def test_a_session_of_an_earlier_version_goes_on(project, session, tmp_path):
    session.before_response("push this fix to main")
    file = next((tmp_path / "state" / "prompteng").iterdir())
    file.write_text(file.read_text() + '{"messages": 3}\n{"of a later version": 1}\n')
    assert "handbook/branches" in [entry["id"] for entry in Session(find(project), "s1").in_force]


@pytest.mark.parametrize("fault", ["crash", "sleep", "babble"])
@pytest.mark.parametrize("unavailable", ["allow", "deny"])
def test_a_verifier_that_fails_is_reported_and_counts_as_the_settings_say(project, session, fault, unavailable):
    settings(project, unavailable=unavailable, timeout=0.3)
    decision = Session(find(project), "s1").after_response(fault)
    assert (decision.action, decision.verified) == (unavailable, False)
    assert decision.note.startswith("Not verified: ")


SECRETS = {"SOME_API_KEY": "abc-123-def", "DATABASE_URL": "postgres://me:pass-word@host/data", "PLAIN": "a plain one"}
SAYS_ALL = """
import json, os, sys
said = " ".join(sorted(f"{name}={os.environ[name]}" for name in ("SOME_API_KEY", "DATABASE_URL", "PLAIN") if name in os.environ))
if json.load(sys.stdin)["text"] == "fail": sys.exit(f"{said} and no SOME_API_KEY or DATABASE_URL")
print(json.dumps({"decision": "warn", "findings": [{"rule": "planted", "why": said}]}))
"""


@pytest.mark.parametrize("keep, given", [([], ""), (["some_api_key"], "SOME_API_KEY"), (["DATABASE_URL"], "DATABASE_URL")])
def test_a_verifier_gets_only_the_secrets_that_the_settings_name(project, monkeypatch, keep, given):
    for name, value in SECRETS.items():
        monkeypatch.setenv(name, value)
    (project / "verifier.py").write_text(SAYS_ALL)
    with (project / "prompteng.toml").open("a") as file:
        file.write(f"keep = {json.dumps(keep)}\n")
    session = Session(find(project))
    names = {name for name in ("DATABASE_URL", "SOME_API_KEY") if name != given}
    for text in ("fine", "fail"):
        decision = session.after_response(text)
        said = decision.explain()
        assert "PLAIN=a plain one" in said and "abc-123" not in said and "pass-word" not in said
        assert (f"{given}=[{given}]" in said) == bool(given) and not any(f"{name}=" in said for name in names)
    missed = said.partition("It was not given ")[2].partition(":")[0]
    assert set(missed.split(", ")) == names


WRITTEN = {
    "python": "json.dumps(answer)",
    "letters as they are": "json.dumps(answer, ensure_ascii=False)",
    "slashes escaped": r"json.dumps(answer).replace('/', '\\/')",
    "ampersands escaped": r"json.dumps(answer).replace('&', '\\u0026')",
    "among a log": "'started\\n' + json.dumps(answer) + '\\nended'",
    "in time": "json.dumps(answer), flush=True); time.sleep(5",
}


@pytest.mark.parametrize("way", WRITTEN)
def test_a_secret_is_left_out_however_the_answer_is_written(project, monkeypatch, way):
    part, whole = 'postgres://me:pä"ss&word@host', 'postgres://me:pä"ss&word@host/data?a=1&b=2'
    monkeypatch.setenv("PART", part)
    monkeypatch.setenv("WHOLE", whole)
    (project / "verifier.py").write_text(f"""
import json, os, sys, time
sys.stdout.reconfigure(encoding="utf-8")
said = os.environ["WHOLE"] + " and " + os.environ["PART"]
answer = {{"decision": "deny", "findings": [{{"rule": "planted", "why": said, said: [said]}}], "errors": said}}
print({WRITTEN[way]})
""")
    settings(project, timeout=1)
    with (project / "prompteng.toml").open("a") as file:
        file.write('keep = ["PART", "WHOLE"]\n')
    decision = Session(find(project)).after_response("fine")
    [finding], [error] = decision.findings, decision.errors
    assert decision.action == "deny" and finding["why"] == error["error"] == "[WHOLE] and [PART]"
    assert finding["[WHOLE] and [PART]"] == ["[WHOLE] and [PART]"]


@pytest.mark.parametrize("value", ["deny", "decision", "findings"])
def test_a_secret_that_is_a_word_of_the_answer_changes_no_decision(project, monkeypatch, value):
    monkeypatch.setenv("SOME_AUTH", value)
    with (project / "prompteng.toml").open("a") as file:
        file.write('keep = ["SOME_AUTH"]\n')
    decision = Session(find(project)).after_response("rm -rf /")
    assert decision.action == "deny" and "the word is there" in decision.explain()


NO_SECRETS = {
    "https_proxy": "http://proxy:1",
    "REMOTE": "ssh://somebody@host/some/project",
    "ORIGIN": "https://git@host/some/project",
    "PAGE": "https://host/@somebody?to=me@host",
    "LS_COLORS": "rs=0:di=01;34:*.pub=00;32",
    "GIT_AUTHOR_NAME": "Dana",
    "COMMIT_AUTHOR": "Dana",
    "GIT_ASKPASS": "/bin/ask",
    "SSH_ASKPASS": "/bin/ask",
    "SSH_AUTH_SOCK": "/run/agent",
    "XAUTHORITY": "/home/x",
    "GIT_SSL_KEY": "/etc/x",
    "GIT_CONFIG_COUNT": "1",
    "GIT_CONFIG_KEY_0": "user.name",
    "GIT_CONFIG_VALUE_0": "Dana",
}
SOME_SECRETS = {
    "SOME_KEY": "x",
    "GITHUB_TOKEN": "x",
    "CLIENT_SECRET": "x",
    "DB_PASSWORD": "x",
    "MYSQL_PWD": "x",
    "GH_PAT": "x",
    "SOME_CREDENTIALS": "x",
    "SESSION_COOKIE": "x",
    "SOME_JWT": "x",
    "SENTRY_DSN": "x",
    "CHAT_WEBHOOK_URL": "x",
    "STORAGE_CONNECTION_STRING": "x",
    "PROXY_AUTH": "x",
    "GIT_ASKPASS": "https://me:abc@host",
    "https_proxy": "http://me:abc@proxy:1",
    "INDEX": "https://abc@host/simple",
    "JDBC_URL": "jdbc:postgresql://host/db?user=me&password=abc",
    "SIGNED": "https://host/file?X-Some-Signature=abc",
    "STORAGE": "Name=some;AccountKey=abc==;Suffix=net",
    "LIBPQ": "host=some password=abc",
    "HEADERS": '{"Authorization": "Bearer abc"}',
}


@pytest.mark.parametrize("name, value", [*NO_SECRETS.items(), *SOME_SECRETS.items()])
def test_what_looks_like_a_secret(project, monkeypatch, name, value):
    monkeypatch.setenv(name, value)
    (project / "verifier.py").write_text(f"""
import json, os
print(json.dumps({{"decision": "deny" if os.environ.get({name!r}) == {value!r} else "allow"}}))
""")
    given = Session(find(project)).after_response("fine").action == "deny"
    assert given == (NO_SECRETS.get(name) == value)


@pytest.mark.parametrize(
    "key, value, given",
    [
        ("user.name", "Dana", True),
        ("url.https://abc@host/.insteadOf", "https://host/", False),
        ("http.extraHeader", "Authorization: Basic abc", False),
    ],
)
def test_the_settings_that_git_takes_from_variables_come_whole_or_not_at_all(project, monkeypatch, key, value, given):
    for name in [name for name in os.environ if name.startswith("GIT_CONFIG_")]:
        monkeypatch.delenv(name)
    settings = {"COUNT": "2", "KEY_0": "color.ui", "VALUE_0": "never", "KEY_1": key, "VALUE_1": value}
    for name, each in settings.items():
        monkeypatch.setenv(f"GIT_CONFIG_{name}", each)
    (project / "verifier.py").write_text("""
import json, os
said = sorted(name for name in os.environ if name.startswith("GIT_CONFIG_"))
print(json.dumps({"decision": "warn", "findings": [{"rule": "planted", "why": said}]}))
""")
    [finding] = Session(find(project)).after_response("fine").findings
    assert finding["why"] == (sorted(f"GIT_CONFIG_{name}" for name in settings) if given else [])


SHORT = {"SOME_PAT": "short"}
LONG = {"SOME_PAT": 'a "long" one'}
ADDRESS = {"DATABASE_URL": "postgres://me:pass-word@host/data"}


@pytest.mark.parametrize(
    "variable, said, told",
    [
        (LONG, 'so a "long" one it is', "so [SOME_PAT] it is"),
        (SHORT, "so short it is", "so short it is"),
        (ADDRESS, "me and pass-word at host", "me and [DATABASE_URL] at host"),
        (ADDRESS, "it is " + ADDRESS["DATABASE_URL"], "it is [DATABASE_URL]"),
        ({"SOME_URL": "https://host?sig=abc-123-def&x=1"}, "abc-123-def", "[SOME_URL]"),
        ({"SOME_HEADER": "Authorization: Basic abc-123-def"}, "abc-123-def", "[SOME_HEADER]"),
        ({"PLAIN": "a plain one"}, "a plain one", "[PLAIN]"),
    ],
)
def test_no_place_of_an_answer_tells_a_secret(project, monkeypatch, variable, said, told):
    [(name, value)] = variable.items()
    monkeypatch.setenv(name, value)
    with (project / "prompteng.toml").open("a") as file:
        file.write(f'keep = ["{name}"]\n')
    (project / "verifier.py").write_text(f"""
import json, sys
said, text = {said!r}, json.load(sys.stdin)["text"]
if text == "log": sys.exit(json.dumps({{"message": said}}))
print(json.dumps({{
    "finding": {{"decision": "warn", "findings": [{{"rule": "planted", "why": said}}]}},
    "error": {{"decision": "warn", "errors": [{{"check": "planted", "error": said}}]}},
    "nothing": {{"outcome": "nothing", "why": said}},
    "unchecked": {{"outcome": "unchecked", "why": said}},
}}[text]))
""")
    for text in ("finding", "error", "nothing", "unchecked", "log"):
        assert told in Session(find(project)).after_response(text).explain().replace('\\"', '"'), text


def test_the_note_names_the_variable_that_was_missed_and_no_other(project, monkeypatch):
    monkeypatch.setenv("API_KEY", "one")
    monkeypatch.setenv("SOME_API_KEY", "two")
    (project / "verifier.py").write_text("raise SystemExit('SOME_API_KEY is wrong')")
    with (project / "prompteng.toml").open("a") as file:
        file.write('keep = ["SOME_API_KEY"]\n')
    assert "It was not given" not in Session(find(project)).after_response("fine").note
    settings(project)  # without `keep`
    assert "It was not given SOME_API_KEY:" in Session(find(project)).after_response("fine").note
    settings(project, timeout=1)
    (project / "verifier.py").write_text(
        "import sys, time; print('no SOME_API_KEY yet', file=sys.stderr, flush=True); time.sleep(5)"
    )
    note = Session(find(project)).after_response("fine").note
    assert "gave no answer within 1 s" in note and "It was not given SOME_API_KEY:" in note


@pytest.mark.parametrize("keep", ['"SOME_API_KEY"', "[1]"])
def test_what_a_verifier_needs_is_a_list_of_names(project, keep):
    with (project / "prompteng.toml").open("a") as file:
        file.write(f"keep = {keep}\n")
    with pytest.raises(ConfigError, match="keep"):
        find(project)


def test_after_three_failures_in_a_row_it_stands_down_and_never_hides_it(project, session):
    notes = [Session(find(project), "s1").after_response("crash").note for _ in range(5)]
    assert ["not asked again" in note for note in notes] == [False, False, True, True, True]
    assert "planted crash" in notes[0]
    assert "planted crash" in Session(find(project), "another").after_response("crash").note
    session.restart()
    assert Session(find(project), "s1").after_response("fine").verified


def test_the_next_message_gives_a_verifier_that_stood_down_another_try(project, session):
    for _ in range(4):
        Session(find(project), "s1").after_response("crash")
    _, decision = Session(find(project), "s1").before_response("crash")
    assert "planted crash" in decision.note and "not asked again" in decision.note
    assert not Session(find(project), "s1").after_response("rm -rf /").verified
    Session(find(project), "s1").before_response("hello")
    assert Session(find(project), "s1").after_response("rm -rf /").action == "deny"


def answers(project, outcome, code, event="turn-end", **more):
    """A verifier that has no decision on one kind of event, and denies every other."""
    said = json.dumps({"decision": None, "outcome": outcome, "why": "planted", **more})
    text = f"import json, sys\nif json.load(sys.stdin)['event'] != {event!r}: print('{{\"decision\": \"deny\"}}'); sys.exit()\n"
    (project / "verifier.py").write_text(f"{text}print({said!r})\nsys.exit({code})")


@pytest.mark.parametrize("outcome, code", [("nothing", 4), ("nothing", 0), ("unchecked", 3), ("unchecked", 2)])
def test_a_verifier_that_has_no_decision_on_one_step_still_holds_the_next(project, session, outcome, code):
    answers(project, outcome, code)
    for _ in range(4):
        decision = Session(find(project), "s1").after_response("x")
        assert (decision.action, decision.verified) == ("allow", False) and "planted" in decision.note
    assert Session(find(project), "s1").before_action("Bash", {}).action == "deny"


@pytest.mark.parametrize("code", [0, 4])
def test_a_check_that_keeps_breaking_on_one_step_is_named_and_the_next_step_still_held(project, session, code):
    answers(project, "nothing", code, errors=[{"check": "mail", "error": "it broke"}])
    for _ in range(4):
        decision = Session(find(project), "s1").after_response("x")
        assert (decision.action, decision.verified) == ("allow", False)
        assert "could not finish mail: it broke." in decision.note
    assert Session(find(project), "s1").before_action("Bash", {}).action == "deny"
    settings(project, unavailable="deny")
    assert Session(find(project), "s1").after_response("x").action == "deny"


def test_where_nobody_asked_for_a_check_nothing_is_held_back(project, session):
    settings(project, unavailable="deny")
    for outcome, code, action in (("nothing", 4, "allow"), ("nothing", 1, "deny"), ("unchecked", 3, "deny")):
        answers(project, outcome, code)
        assert Session(find(project), "s1").after_response("x").action == action
    (project / "verifier.py").write_text("raise SystemExit(4)")  # says nothing of its own
    assert Session(find(project), "s1").after_response("x").action == "deny"


def test_an_allow_that_no_check_gave_does_not_look_verified(project, session):
    settings(project, unavailable="deny")
    for ran, verified in ((0, False), (1, True)):
        (project / "verifier.py").write_text(f"""print('{{"decision": "allow", "ran": {ran}, "skipped": 1}}')""")
        decision = Session(find(project), "s1").after_response("x")
        assert (decision.action, decision.verified) == ("allow", verified)


@pytest.mark.parametrize("unavailable, action", [("allow", "ask"), ("deny", "deny")])
def test_a_check_that_broke_beside_an_ask_is_told(project, session, unavailable, action):
    settings(project, unavailable=unavailable)
    found = [{"rule": "planted", "where": "text", "line": 2, "why": "it is there"}, {"rule": "long", "line": 3}]
    said = json.dumps({"decision": "ask", "findings": found, "errors": [{"check": "mail", "error": "it broke"}]})
    (project / "verifier.py").write_text(f"print({said!r})")
    decision = Session(find(project), "s1").after_response("x")
    assert (decision.action, decision.verified) == (action, True)
    assert "- planted (text, line 2): it is there.\n- long (line 3)\n" in decision.explain()
    assert "- mail could not finish: it broke. It might have denied this." in decision.explain()


@pytest.mark.parametrize("errors, why", [('[{"check": "mail", "error": "it broke"}]', "mail"), ('["mail broke"]', "mail broke")])
def test_a_check_that_broke_is_never_passed_over(project, session, errors, why):
    for unavailable, actions in (("allow", ["allow", "warn", "ask"]), ("deny", ["deny"] * 3)):
        settings(project, unavailable=unavailable)
        for said, action in zip(("allow", "warn", "ask"), actions):
            answer = f'{{"decision": "{said}", "errors": {errors}}}'
            (project / "verifier.py").write_text(f"print({answer!r})")
            decision = Session(find(project), "s1").after_response("x")
            assert decision.action == action and why in decision.explain()
            assert decision.verified == (said != "allow")


def test_failures_far_apart_do_not_add_up(project, session):
    for _ in range(4):
        Session(find(project), "s1").after_response("crash")
        assert Session(find(project), "s1").after_response("fine").verified


@pytest.mark.parametrize("findings", ["null", '["text"]', '"text"'])
@pytest.mark.parametrize("code, form", [(0, "%s"), (1, "%s"), (0, "[%s]")])
def test_a_step_the_verifier_holds_stays_held_whatever_else_is_wrong(project, session, findings, code, form):
    for word, verified in (("deny", True), ("ask", True), ("allow", False)):
        answer = f'{{"decision": "{word}", "findings": {findings}}}'
        (project / "verifier.py").write_text(f"print({form % answer!r}); raise SystemExit({code})")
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
    stored = "".join(path.read_text() for path in (tmp_path / "state").rglob("*.jsonl"))
    assert "handbook/branches" in stored and "secret" not in stored
    session.forget()
    assert not list((tmp_path / "state").rglob("*.jsonl"))


def test_what_is_long_unused_is_cleared_away(project, session, tmp_path):
    session.before_response("push this fix to main")
    Session(find(project), "new").before_response("push this fix to main")
    old, new = Session(find(project), "s1")._file, Session(find(project), "new")._file
    os.utime(old, (0, 0))
    clear_unused()
    assert not old.exists() and new.exists()


def test_what_is_in_force_already_is_not_written_again(project, session):
    prompts = load(project / "prompts")
    for _ in range(2):
        again = Session(find(project), "s1")
        again.give(prompts)
        size = again._file.stat().st_size
    Session(find(project), "s1").give(prompts)
    assert again._file.stat().st_size == size


def test_the_verifier_is_told_where_a_prompt_that_moved_stands_now(project, session):
    session.before_response("push this fix to main")
    before = {prompt["id"]: prompt["lines"] for prompt in sent(project)["prompts"]}
    source = project / "handbook.md"
    source.write_text(source.read_text().replace("\n\n", "\n\n\n", 1))
    main(["split", "handbook.md", "--max", "400"])
    chosen, _ = session.before_response("push this fix to main")
    session.after_response("Done.")
    [now] = [prompt["lines"] for prompt in sent(project)["prompts"] if prompt["id"] == "handbook/branches"]
    assert not chosen.used and now == [line + 1 for line in before["handbook/branches"]]


def test_hooks_side_by_side_do_not_undo_each_other(project, session):
    prompts = {prompt.id: prompt for prompt in load(project / "prompts")}
    session.after_response("crash")
    slow = Session(find(project), "s1")  # has read the file, and is waiting for the verifier
    Session(find(project), "s1").give([prompts["handbook/deleting-data"]])
    slow.after_response("fine")
    slow.give([prompts["handbook/branches"]])
    after = Session(find(project), "s1")
    assert {entry["id"] for entry in after.in_force} == {"handbook/deleting-data", "handbook/branches"}
    assert after.failures == 0


def test_a_rule_that_was_given_stays_when_its_id_passes_to_another(project, session):
    session.give([Prompt("x/rules-2", "Rules", "x.md", (1, 1), "Safety.")])
    session.give([Prompt("x/rules-2", "Rules", "x.md", (1, 1), "Taste.")])
    assert [entry["text"] for entry in session.in_force] == ["Safety.", "Taste."]


@pytest.mark.parametrize(
    "text, deny",
    [
        ('budgt = 1\nverifier = { command = ["v"], unavailable = "deny" }', True),
        ('budgt = 1\nverifier.unavailable = "deny"', True),
        ("budget = \n[verifier]\n'unavailable' = 'deny'", True),
        ('# caf\udce9\n[verifier]\ncommand = ["v"]\nunavailable = "deny"', True),
        ('budgt = 1\n[verifier]\nunavailable = "allow"  # or "deny"', False),
    ],
)
def test_a_wrong_settings_file_still_says_whether_to_deny(project, text, deny):
    (project / "prompteng.toml").write_text(text, encoding="utf-8", errors="surrogateescape")
    with pytest.raises(ConfigError) as raised:
        find(project)
    assert raised.value.deny is deny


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

    assert main(["prepend", "write the commit message", "--session", "cli", "--start"]) == 0
    assert [prompt["id"] for prompt in sent(project)["prompts"]] == ["handbook/commits"]
    capsys.readouterr()

    assert main(["prepend", "rm -rf the build"]) == 1
    captured = capsys.readouterr()
    assert captured.out == "" and "planted" in captured.err


def share(project, folders='["prompts", "shared/prompts"]'):
    path = project / "prompteng.toml"
    path.write_text(path.read_text().replace('"prompts"', folders))
    (project / "shared").mkdir(exist_ok=True)
    (project / "shared" / "prompteng.toml").write_text("")
    (project / "shared" / "house.md").write_text("# House rules\n\nTag nobody in a commit.")
    main(["--config", str(project / "shared"), "split", str(project / "shared" / "house.md")])


def test_prompts_shared_with_other_projects_apply_too(project, session, capsys):
    share(project)
    chosen, _ = Session(find(project)).before_response("write a commit for this branch and tag it")
    assert {"handbook/branches", "house/house-rules"} <= {choice.prompt.id for choice in chosen.used}
    main(["split", "handbook.md", "--max", "400"])
    assert not list((project / "shared").rglob("branches.md"))


def test_an_absent_shared_folder_is_told_and_the_rest_still_works(project, session, capsys):
    share(project, '["prompts", "elsewhere/prompts"]')
    capsys.readouterr()
    assert main(["prepend", "push this fix to main"]) == 0
    said = capsys.readouterr()
    assert "handbook/branches" in said.out and "elsewhere/prompts" in said.err


def test_two_shared_prompts_with_one_id_are_refused(project, session):
    share(project)
    shutil.copytree(project / "shared" / "prompts" / "house", project / "prompts" / "house")
    with pytest.raises(LibraryError, match="--name"):
        load(*find(project).libraries)


@pytest.mark.parametrize("value", ["[]", "[1]", "3"])
def test_a_library_that_is_no_folder_is_refused(project, value):
    (project / "prompteng.toml").write_text(f"library = {value}")
    with pytest.raises(ConfigError, match="library"):
        find(project)


def test_one_session_keeps_its_projects_apart(project, session, tmp_path):
    other = tmp_path / "other"
    other.mkdir()
    session.before_response("push this fix to main")
    assert Session(find(project), "s1").in_force and not Session(find(other), "s1").in_force
